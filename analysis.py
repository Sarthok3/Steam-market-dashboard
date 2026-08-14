import os
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

# ==========================================
# 1. LOAD DATA
# ==========================================
file_path = 'data/steam_games.csv'

print('Loading Steam dataset...')
df = pd.read_csv(file_path)
df.columns = df.columns.str.strip().str.lower()

print(f'Successfully loaded {len(df)} games into memory!\n')


# ==========================================
# 2. CLEAN PRICE COLUMN
# ==========================================
def clean_price(val):
  if pd.isna(val):
    return 0.0
  val_str = str(val).lower().strip()
  if 'free' in val_str or val_str == '0':
    return 0.0
  val_str = val_str.replace('$', '').replace(',', '')
  try:
    return float(val_str)
  except ValueError:
    return 0.0


df['price_numeric'] = df['price'].apply(clean_price)

# ==========================================
# 3. PRICE TIER VS RECOMMENDATIONS
# ==========================================
bins = [-1, 0, 4.99, 9.99, 19.99, 29.99, 1000]
labels = [
    'Free',
    '$0.01-$4.99',
    '$5.00-$9.99',
    '$10.00-$19.99',
    '$20.00-$29.99',
    '$30.00+',
]
df['price_tier'] = pd.cut(df['price_numeric'], bins=bins, labels=labels)

# Group by price tier and calculate average recommendations
price_summary = (
    df.groupby('price_tier', observed=False)['recommendations']
    .mean()
    .reset_index()
)

print('==============================================')
print('AVERAGE RECOMMENDATIONS BY PRICE TIER')
print('==============================================')
print(price_summary.to_string(index=False))
print('==============================================\n')

# Create and save bar chart
plt.figure(figsize=(10, 5))
sns.barplot(
    data=price_summary,
    x='price_tier',
    y='recommendations',
    hue='price_tier',
    palette='Blues_d',
    legend=False,
)
plt.title('Average User Recommendations Across Price Tiers on Steam')
plt.xlabel('Price Tier')
plt.ylabel('Average Recommendations')

# Save chart
os.makedirs('data', exist_ok=True)
plt.savefig('data/price_vs_recommendations.png')
print("Chart saved as 'data/price_vs_recommendations.png'\n")
plt.show()

# ==========================================
# 4. TOP GENRES BY RECOMMENDATIONS
# ==========================================
genre_summary = (
    df.groupby('genres')['recommendations']
    .median()
    .sort_values(ascending=False)
    .head(10)
)

print('==============================================')
print('TOP 10 GENRES BY MEDIAN PLAYER RECOMMENDATIONS')
print('==============================================')
print(genre_summary.to_string())
print('==============================================')