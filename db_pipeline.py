import os
import sqlite3
import pandas as pd

# Define paths
CSV_PATH = 'data/steam_games.csv'
DB_PATH = 'data/steam_warehouse.db'


def clean_price(val):
  """Cleans price strings into floating-point numbers."""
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


def run_pipeline():
  if not os.path.exists(CSV_PATH):
    print(f"Error: {CSV_PATH} not found!")
    return

  print('--- [DATA ENGINEERING PIPELINE STARTING] ---')

  # 1. Extract
  print('1. Extracting raw CSV data...')
  df = pd.read_csv(CSV_PATH)
  df.columns = df.columns.str.strip().str.lower()

  # 2. Transform
  print('2. Transforming price fields and categorizing price tiers...')
  df['price_numeric'] = df['price'].apply(clean_price)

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

  # Fill missing values
  df['genres'] = df['genres'].fillna('Uncategorized')
  df['recommendations'] = df['recommendations'].fillna(0)

  # 3. Load into SQLite Database
  print('3. Loading cleaned data into SQLite relational database...')
  conn = sqlite3.connect(DB_PATH)

  # Write main analytical table
  df.to_sql('fact_steam_games', conn, if_exists='replace', index=False)

  # Create an indexed analytical view for fast SQL querying
  cursor = conn.cursor()
  cursor.execute("""
        CREATE VIEW IF NOT EXISTS view_genre_performance AS
        SELECT 
            genres,
            COUNT(appid) as total_games,
            AVG(recommendations) as avg_recommendations,
            AVG(price_numeric) as avg_price
        FROM fact_steam_games
        GROUP BY genres;
    """)

  conn.commit()
  conn.close()

  print(
      f"--- [PIPELINE COMPLETE: Data loaded into '{DB_PATH}'] ---\n"
  )


if __name__ == '__main__':
  run_pipeline()