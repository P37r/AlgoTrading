import pandas as pd

df = pd.read_parquet(r"/Users/petershih/prediction-market-analysis/data/kalshi/nflgame_subset/trades.parquet")
print(df.columns)

import pandas as pd
import matplotlib.pyplot as plt




# Count rows per ticker
ticker_counts = df['ticker'].value_counts()

# Plot
plt.figure(figsize=(20, 6))
plt.bar(ticker_counts.index[:10], ticker_counts.values[:10])
plt.xlabel("Ticker")
plt.ylabel("Number of Trades")
plt.title("Trade Count by Ticker")
plt.xticks(rotation=90)
plt.tight_layout()
plt.savefig("ticker_counts.png")
plt.show()

# print(ticker_counts.index[:10])