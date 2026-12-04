# Stock Analyzer Dashboard

An interactive web application for stock market technical analysis, SMA crossover backtesting, and real-time news sentiment scoring built with Python and Streamlit.

---

## What It Does

- **Dynamic Global Company & Ticker Search:** Search stocks dynamically by company name, partial name, or ticker symbol (with fuzzy matching) via `yfinance.Search()`. Results display company name, exact Yahoo Finance ticker, and exchange for confirmation, with an optional manual ticker fallback.
- **1. Company Overview & Plain-English Summary:** Shows full company name, sector, industry, country, exchange, trading currency, employee count, website, market capitalization, business description, and an automatically generated plain-English summary covering positive highlights, concerns, and missing data.
- **2. Market & Stock Analysis:**
  - **Latest Quote:** Latest price, previous close, change %, open, day high/low, volume, 52-week high/low, market status, quote timestamp, and a **Refresh Data** button.
  - **Automatic Multi-Period Returns:** Latest session, 1W, 1M, 3M, 6M, YTD, 1Y, 3Y, 5Y, and 10Y calculated from dividend-adjusted daily prices (marking incomplete periods cleanly).
  - **Interactive Charts:** Quick period buttons (`1D` intraday, `1W`, `1M`, `3M`, `6M`, `YTD`, `1Y`, `3Y`, `5Y`, `10Y`, `MAX`) plus optional Custom Date Range, with Line, Candlestick, and Volume chart toggles.
  - **Year-by-Year Performance:** Automatic calendar-year returns using prior year-end closing prices, with the current year labeled `(YTD)`.
  - **Explained Technical Indicators:** SMA 20/50, RSI (14), and MACD with dynamic 3-part plain-English explanations (what it means, calculated result, and interpretation without buy/sell promises).
  - **Basic Risk Analysis:** Typical daily price fluctuations, maximum historical decline from peak (drawdown), and largest single-day gain/loss.
- **3. Financial Health:** Annual and Quarterly revenue, net profit/loss, total debt, total assets, profit margin, and growth percentages using actual fiscal reporting dates and reporting currencies, with beginner-friendly explanations.
- **4. News Analysis & Evidence Verification:** Deduplicated recent headlines with publisher, publication date, article link, TextBlob wording tone, and transparent evidence checks (`Official confirmation found`, `Supported by multiple independent sources`, `Reported but not officially confirmed`, `Conflicting information found`, or `Unable to verify`).
- **5. Compare Companies:** Side-by-side comparison of two selected companies across company metadata, normalized (base 100) historical returns, optional hypothetical historical illustration, financial health, news sentiment, and category-wise observations.
- **6. Backtesting:** Preserved SMA 20/50 crossover long-only backtest with starting capital input, buy-and-hold comparison, dual-axis equity/price chart, and trade log.

---

## Tech Stack

| Component | Library / Tool | Purpose |
|-----------|----------------|---------|
| Language | Python 3.11+ / 3.12 | Core language |
| Web Framework | Streamlit | Reactive dashboard and sidebar controls |
| Financial Data | yfinance | Live OHLCV market feeds and news headlines |
| Data Processing | pandas & numpy | Time-series manipulation and indicator formulas |
| Visualizations | Plotly | Dynamic multi-pane technical charts and equity curves |
| Sentiment NLP | TextBlob | Rule-based NLP headline polarity and subjectivity scoring |
| Test Suite | pytest | Automated unit and integration tests |

---

## Architecture & Data Flow

```mermaid
flowchart TD
    User([User / Sidebar]) -->|Search Query| Search[fetch.py: search_stocks]
    Search -->|yf.Search API| YF[(Yahoo Finance)]
    Search -->|Equity Matches| User
    User -->|Selected Ticker, Dates, Indicators| App[app.py / Streamlit Dashboard]
    App -->|Ticker & Dates| Fetch[fetch.py: fetch_stock_data]
    Fetch -->|OHLCV API| YF
    Fetch -->|Clean OHLCV DataFrame & Currency| App
    App -->|Per-Feature Readiness Check| Valid[validation.py]
    App -->|In-memory DataFrame| Indicators[indicators.py: add_sma, add_rsi, add_macd]
    Indicators -->|Enriched DataFrame| App
    App -->|In-memory DataFrame & Capital| Backtest[backtest.py: run_backtest]
    Backtest -->|Portfolio Curve, Trades, Metrics| App
    App -->|Ticker| Sentiment[sentiment.py: get_sentiment]
    Sentiment -->|Headlines & Polarity Scores| App
    App -->|Plotly Figures & Metric Cards| UI([Interactive Browser Tabs: Analysis, Backtest, News Sentiment])
```

1. **Company Search & Selection:** Users search by company name, partial name, or ticker symbol (with an optional manual ticker fallback). Matching equities are fetched dynamically via `yf.Search()`, filtered to equities, deduplicated, and presented with company name, ticker, and exchange for explicit confirmation.
2. **Validation & Readiness Checks:** `validation.py` sanitizes search queries and tickers, validates date ranges and OHLCV data, and checks minimum observation requirements per feature (`SMA 20`: 20 days, `SMA 50`: 50 days, `RSI 14`: 15 days, `MACD`: 26 days, `Backtest`: 51 days) so supported tabs continue working even when another feature lacks sufficient data.
3. `fetch.py` handles Yahoo Finance communication, preserves exact exchange suffixes (`.NS`, `.BO`, `.T`, etc.), extracts trading currency when available, and distinguishes empty/missing ticker responses from provider failures (network, timeout, rate limiting).
4. `indicators.py` generates indicator series non-destructively on DataFrame copies.
5. `backtest.py` executes signal detection, portfolio simulation, and metric aggregation directly in memory with zero CSV side effects.
6. `sentiment.py` fetches recent news, computes TextBlob polarity scores, and classifies headlines using centralized threshold constants.
7. `app.py` caches search, price, and sentiment responses via `st.cache_data` (without caching temporary errors) and persists results across display-toggle reruns in `st.session_state`.

---

## How to Run Locally

### 1. Clone the repository
```bash
git clone https://github.com/yasshi7233/Stock-analyzer.git
cd Stock-analyzer
```

### 2. Create and activate a virtual environment

**On Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**On Windows (Command Prompt):**
```cmd
python -m venv .venv
.\.venv\Scripts\activate.bat
```

**On macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the Streamlit dashboard
```bash
streamlit run app.py
```

### 5. Run the automated test suite
```bash
# Run unit and integration tests with production-only coverage
pytest
```
To run tests with a detailed line-by-line missing coverage report:
```bash
pytest --cov-report=term-missing
```

---

## Project Structure

```text
Stock-analyzer/
├── app.py              # Main Streamlit dashboard (6 sections, sidebar search, session state, caching)
├── analytics.py        # Plain-English financial/market analytics, risk, returns, comparison & summary helpers
├── backtest.py         # SMA crossover backtest engine and dual-axis Plotly chart
├── fetch.py            # Yahoo Finance data layer (search, overview, full/intraday history, statements, filings)
├── indicators.py       # Technical indicator formulas (SMA, Wilder's RSI, MACD)
├── sentiment.py        # Multi-source news retrieval, TextBlob sentiment, and evidence verification
├── validation.py       # Reusable input sanitization, ticker/date/OHLCV validation, and readiness checks
├── plot_indicators.py  # Standalone CLI script for plotting technical indicators
├── run_backtest.py     # Standalone CLI script for executing a quick backtest
├── requirements.txt    # Compatible dependency version ranges
├── pytest.ini          # Pytest configuration and production coverage flags
├── .coveragerc         # Coverage configuration targeting production modules
├── .gitignore          # Git exclusions (.venv, *.csv, caches)
├── README.md           # Documentation and setup instructions
├── test_app.py         # Existing tests for input validation, UI interactions, and persistence
├── test_backtest.py    # Existing tests for backtest logic, dual-axis figure, and serialization
├── test_fetch.py       # Existing unit tests for market data fetching, search, and summaries
├── test_indicators.py  # Existing tests for SMA, Wilder's RSI, MACD, and immutability
└── test_sentiment.py   # Existing tests for headline parsing, sentiment scoring, and boundaries
```

---

## Planned Screenshots

The project includes layout plans for visual portfolio documentation. Genuine UI captures can be saved to the repository root using the following recommended specifications:
1. **Technical Analysis Tab (`screenshot_analysis.png`):** The primary view showing the top metric cards (Latest Close with currency, Period High/Low, Avg Volume) and the synchronized multi-pane Plotly chart displaying Price, SMA 20/50, RSI (14) with 30/70 thresholds, and the MACD histogram.
2. **Backtest Tab (`screenshot_backtest.png`):** The strategy evaluation view displaying Initial Capital, Final Value, Strategy Return %, Buy-and-Hold Return %, the dual-axis Plotly equity curve with buy/sell trade markers, and the trade log table.
3. **News Sentiment Tab (`screenshot_sentiment.png`):** The sentiment view displaying overall sentiment summary badges, the headline sentiment distribution bar chart, and individual sentiment cards.

---

## Limitations & Disclaimers

- **Data Provider Dependency:** Company search, historical quotes, company fundamentals, currency metadata, and Yahoo Finance news depend on Yahoo Finance availability (`yfinance`). Quotes may be delayed and are not guaranteed real-time.
- **News & Evidence Verification Scope:** Public verification checks official company domains, SEC EDGAR filings (US/ADR filers only), and independent Google News RSS publishers within matching date windows. Automated checks cannot verify paywalled filings, regional exchange circulars outside SEC EDGAR, or full article body text; when verification feeds are unavailable or uncorroborated, the app honestly reports `Reported but not officially confirmed` or `Unable to verify`.
- **Supported Markets:** Works with global equity exchanges indexed by Yahoo Finance, including Indian markets (`NSE` `.NS`, `BSE` `.BO`) and international exchanges (`NASDAQ`, `NYSE`, Tokyo `.T`, XETRA `.DE`, etc.). Search is filtered to `EQUITY` instruments.
- **Minimum Data Requirements:** Newly listed stocks or narrow date ranges may not have enough trading days for all indicators (`SMA 20`: 20 days, `RSI 14`: 15 days, `MACD`: 26 days, `SMA 50`: 50 days, `Backtest`: 51 days). Supported sections render independently without fabricating missing values.
- **Cross-Currency Comparisons:** Company comparisons normalize local-currency stock returns to base 100 and display financial values in each company's reporting currency without applying FX conversion.
- **Long-Only Strategy:** The built-in crossover engine only executes long positions (holding 100% cash or 100% equity). It does not model short selling, leverage, or fractional rebalancing.
- **Transaction Costs & Slippage:** Backtest calculations assume zero brokerage commissions, zero exchange fees, and execution at daily close prices without slippage.
- **Past Performance & No Advice:** Historical returns and technical indicators do not guarantee future performance, and this application does not provide investment advice.
- **NLP Sentiment Scope:** Headline sentiment is evaluated using TextBlob's lexical polarity dictionary on headline text only; it measures wording tone rather than factual truthfulness.

---

*Built by [Yashi], 2026*