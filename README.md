# Stock Analyzer Dashboard

An interactive web application for stock market technical analysis, SMA crossover backtesting, and real-time news sentiment scoring built with Python and Streamlit.

---

## What It Does

- **Dynamic Global Company & Ticker Search:** Search stocks dynamically by company name, partial name, or ticker symbol (with fuzzy matching for minor typos) powered by `yfinance.Search()`. Results display company name, exact Yahoo Finance ticker, and exchange so you can confirm the exact listing before running analysis.
- **Global Market Support & Manual Fallback:** Supports Indian equities (NSE `.NS`, BSE `.BO`) and international markets (NASDAQ, NYSE, Tokyo `.T`, XETRA `.DE`, and other Yahoo Finance exchanges), with an optional manual ticker fallback if search is unavailable.
- **Live Market Data & Readiness Checks:** Fetches OHLCV price history and native trading currency when available, validates data completeness, and evaluates per-indicator observation requirements so available sections run independently even for newly listed or partial-history stocks.
- **Technical Indicators:** Computes key technical indicators from scratch using pandas with guaranteed input immutability:
  - **SMA (Simple Moving Average):** 20-day and 50-day moving averages.
  - **RSI (Relative Strength Index, 14-day):** Wilder's smoothed RSI with robust handling of flat prices and extreme runs.
  - **MACD (Moving Average Convergence Divergence):** 12/26 EMA line, 9 EMA signal line, and difference histogram.
- **SMA Crossover Backtesting Engine:** Evaluates a quantitative momentum strategy directly in-memory against a buy-and-hold benchmark, tracking cash, shares, trade signals, and total portfolio valuation over time.
- **News Sentiment Analysis:** Retrieves recent company headlines from Yahoo Finance and performs NLP sentiment analysis using TextBlob to classify headlines as Positive, Negative, or Neutral.
- **Interactive Multi-Pane Charts:** Responsive Plotly visualizations for synchronized indicator tracking and trade entry/exit overlay.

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
├── app.py              # Main Streamlit dashboard (tabs, sidebar controls, session state)
├── backtest.py         # SMA crossover backtest engine and dual-axis Plotly chart
├── fetch.py            # Centralized Yahoo Finance data-fetching layer with currency detection
├── indicators.py       # Technical indicator formulas (SMA, Wilder's RSI, MACD)
├── sentiment.py        # News sentiment analysis and headline polarity classification
├── validation.py       # Reusable input sanitization and date range validation logic
├── plot_indicators.py  # Standalone CLI script for plotting technical indicators
├── run_backtest.py     # Standalone CLI script for executing a quick backtest
├── requirements.txt    # Compatible dependency version ranges
├── pytest.ini          # Pytest configuration and production coverage flags
├── .coveragerc         # Coverage configuration targeting production modules
├── .gitignore          # Git exclusions (.venv, *.csv, caches)
├── README.md           # Documentation and setup instructions
├── test_app.py         # Tests for app input validation, UI interactions, and persistence
├── test_backtest.py    # Tests for backtest logic, dual-axis figure, and serialization
├── test_fetch.py       # Unit tests for market data fetching, fallbacks, and summaries
├── test_indicators.py  # Tests for SMA, Wilder's RSI, MACD, and immutability
└── test_sentiment.py   # Tests for headline parsing, sentiment scoring, and boundaries
```

---

## Planned Screenshots

The project includes layout plans for visual portfolio documentation. Genuine UI captures can be saved to the repository root using the following recommended specifications:
1. **Technical Analysis Tab (`screenshot_analysis.png`):** The primary view showing the top metric cards (Latest Close with currency, Period High/Low, Avg Volume) and the synchronized multi-pane Plotly chart displaying Price, SMA 20/50, RSI (14) with 30/70 thresholds, and the MACD histogram.
2. **Backtest Tab (`screenshot_backtest.png`):** The strategy evaluation view displaying Initial Capital, Final Value, Strategy Return %, Buy-and-Hold Return %, the dual-axis Plotly equity curve with buy/sell trade markers, and the trade log table.
3. **News Sentiment Tab (`screenshot_sentiment.png`):** The sentiment view displaying overall sentiment summary badges, the headline sentiment distribution bar chart, and individual sentiment cards.

---

## Limitations & Disclaimers

- **Data Provider Dependency:** Company search, historical quotes, currency metadata, and news headlines depend entirely on Yahoo Finance availability (`yfinance`). Coverage, delisted tickers, newly listed stocks, rate limits, and delayed quotes vary by market and exchange.
- **Supported Markets:** Works with global equity exchanges indexed by Yahoo Finance, including Indian markets (`NSE` `.NS`, `BSE` `.BO`) and international exchanges (`NASDAQ`, `NYSE`, Tokyo `.T`, XETRA `.DE`, etc.). Search is filtered to `EQUITY` instruments.
- **Minimum Data Requirements:** Newly listed stocks or narrow date ranges may not have enough trading days for all indicators (`SMA 20`: 20 days, `RSI 14`: 15 days, `MACD`: 26 days, `SMA 50`: 50 days, `Backtest`: 51 days). Supported sections render independently without fabricating missing values.
- **Long-Only Strategy:** The built-in crossover engine only executes long positions (holding 100% cash or 100% equity). It does not model short selling, leverage, or fractional rebalancing.
- **Transaction Costs & Slippage:** Backtest calculations currently assume zero brokerage commissions, zero exchange fees, and execution exactly at the daily close price without slippage.
- **Past Performance:** Historical backtesting results do not guarantee future market returns.
- **NLP Sentiment Scope:** Headline sentiment is evaluated using TextBlob's lexical polarity dictionary; it does not account for complex financial jargon, sarcasm, or full article body text.

---

*Built by [Yashi], 2026*