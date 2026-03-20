from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

import duckdb
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

# IMPORTANT:
# For stdio MCP servers, do not print() to stdout.
# Use logging instead.
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("edge-analyzer")

DEFAULT_DATA_DIR = Path("/Users/petershih/prediction-market-analysis/data/kalshi")


class CalibrationResult(BaseModel):
    price_bucket: str = Field(description="Bucket of YES prices in cents")
    total_trades: int = Field(description="Total number of trades in this bucket")
    num_markets: int = Field(description="Number of distinct tickers/markets")
    avg_price: float = Field(description="Average YES price in this bucket")
    yes_resolved: int = Field(description="Trade count that resolved YES")
    implied_probability: float = Field(description="Average implied probability from price")
    actual_win_rate: float = Field(description="Observed win rate")
    edge: float = Field(
        description="actual_win_rate - implied_probability; positive means YES was underpriced"
    )


def get_data_dir() -> Path:
    """
    Resolve the local data directory.

    Priority:
    1) EDGE_ANALYZER_DATA_DIR env var
    2) /Users/petershih/prediction-market-analysis/data/kalshi
    3) ./data relative to this file
    """
    env_dir = os.getenv("EDGE_ANALYZER_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()

    if DEFAULT_DATA_DIR.exists():
        return DEFAULT_DATA_DIR.resolve()

    return (Path(__file__).parent / "data").resolve()


def validate_data_dir(data_dir: Path) -> None:
    trades_dir = data_dir / "trades"
    markets_dir = data_dir / "markets"

    if not trades_dir.exists():
        raise FileNotFoundError(f"Trades directory not found: {trades_dir}")
    if not markets_dir.exists():
        raise FileNotFoundError(f"Markets directory not found: {markets_dir}")


def get_calibration_data(
    prop_type: Optional[str] = None,
    sport: str = "NFL",
    price_min: int = 1,
    price_max: int = 99,
) -> list[CalibrationResult]:
    """
    Query historical calibration data from parquet files using DuckDB.
    """

    if not (1 <= price_min <= 99 and 1 <= price_max <= 99):
        raise ValueError("price_min and price_max must be between 1 and 99")
    if price_min > price_max:
        raise ValueError("price_min cannot be greater than price_max")

    data_dir = get_data_dir()
    validate_data_dir(data_dir)

    trades_glob = str(data_dir / "trades" / "*.parquet")
    markets_glob = str(data_dir / "markets" / "*.parquet")

    prop_filter = ""
    if prop_type:
        safe_prop_type = prop_type.replace("'", "''").upper()
        # Markets schema does not expose a normalized prop_type column.
        # Use a case-insensitive substring match on title as a pragmatic fallback.
        prop_filter = f" AND UPPER(m.title) LIKE '%{safe_prop_type}%'"

    safe_sport = sport.replace("'", "''").upper()

    query = f"""
        WITH trade_results AS (
            SELECT
                t.ticker,
                t.yes_price,
                t.count AS trade_count,
                m.result
            FROM '{trades_glob}' t
            JOIN '{markets_glob}' m
              ON t.ticker = m.ticker
            WHERE m.result IN ('yes', 'no')
              AND (
                    UPPER(m.event_ticker) LIKE '%{safe_sport}%'
                    OR UPPER(m.ticker) LIKE '%{safe_sport}%'
                  )
              AND t.yes_price >= {price_min}
              AND t.yes_price <= {price_max}
              {prop_filter}
        )
        SELECT
            CASE
                WHEN yes_price <= 5 THEN '01-05c'
                WHEN yes_price <= 10 THEN '06-10c'
                WHEN yes_price <= 15 THEN '11-15c'
                WHEN yes_price <= 20 THEN '16-20c'
                WHEN yes_price <= 25 THEN '21-25c'
                WHEN yes_price <= 30 THEN '26-30c'
                WHEN yes_price <= 35 THEN '31-35c'
                WHEN yes_price <= 40 THEN '36-40c'
                WHEN yes_price <= 45 THEN '41-45c'
                WHEN yes_price <= 50 THEN '46-50c'
                WHEN yes_price <= 55 THEN '51-55c'
                WHEN yes_price <= 60 THEN '56-60c'
                WHEN yes_price <= 65 THEN '61-65c'
                WHEN yes_price <= 70 THEN '66-70c'
                WHEN yes_price <= 75 THEN '71-75c'
                WHEN yes_price <= 80 THEN '76-80c'
                WHEN yes_price <= 85 THEN '81-85c'
                WHEN yes_price <= 90 THEN '86-90c'
                WHEN yes_price <= 95 THEN '91-95c'
                ELSE '96-99c'
            END AS price_bucket,
            SUM(trade_count) AS total_trades,
            COUNT(DISTINCT ticker) AS num_markets,
            AVG(yes_price) AS avg_price,
            SUM(CASE WHEN result = 'yes' THEN trade_count ELSE 0 END) AS yes_resolved
        FROM trade_results
        GROUP BY 1
        ORDER BY 1
    """

    logger.info("Running calibration query")
    con = duckdb.connect()
    try:
        df = con.execute(query).fetchdf()
    finally:
        con.close()

    results: list[CalibrationResult] = []
    for _, row in df.iterrows():
        total_trades = int(row["total_trades"]) if row["total_trades"] is not None else 0
        yes_resolved = int(row["yes_resolved"]) if row["yes_resolved"] is not None else 0
        avg_price = float(row["avg_price"]) if row["avg_price"] is not None else 0.0

        implied_probability = avg_price / 100.0
        actual_win_rate = (yes_resolved / total_trades) if total_trades > 0 else 0.0
        edge = actual_win_rate - implied_probability

        results.append(
            CalibrationResult(
                price_bucket=str(row["price_bucket"]),
                total_trades=total_trades,
                num_markets=int(row["num_markets"]) if row["num_markets"] is not None else 0,
                avg_price=avg_price,
                yes_resolved=yes_resolved,
                implied_probability=implied_probability,
                actual_win_rate=actual_win_rate,
                edge=edge,
            )
        )

    return results


@mcp.tool()
def get_calibration(
    prop_type: Optional[str] = None,
    sport: str = "NFL",
    price_min: int = 1,
    price_max: int = 99,
) -> str:
    """
    Get historical calibration data showing how props at different YES price levels
    actually resolved versus their implied probability.

    Returns, by price bucket:
    - implied_probability
    - actual_win_rate
    - edge = actual_win_rate - implied_probability

    Positive edge means YES was historically underpriced.
    Negative edge means NO was historically underpriced.
    """
    results = get_calibration_data(
        prop_type=prop_type,
        sport=sport,
        price_min=price_min,
        price_max=price_max,
    )
    return json.dumps([r.model_dump() for r in results], indent=2)


@mcp.tool()
def healthcheck() -> str:
    """
    Verify that the server is running and the data directory is configured correctly.
    """
    data_dir = get_data_dir()
    validate_data_dir(data_dir)
    return json.dumps(
        {
            "status": "ok",
            "server": "edge-analyzer",
            "data_dir": str(data_dir),
        },
        indent=2,
    )
@mcp.tool()
def create_data_subset(
    ticker_pattern: str,
    output_name: str,
    dry_run: bool = True,
    additional_filter: Optional[str] = None,
) -> str:
    """
    Create a filtered subset of Kalshi parquet data and save to a new folder.
    
    Args:
        ticker_pattern: SQL LIKE pattern to filter tickers e.g. '%NFL%WINNER%'
        output_name: Name for the output folder e.g. "nfl_moneyline"
        dry_run: If True, returns row counts and sample tickers without writing files
        additional_filter: Optional extra SQL WHERE clause e.g. "yes_price BETWEEN 5 AND 15"
    """
    data_dir = get_data_dir()
    trades_glob = str(data_dir / "trades" / "*.parquet")
    markets_glob = str(data_dir / "markets" / "*.parquet")
    output_dir = data_dir / output_name

    where_clause = f"WHERE ticker LIKE '{ticker_pattern}'"
    if additional_filter:
        where_clause += f" AND {additional_filter}"

    con = duckdb.connect()

    try:
        if dry_run:
            trades_count = con.execute(f"""
                SELECT COUNT(*) FROM '{trades_glob}' {where_clause}
            """).fetchone()[0]

            markets_count = con.execute(f"""
                SELECT COUNT(*) FROM '{markets_glob}' {where_clause}
            """).fetchone()[0]

            sample_tickers = con.execute(f"""
                SELECT DISTINCT ticker FROM '{trades_glob}' {where_clause} LIMIT 20
            """).df()["ticker"].tolist()

            return json.dumps({
                "status": "dry_run",
                "ticker_pattern": ticker_pattern,
                "output_name": output_name,
                "trades_matched": trades_count,
                "markets_matched": markets_count,
                "sample_tickers": sample_tickers,
                "message": "Set dry_run=False to write files"
            }, indent=2)

        # Write the files
        os.makedirs(output_dir, exist_ok=True)

        con.execute(f"""
            COPY (SELECT * FROM '{trades_glob}' {where_clause})
            TO '{output_dir}/trades.parquet'
            (FORMAT PARQUET, COMPRESSION SNAPPY)
        """)

        con.execute(f"""
            COPY (SELECT * FROM '{markets_glob}' {where_clause})
            TO '{output_dir}/markets.parquet'
            (FORMAT PARQUET, COMPRESSION SNAPPY)
        """)

        trades_count = con.execute(f"SELECT COUNT(*) FROM '{output_dir}/trades.parquet'").fetchone()[0]
        markets_count = con.execute(f"SELECT COUNT(*) FROM '{output_dir}/markets.parquet'").fetchone()[0]

        return json.dumps({
            "status": "success",
            "output_dir": str(output_dir),
            "trades_written": trades_count,
            "markets_written": markets_count,
        }, indent=2)

    except Exception as e:
        return json.dumps({"status": "error", "error": str(e)}, indent=2)
    finally:
        con.close()

if __name__ == "__main__":
    mcp.run(transport="stdio")


