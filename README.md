# Stock Analyzer Dashboard

An interactive stock market analysis application built with a **FastAPI** Python backend and a lightweight **HTML/CSS/JavaScript + Plotly.js** frontend, configured for zero-cost deployment on **Vercel**.

## Features

- **Market Overview Landing:** Live global benchmark cards (`NIFTY 50`, `SENSEX`, `NASDAQ Composite`, `S&P 500`), interactive benchmark chart (`1D`, `1W`, `1M`, `1Y`), recent market headlines, quick actions, and financial glossary.
- **Company Search:** Debounced global equity search by name or ticker symbol with validated exact-ticker fallback (e.g., `AAPL`, `RELIANCE.NS`, `7203.T`).
- **Company Overview:** Business profile, market capitalization, sector/industry metadata, synthesized summary, positive highlights, potential risks, and data availability notes.
- **Market Analysis:** Line and candlestick charts, intraday `1D` view, instant timeframe slicing (`1W`–`MAX`), custom date ranges, Volume, SMA (20/50), RSI (14), MACD, period returns, calendar-year returns, and volatility/drawdown risk metrics.
- **Financial Health:** Annual and quarterly revenue, net profit/loss, profit margin, total debt, total assets, YoY growth, grouped comparison charts, and plain-English observations.
- **News & Verification:** TextBlob headline sentiment scoring paired separately with multi-source corroboration and SEC filing checks, with tone, evidence, and sort filters.
- **Company Comparison:** Side-by-side comparison of profiles, normalized (base 100) performance, hypothetical investment illustration, annual financials, news tone, and key takeaways.
- **Backtesting:** SMA 20/50 crossover simulation versus buy-and-hold with customizable starting capital, date range, dual-axis Plotly chart, and trade log.

## Tech Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| Frontend | HTML5, CSS3, Vanilla JS, Plotly.js (CDN) | Zero-build static UI served from Vercel CDN |
| Backend | Python 3.12+, FastAPI, Uvicorn | Stateless ASGI API (`/api/*`) on Vercel Functions |
| Data & Analytics | yfinance, Pandas, NumPy, TextBlob | Live market data, indicators, financials, backtesting, sentiment |

## Project Structure

```text
Stock-analyzer/
├── api/
│   └── index.py           # FastAPI ASGI entry point and TTL-cached API routes
├── public/
│   ├── index.html         # Application shell
│   ├── styles.css         # Cohesive indigo-lavender-teal styling
│   └── app.js             # Frontend logic and Plotly.js rendering
├── analytics.py           # Returns, risk, financials, summaries, comparison
├── backtest.py            # SMA 20/50 crossover backtest logic
├── fetch.py               # Yahoo Finance data provider & error classification
├── indicators.py          # Technical indicators (SMA, RSI, MACD)
├── sentiment.py           # News sentiment and multi-source verification
├── validation.py          # Input, date, OHLCV, and readiness validation
├── pyproject.toml         # Runtime dependency configuration
├── vercel.json            # Vercel function settings and /api/* rewrite
├── .vercelignore          # Deployment exclusions
├── .gitignore             # Local exclusions
└── README.md              # Project documentation
```

## Run Locally

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -e .
```

### 3. Start the application

```powershell
uvicorn api.index:app --reload --port 8000
```

Open **http://127.0.0.1:8000** in your browser. Health check: **http://127.0.0.1:8000/api/health**.

## Deploy to Vercel (Free Hobby Plan)

1. Install the Vercel CLI (if not already installed):
   ```powershell
   npm install -g vercel
   ```
2. Sign in to Vercel:
   ```powershell
   vercel login
   ```
3. Deploy a preview build from the project root:
   ```powershell
   vercel
   ```
4. Deploy to production once verified:
   ```powershell
   vercel --prod
   ```

*No API keys or secrets are required.* If Vercel reports a Python bundle size warning, add `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` in **Project Settings → Environment Variables** (free on Fluid Compute Hobby).

## Limitations

- Market data depends on Yahoo Finance and may be delayed or rate-limited on shared cloud IPs.
- News sentiment measures headline tone, not factual accuracy.
- Automated news verification has limited source coverage.
- Backtesting does not include transaction costs or slippage.
- This application is for educational and research purposes, not investment advice.

## Author

Yashi Tibra
