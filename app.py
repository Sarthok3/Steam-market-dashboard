import streamlit as st
import pandas as pd
import sqlite3
import re
import plotly.express as px
import plotly.graph_objects as go

# --- PAGE CONFIG ---
st.set_page_config(page_title="Steam Market Intelligence", page_icon="🎮", layout="wide")
DB_PATH = "data/steam_warehouse.db"

# --- DATABASE HELPER ---
def query_db(sql, params=()):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(sql, conn, params=params)

# --- NATURAL LANGUAGE QUERY ENGINE ---
def parse_natural_language(user_prompt):
    prompt = user_prompt.lower()
    conditions = []
    params = []
    
    known_genres = ['action', 'rpg', 'strategy', 'indie', 'adventure', 'simulation', 'casual', 'racing', 'sports', 'puzzle']
    for genre in known_genres:
        if genre in prompt:
            conditions.append("genres LIKE ?")
            params.append(f"%{genre.capitalize()}%")
            break

    if "free" in prompt:
        conditions.append("price_numeric = 0")
    else:
        under_match = re.search(r'(?:under|below|less than|<\s*)\$?(\d+(?:\.\d+)?)', prompt)
        over_match = re.search(r'(?:over|above|greater than|more than|>\s*)\$?(\d+(?:\.\d+)?)', prompt)
        if under_match:
            conditions.append("price_numeric <= ?")
            params.append(float(under_match.group(1)))
        elif over_match:
            conditions.append("price_numeric >= ?")
            params.append(float(over_match.group(1)))

    recs_match = re.search(r'(?:over|above|min|>)\s*(\d+)\s*(?:recs|recommendations|reviews)?', prompt)
    if recs_match and not over_match:
        conditions.append("recommendations >= ?")
        params.append(int(recs_match.group(1)))

    limit_match = re.search(r'top\s*(\d+)', prompt)
    limit = int(limit_match.group(1)) if limit_match else 10

    where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
    sql = f"""
        SELECT name, genres, price_numeric, recommendations, price_tier
        FROM fact_steam_games
        {where_clause}
        ORDER BY recommendations DESC
        LIMIT {limit}
    """
    return sql, tuple(params)

# --- APP TITLE ---
st.title("🎮 Steam Market Intelligence Platform")
st.caption("Enterprise decision-support dashboard powered by SQLite, Python, and Plotly.")
st.divider()

# --- NAVIGATION TABS ---
tab_market, tab_benchmark, tab_chat, tab_data = st.tabs([
    "📊 Market Overview", 
    "🎯 Competitor Benchmark", 
    "💬 Interactive AI Chat",
    "📁 Raw Data"
])

# ============================================================
# TAB 1: MARKET OVERVIEW
# ============================================================
with tab_market:
    st.sidebar.header("Filter Market Data")
    all_tiers = query_db("SELECT DISTINCT price_tier FROM fact_steam_games WHERE price_tier IS NOT NULL")['price_tier'].tolist()
    selected_tiers = st.sidebar.multiselect("Price Tiers:", all_tiers, default=all_tiers)
    min_recs = st.sidebar.slider("Min Recommendations:", 0, 5000, 0, step=100)

    placeholders = ",".join(["?"] * len(selected_tiers))
    market_df = query_db(f"""
        SELECT appid, name, genres, price_numeric, price_tier, recommendations
        FROM fact_steam_games
        WHERE price_tier IN ({placeholders}) AND recommendations >= ?
    """, tuple(selected_tiers) + (min_recs,))

    col1, col2, col3 = st.columns(3)
    col1.metric("Games Analyzed", f"{len(market_df):,}")
    col2.metric("Avg Price", f"${market_df['price_numeric'].mean():.2f}" if not market_df.empty else "$0.00")
    col3.metric("Avg Recommendations", f"{market_df['recommendations'].mean():,.0f}" if not market_df.empty else "0")

    st.write("")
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
# TAB 2: COMPETITOR BENCHMARK
# ============================================================
with tab_benchmark:
    st.subheader("Compare a Game Against its Genre")
    game_list = query_db("SELECT DISTINCT name FROM fact_steam_games WHERE name IS NOT NULL ORDER BY name")['name'].tolist()
    chosen_game = st.selectbox("Select or type a game title:", game_list, index=game_list.index("Terraria") if "Terraria" in game_list else 0)

    if chosen_game:
        game = query_db("SELECT * FROM fact_steam_games WHERE name = ? LIMIT 1", (chosen_game,)).iloc[0]
        primary_genre = str(game['genres']).split(',')[0].strip()

        genre_avg = query_db("""
            SELECT AVG(price_numeric) as avg_price, AVG(recommendations) as avg_recs, COUNT(*) as total_peers
            FROM fact_steam_games WHERE genres LIKE ?
        """, (f"%{primary_genre}%",)).iloc[0]

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Selected Title", game['name'])
        m2.metric("Price", f"${game['price_numeric']:.2f}", delta=f"${game['price_numeric'] - genre_avg['avg_price']:+.2f} vs Genre")
        m3.metric("Recommendations", f"{int(game['recommendations']):,}", delta=f"{int(game['recommendations'] - genre_avg['avg_recs']):+,} vs Genre")
        m4.metric("Primary Genre", primary_genre, f"{genre_avg['total_peers']:,} Total Titles")

        st.divider()
        col_radar, col_comps = st.columns(2)

        with col_radar:
            st.subheader("Performance Radar vs Genre Average")
            price_score = min(200, (game['price_numeric'] / max(1, genre_avg['avg_price'])) * 100)
            recs_score = min(200, (game['recommendations'] / max(1, genre_avg['avg_recs'])) * 100)

            categories = ["Price Point", "Player Recommendations", "Market Visibility"]
            fig_radar = go.Figure()
            fig_radar.add_trace(go.Scatterpolar(
                r=[price_score, recs_score, min(200, recs_score * 0.9)],
                theta=categories, fill='toself', name=game['name'], line_color='#00CC96'
            ))
            fig_radar.add_trace(go.Scatterpolar(
                r=[100, 100, 100], theta=categories, fill='toself', name=f"{primary_genre} Avg Baseline", line_color='#636EFA', opacity=0.4
            ))
            fig_radar.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 200])), template="plotly_white")
            st.plotly_chart(fig_radar, use_container_width=True)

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
# TAB 3: INTERACTIVE CHAT INTERFACE
# ============================================================
with tab_chat:
    st.subheader("💬 Chat with your Steam Data Warehouse")
    st.markdown("Ask anything in plain English (e.g. *'Top 10 RPGs under $20'*, *'Free Action games'*, *'Top 5 Strategy games'*).")

    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hello! I can query over 65,000 Steam games for you. What would you like to explore?"}
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if "df" in msg and msg["df"] is not None and not msg["df"].empty:
                st.dataframe(msg["df"], use_container_width=True)

    prompt = st.chat_input("Ask a question about games, prices, or genres...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            sql_query, params = parse_natural_language(prompt)
            results = query_db(sql_query, params)

            if not results.empty:
                response_text = f"Found **{len(results)}** matching games for you:"
                st.write(response_text)
                
                fig = px.bar(
                    results,
                    x="recommendations",
                    y="name",
                    orientation="h",
                    color="price_numeric",
                    labels={"recommendations": "Recommendations", "name": "Title", "price_numeric": "Price ($)"},
                    title="Player Recommendations",
                    template="plotly_white"
                )
                fig.update_layout(yaxis={'categoryorder': 'total ascending'})
                st.plotly_chart(fig, use_container_width=True)
                
                display_df = results[["name", "genres", "price_numeric", "recommendations"]].rename(
                    columns={"name": "Title", "genres": "Genre", "price_numeric": "Price ($)", "recommendations": "Recs"}
                )
                st.dataframe(display_df, use_container_width=True)

                st.session_state.messages.append({
                    "role": "assistant", 
                    "content": response_text, 
                    "df": display_df
                })
            else:
                not_found_text = "I couldn't find any games matching those criteria. Try asking with a different genre or price range!"
                st.write(not_found_text)
                st.session_state.messages.append({"role": "assistant", "content": not_found_text, "df": None})

# ============================================================
# TAB 4: RAW DATA & EXPORT
# ============================================================
with tab_data:
    st.subheader("Data Warehouse Export")
    st.dataframe(market_df, use_container_width=True)
    st.download_button("📥 Download Filtered CSV", market_df.to_csv(index=False), "steam_market_data.csv", "text/csv")