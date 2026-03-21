# Edge Analyzer MCP

This folder is scaffolded to use existing Kalshi parquet datasets without copying them into the project.

## Structure

```text
edge-analyzer-mcp/
├── data/
│   ├── trades/
│   └── markets/
├── server.py
└── README.md
```

## Environment Variables

`server.py` reads these environment variables:

- `EDGE_ANALYZER_TRADES_PATH`
- `EDGE_ANALYZER_MARKETS_PATH`

If they are not set, the server defaults to:

- `/Users/petershih/prediction-market-analysis/data/kalshi/trades`
- `/Users/petershih/prediction-market-analysis/data/kalshi/markets`

## Run

```bash
source ../.venv/bin/activate
python edge-analyzer-mcp/server.py
```

For helper scripts in this folder, use the same virtualenv-backed interpreter. Example:

```bash
../.venv/bin/python "edge-analyzer-mcp/espn probabilties"
```

## Shared Environment

`edge-analyzer-mcp` is intended to use the top-level project virtual environment at:

- `/Users/petershih/Documents/Algorithmic Trading/.venv`

This subproject does not need its own separate virtual environment when you want dependencies shared across the whole repo.
