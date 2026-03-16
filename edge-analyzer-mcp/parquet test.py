import pandas as pd

df = pd.read_parquet(r"/Users/petershih/prediction-market-analysis/data/kalshi/trades/trades_30000_40000.parquet")
print(df.head())