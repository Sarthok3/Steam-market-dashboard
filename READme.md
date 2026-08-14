# Steam Games Market Intelligence & Pricing Strategy

## Executive Summary
This project analyzes market data from over 65,000 games on the Steam platform to provide data-driven pricing and market-entry recommendations for indie game developers.

## Key Findings
1. **Optimal Pricing Tier:** Games priced between **$10–$20** yield significantly higher average user recommendations than games priced under $5, suggesting players associate higher price points with quality.
2. **Low-Demand / Over-Saturated Pricing:** Free-to-play and ultra-budget titles ($0.01–$4.99) face high competition and lower average user recommendations per game.
3. **Top Performing Genres:** High-demand genres were identified by analyzing median player recommendations, helping developers choose less saturated market niches.

## Visualizing Price Tiers vs. Recommendations
![Price Tier Analysis](data/price_vs_recommendations.png)

## How to Run This Project
1. Clone this repository.
2. Place your `steam_games.csv` file into the `data/` folder.
3. Install requirements: `pip install pandas matplotlib seaborn`
4. Run the script: `python analysis.py`