import sqlite3
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

# Page Configuration
st.set_page_config(
    page_title="Steam Market Intelligence Dashboard",
    page_icon="🎮",
    layout="wide",
)

DB_PATH = "data/steam_warehouse.db"


@st.cache_data
def run_sql_query(query, params=()):
  """Executes SQL queries against the local database and caches results for speed."""
  conn = sqlite3.connect(DB_PATH)
  df = pd.read_sql_query(query, conn, params=params)
  conn.close()
  return df


# Title & Header
st.title("🎮 Steam Games Market Intelligence Dashboard")
st.markdown(
    "An interactive analytical application powered by **SQLite** and **Python**."
)
st.write("---")

# Sidebar Controls
st.sidebar.header("🔍 Market Filters")

# Fetch unique price tiers via SQL
sql_tiers = "SELECT DISTINCT price_tier FROM fact_steam_games WHERE price_tier IS NOT NULL"
available_tiers = run_sql_query(sql_tiers)["price_tier"].tolist()

selected_tiers = st.sidebar.multiselect(
    "Select Price Tiers:", available_tiers, default=available_tiers
)

min_recs = st.sidebar.slider(
    "Minimum Recommendations Filter:", min_value=0, max_value=5000, value=0
)

# Build Dynamic SQL Query based on User Interaction
if selected_tiers:
  placeholders = ",".join(["?"] * len(selected_tiers))
  query = f"""
        SELECT appid, name, genres, price_numeric, price_tier, recommendations
        FROM fact_steam_games
        WHERE price_tier IN ({placeholders})
          AND recommendations >= ?
    """
  params = tuple(selected_tiers) + (min_recs,)
  filtered_df = run_sql_query(query, params=params)
else:
  filtered_df = pd.DataFrame()

# ==========================================
# KPI SUMMARY CARDS
# ==========================================
col1, col2, col3 = st.columns(3)

with col1:
  st.metric("Filtered Games Count", f"{len(filtered_df):,}")

with col2:
  avg_recs = (
      filtered_df["recommendations"].mean() if not filtered_df.empty else 0
  )
  st.metric("Avg Recommendations", f"{avg_recs:,.1f}")

with col3:
  avg_price = (
      filtered_df["price_numeric"].mean() if not filtered_df.empty else 0
  )
  st.metric("Avg Game Price", f"${avg_price:.2f}")

st.write("---")

# ==========================================
# CHARTS & VISUALS
# ==========================================
if not filtered_df.empty:
  tab1, tab2 = st.tabs(["📊 Price Tier Analysis", "🏷️ Genre Performance"])

  with tab1:
    st.subheader("User Recommendations by Price Tier")

    # SQL query for aggregated chart data
    chart_data = (
        filtered_df.groupby("price_tier", observed=False)["recommendations"]
        .mean()
        .reset_index()
    )

    fig, ax = plt.subplots(figsize=(10, 4))
    sns.barplot(
        data=chart_data,
        x="price_tier",
        y="recommendations",
        hue="price_tier",
        palette="Blues_d",
        legend=False,
        ax=ax,
    )
    ax.set_ylabel("Avg Recommendations")
    ax.set_xlabel("Price Tier")
    st.pyplot(fig)

  with tab2:
    st.subheader("Top 10 Genres in Filtered Subset")
    top_genres_query = """
            SELECT genres, COUNT(*) as game_count, AVG(recommendations) as avg_recs
            FROM fact_steam_games
            GROUP BY genres
            ORDER BY avg_recs DESC
            LIMIT 10
        """
    top_genres_df = run_sql_query(top_genres_query)
    st.dataframe(top_genres_df, use_container_width=True)

  # Data Table View
  with st.expander("📄 View Filtered Raw Data (SQL Query Result)"):
    st.dataframe(filtered_df, use_container_width=True)
else:
  st.warning("No data matches the selected filters. Adjust your options in the sidebar.")