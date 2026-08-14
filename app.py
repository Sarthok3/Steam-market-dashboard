import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go

# --- PAGE SETUP ---
st.set_page_config(page_title="Steam Market Intelligence", page_icon="🎮", layout="wide")
DB_PATH = "data/steam_warehouse.db"

# --- HELPER FUNCTION ---
def query_db(sql, params=()):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(sql, conn, params=params)

# --- APP TITLE ---
st.title("🎮 Steam Market Intelligence Platform")
st.caption("Analyze 65,000+ games, benchmark titles against genres, and uncover market gaps.")
st.divider()

# --- NAVIGATION TABS ---
tab_market, tab_benchmark, tab_data = st.tabs([
    "📊 Market Overview", 
    "🎯 Competitor Benchmark", 
    "📁 Raw Data"
])

# ============================================================
# TAB 1: MARKET OVERVIEW
# ============================================================
with tab_market:
    # Sidebar Filters
    st.sidebar.header("Filter Market Data")
    all_tiers = query_db("SELECT DISTINCT price_tier FROM fact_steam_games WHERE price_tier IS NOT NULL")['price_tier'].tolist()
    selected_tiers = st.sidebar.multiselect("Price Tiers:", all_tiers, default=all_tiers)
    min_recs = st.sidebar.slider("Min Recommendations:", 0, 5000, 0, step=100)

    # Filtered Query
    placeholders = ",".join(["?"] * len(selected_tiers))
    market_df = query_db(f"""
        SELECT appid, name, genres, price_numeric, price_tier, recommendations
        FROM fact_steam_games
        WHERE price_tier IN ({placeholders}) AND recommendations >= ?
    """, tuple(selected_tiers) + (min_recs,))

    # KPI Summary Cards
    col1, col2, col3 = st.columns(3)
    col1.metric("Games Analyzed", f"{len(market_df):,}")
    col2.metric("Avg Price", f"${market_df['price_numeric'].mean():.2f}" if not market_df.empty else "$0.00")
    col3.metric("Avg Recommendations", f"{market_df['recommendations'].mean():,.0f}" if not market_df.empty else "0")

    st.write("")

    # Visual Charts
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Recommendations by Price Tier")
        tier_data = market_df.groupby("price_tier")["recommendations"].mean().reset_index()
        fig_tier = px.bar(tier_data, x="price_tier", y="recommendations", color="price_tier", template="plotly_white")
        fig_tier.update_layout(showlegend=False, xaxis_title="Price Tier", yaxis_title="Avg Recs")
        st.plotly_chart(fig_tier, use_container_width=True)

    with c2:
        st.subheader("Top 10 Genres by Engagement")
        top_genres = market_df.groupby("genres")["recommendations"].mean().nlargest(10).reset_index()
        fig_genre = px.bar(top_genres, x="recommendations", y="genres", orientation="h", color="recommendations", template="plotly_white")
        fig_genre.update_layout(yaxis={'categoryorder': 'total ascending'}, xaxis_title="Avg Recs", yaxis_title="Genre")
        st.plotly_chart(fig_genre, use_container_width=True)

# ============================================================
# TAB 2: 1-ON-1 COMPETITOR BENCHMARK (IDEA 3)
# ============================================================
with tab_benchmark:
    st.subheader("Compare a Game Against its Genre")
    
    # Game Selector
    game_list = query_db("SELECT DISTINCT name FROM fact_steam_games WHERE name IS NOT NULL ORDER BY name")['name'].tolist()
    chosen_game = st.selectbox("Select or type a game title:", game_list, index=game_list.index("Terraria") if "Terraria" in game_list else 0)

    if chosen_game:
        # Load Selected Game Data
        game = query_db("SELECT * FROM fact_steam_games WHERE name = ? LIMIT 1", (chosen_game,)).iloc[0]
        primary_genre = str(game['genres']).split(',')[0].strip()

        # Load Genre Benchmark Averages
        genre_avg = query_db("""
            SELECT AVG(price_numeric) as avg_price, AVG(recommendations) as avg_recs, COUNT(*) as total_peers
            FROM fact_steam_games WHERE genres LIKE ?
        """, (f"%{primary_genre}%",)).iloc[0]

        # Metric Comparisons
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Selected Title", game['name'])
        m2.metric("Price", f"${game['price_numeric']:.2f}", delta=f"${game['price_numeric'] - genre_avg['avg_price']:+.2f} vs Genre")
        m3.metric("Recommendations", f"{int(game['recommendations']):,}", delta=f"{int(game['recommendations'] - genre_avg['avg_recs']):+,} vs Genre")
        m4.metric("Primary Genre", primary_genre, f"{genre_avg['total_peers']:,} Total Titles")

        st.divider()

        col_radar, col_comps = st.columns(2)

        # 1. Radar Chart
        with col_radar:
            st.subheader("Performance Radar vs Genre Average")
            price_score = min(200, (game['price_numeric'] / max(1, genre_avg['avg_price'])) * 100)
            recs_score = min(200, (game['recommendations'] / max(1, genre_avg['avg_recs'])) * 100)

            categories = ["Price Point", "Player Recommendations", "Market Visibility"]
            
            fig_radar = go.Figure()
            fig_radar.add_trace(go.Scatterpolar(
                r=[price_score, recs_score, min(200, recs_score * 0.9)],
                theta=categories,
                fill='toself',
                name=game['name'],
                line_color='#00CC96'
            ))
            fig_radar.add_trace(go.Scatterpolar(
                r=[100, 100, 100],
                theta=categories,
                fill='toself',
                name=f"{primary_genre} Avg Baseline",
                line_color='#636EFA',
                opacity=0.4
            ))
            fig_radar.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 200])), template="plotly_white")
            st.plotly_chart(fig_radar, use_container_width=True)

        # 2. Direct Competitors Table
        with col_comps:
            st.subheader(f"Direct Competitors in {primary_genre}")
            st.caption(f"Similar games priced within ±30% of ${game['price_numeric']:.2f}")

            min_p, max_p = game['price_numeric'] * 0.7, max(game['price_numeric'] * 1.3, game['price_numeric'] + 2.0)
            comps_df = query_db("""
                SELECT name as 'Title', price_numeric as 'Price ($)', recommendations as 'Recommendations'
                FROM fact_steam_games
                WHERE genres LIKE ? AND name != ? AND price_numeric BETWEEN ? AND ?
                ORDER BY recommendations DESC LIMIT 5
            """, (f"%{primary_genre}%", game['name'], min_p, max_p))

            if not comps_df.empty:
                st.dataframe(comps_df.style.format({"Price ($)": "${:.2f}", "Recommendations": "{:,.0f}"}), use_container_width=True)
            else:
                st.info("No direct price competitors found in this exact range.")

# ============================================================
# TAB 3: RAW DATA & EXPORT
# ============================================================
with tab_data:
    st.subheader("Data Warehouse Export")
    st.dataframe(market_df, use_container_width=True)
    st.download_button("📥 Download Filtered CSV", market_df.to_csv(index=False), "steam_market_data.csv", "text/csv")