
# Stock Analyzer Dashboard

An interactive stock market analysis application built with Python and Streamlit. It helps users understand company performance, financial health, stock trends, and market news through interactive charts and simple explanations.

## Features

- Company Search: Search global stocks by company name or ticker symbol.
- Company Overview: Explore company background, industry, market capitalization, and business summary.
- Market Analysis: Analyze stock prices, historical returns, trading volume, and technical indicators (SMA, RSI, MACD).
- Financial Health: Understand annual and quarterly revenue, profit, debt, and financial growth.
- News Analysis: Analyze news sentiment and check available supporting evidence.
- Company Comparison: Compare two companies based on stock performance, financial health, and news sentiment.
- Backtesting: Evaluate an SMA crossover strategy and compare its historical performance with buy-and-hold.
- Interactive Dashboard: Explore financial data through dynamic charts, filters, and beginner-friendly explanations.

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python | Core programming |
| Streamlit | Interactive web application |
| yfinance | Stock and financial data |
| Pandas & NumPy | Data processing and analysis |
| Plotly | Interactive visualizations |
| TextBlob | News sentiment analysis |
| Pytest | Application testing |

## Project Structure


Stock-analyzer/
├── app.py              # Main application
├── analytics.py        # Financial and market analysis
├── fetch.py            # Data retrieval
├── indicators.py       # Technical indicators
├── backtest.py         # Strategy backtesting
├── sentiment.py        # News analysis and verification
├── validation.py       # Input and data validation
├── ui_theme.py         # Dashboard styling
├── .streamlit/         # Theme configuration
├── requirements.txt    # Project dependencies
└── README.md           # Project documentation


## How to Run

### 1. Clone the repository


git clone https://github.com/yasshi7233/Stock-analyzer.git
cd Stock-analyzer


### 2. Create and activate a virtual environment


python -m venv .venv
.\.venv\Scripts\Activate.ps1


### 3. Install dependencies


pip install -r requirements.txt


### 4. Launch the application


streamlit run app.py


### 5. Run tests


pytest

## How It Works

1. Search and select a company.
2. Retrieve available data from Yahoo Finance.
3. Process and analyze data using Python and Pandas.
4. Calculate financial metrics and technical indicators.
5. Display results through interactive charts and simple explanations.

## Limitations

- Market data depends on Yahoo Finance and may be delayed.
- News sentiment measures headline tone, not factual accuracy.
- Automated news verification has limited source coverage.
- Backtesting does not include transaction costs or slippage.
- This application is for educational and research purposes, not investment advice.

 Author

Yashi Tibra

Developed as an internship project and further enhanced as a financial analytics application.
