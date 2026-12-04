from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from backtest import DEFAULT_INITIAL_CAPITAL, plot_backtest, run_backtest
from fetch import DataProviderError, fetch_stock_data, search_stocks
from indicators import add_macd, add_rsi, add_sma
from sentiment import (
    NEGATIVE_THRESHOLD,
    POSITIVE_THRESHOLD,
    get_sentiment,
    get_sentiment_summary,
)
from validation import (
    check_analysis_readiness,
    clean_search_query,
    clean_ticker_input,
    validate_date_range,
    validate_ohlcv_dataframe,
    validate_ticker_format,
)

# Configure page layout and visual identity
st.set_page_config(
    page_title="Stock Analyzer Dashboard",
    layout="wide",
    page_icon="📈",
)

st.title("Stock Analyzer Dashboard")
st.markdown(
    "Search global companies, inspect technical indicators, run SMA crossover backtests, "
    "and review news sentiment — powered by Yahoo Finance."
)


def _format_company_option(item: dict) -> str:
    """Formats a stock search result with company name, ticker symbol, and exchange."""
    return f"{item['name']} ({item['symbol']}) — {item['exchange']}"


def _format_money(value: float, currency: str | None) -> str:
    """Formats a monetary value with its trading currency when available."""
    if currency:
        return f"{currency} {value:,.2f}"
    return f"{value:,.2f}"


# --- Cached Fetch Helpers (exceptions are never cached) ---
@st.cache_data(show_spinner=False, ttl=300)
def cached_search_stocks(query: str):
    """Caches equity search results keyed by normalized search query."""
    return search_stocks(query)


@st.cache_data(show_spinner=False, ttl=300)
def cached_fetch_data(ticker_symbol: str, start_d: date, end_d: date):
    """Caches market data retrieval keyed by ticker and date range."""
    return fetch_stock_data(ticker_symbol, start=start_d, end=end_d)


@st.cache_data(show_spinner=False, ttl=300)
def cached_sentiment_data(ticker_symbol: str):
    """Caches news sentiment analysis; provider errors propagate and are not cached."""
    return get_sentiment(ticker_symbol, raise_errors=True)


# --- Initialize Session State ---
if "search_results" not in st.session_state:
    st.session_state["search_results"] = []
if "last_search_query" not in st.session_state:
    st.session_state["last_search_query"] = ""
if "search_performed" not in st.session_state:
    st.session_state["search_performed"] = False
if "search_error" not in st.session_state:
    st.session_state["search_error"] = None
if "search_validation_error" not in st.session_state:
    st.session_state["search_validation_error"] = None
if "selected_company" not in st.session_state:
    st.session_state["selected_company"] = None
if "company_select" not in st.session_state:
    st.session_state["company_select"] = None
if "analysis_data" not in st.session_state:
    st.session_state["analysis_data"] = None


# --- Sidebar Controls ---
st.sidebar.header("Settings")
st.sidebar.subheader("Company Search")
st.sidebar.caption("Coverage and metadata depend on Yahoo Finance availability.")

with st.sidebar.form("company_search_form", border=False):
    search_query_raw = st.text_input(
        label="Search Company or Ticker",
        placeholder="Search company name or ticker, e.g., Apple, Tata, Reliance",
        help="Search by company name, partial name, or ticker symbol across Indian and international exchanges.",
    )
    search_submitted = st.form_submit_button("Search", width="stretch")

if search_submitted:
    cleaned_query = clean_search_query(search_query_raw)
    if not cleaned_query:
        st.session_state["search_validation_error"] = "Please enter a company name or ticker symbol to search."
        st.session_state["search_error"] = None
        st.session_state["search_results"] = []
        st.session_state["search_performed"] = False
        st.session_state["selected_company"] = None
        st.session_state["company_select"] = None
    else:
        st.session_state["search_validation_error"] = None
        with st.sidebar:
            with st.spinner(f"Searching equities for '{cleaned_query}'..."):
                try:
                    results = cached_search_stocks(cleaned_query)
                    st.session_state["search_results"] = results
                    st.session_state["last_search_query"] = cleaned_query
                    st.session_state["search_performed"] = True
                    st.session_state["search_error"] = None

                    # Auto-select only when there is a single unambiguous exact ticker match
                    if len(results) == 1 and results[0]["symbol"].upper() == cleaned_query.upper():
                        st.session_state["selected_company"] = results[0]
                        st.session_state["company_select"] = _format_company_option(results[0])
                    else:
                        st.session_state["selected_company"] = None
                        st.session_state["company_select"] = None
                except DataProviderError as exc:
                    st.session_state["search_results"] = []
                    st.session_state["last_search_query"] = cleaned_query
                    st.session_state["search_performed"] = True
                    st.session_state["search_error"] = str(exc)
                    st.session_state["selected_company"] = None
                    st.session_state["company_select"] = None
                except Exception:
                    st.session_state["search_results"] = []
                    st.session_state["last_search_query"] = cleaned_query
                    st.session_state["search_performed"] = True
                    st.session_state["search_error"] = (
                        "Unexpected error while searching Yahoo Finance. Please try again or use manual ticker entry."
                    )
                    st.session_state["selected_company"] = None
                    st.session_state["company_select"] = None

use_manual_ticker = st.sidebar.checkbox(
    "Enter ticker manually (fallback)",
    value=False,
    key="manual_mode",
    help="Use this option if company search is unavailable or you already know the exact Yahoo Finance symbol.",
)

active_company = None

if not use_manual_ticker:
    if st.session_state["search_validation_error"]:
        st.sidebar.warning(st.session_state["search_validation_error"])
    elif st.session_state["search_error"]:
        st.sidebar.error(st.session_state["search_error"])
        st.sidebar.caption("Tip: Enable 'Enter ticker manually (fallback)' below if search is temporarily unavailable.")
    elif st.session_state["search_performed"]:
        results = st.session_state["search_results"]
        if not results:
            st.sidebar.info(
                f"No matching equities found on Yahoo Finance for '{st.session_state['last_search_query']}'. "
                "Check spelling, try a partial name, or use manual ticker entry."
            )
        else:
            option_map = {_format_company_option(item): item for item in results}
            selected_label = st.sidebar.selectbox(
                "Select Company & Exchange",
                options=list(option_map.keys()),
                key="company_select",
                placeholder="Choose a matching equity...",
            )
            selected_option = option_map.get(selected_label) if selected_label else None
            st.session_state["selected_company"] = selected_option
            active_company = selected_option
else:
    manual_ticker_raw = st.sidebar.text_input(
        label="Manual Ticker Symbol",
        placeholder="e.g., AAPL, RELIANCE.NS, 7203.T",
        help="Preserve exchange suffixes such as .NS (NSE), .BO (BSE), or .T (Tokyo).",
    )
    cleaned_manual = clean_ticker_input(manual_ticker_raw)
    if cleaned_manual:
        is_ticker_valid, ticker_err = validate_ticker_format(cleaned_manual)
        if is_ticker_valid:
            active_company = {
                "symbol": cleaned_manual,
                "name": cleaned_manual,
                "exchange": "Manual Entry",
            }
        else:
            st.sidebar.error(ticker_err)

if active_company is not None:
    st.sidebar.success(
        f"**Selected:** {active_company['name']}\n\n"
        f"**Ticker:** `{active_company['symbol']}` | **Exchange:** {active_company['exchange']}"
    )
else:
    st.sidebar.caption("Search and select a company (or enter a ticker manually) to enable analysis.")

end_date = st.sidebar.date_input("End Date", value=date.today())
start_date = st.sidebar.date_input("Start Date", value=date.today() - timedelta(days=365))

# Date validation check
is_date_valid, date_err_msg = validate_date_range(start_date, end_date)
if not is_date_valid:
    st.sidebar.error(date_err_msg)

st.sidebar.subheader("Indicators")
show_sma = st.sidebar.checkbox("Show SMA (20/50)", value=True)
show_rsi = st.sidebar.checkbox("Show RSI (14)", value=True)
show_macd = st.sidebar.checkbox("Show MACD", value=True)

st.sidebar.subheader("Backtest Settings")
initial_capital = st.sidebar.number_input(
    "Starting Capital",
    min_value=1000.0,
    max_value=10000000.0,
    value=float(DEFAULT_INITIAL_CAPITAL),
    step=1000.0,
    format="%.2f",
)

run_btn = st.sidebar.button(
    "Run Analysis",
    disabled=(active_company is None),
    width="stretch",
)


# Execute analysis when button is pressed
if run_btn:
    if active_company is None:
        st.session_state["analysis_data"] = None
        st.error("Please select a valid company or enter a ticker symbol before running analysis.")
        st.stop()

    active_symbol = active_company["symbol"]
    is_ticker_valid, ticker_err = validate_ticker_format(active_symbol)
    if not is_ticker_valid:
        st.session_state["analysis_data"] = None
        st.error(ticker_err)
        st.stop()

    if not is_date_valid:
        st.session_state["analysis_data"] = None
        st.error(f"Cannot run analysis with an invalid date range. {date_err_msg}")
        st.stop()

    # Step 1: Fetch Stock Data
    with st.spinner(f"Fetching market data for {active_symbol}..."):
        try:
            raw_df, metadata = cached_fetch_data(active_symbol, start_date, end_date)
        except DataProviderError as exc:
            st.session_state["analysis_data"] = None
            st.error(f"Unable to retrieve market data for '{active_symbol}': {exc}")
            st.stop()
        except Exception:
            st.session_state["analysis_data"] = None
            st.error(
                f"Unable to connect to market data service for '{active_symbol}'. "
                "Please check your network connection and try again."
            )
            st.stop()

    is_ohlcv_valid, ohlcv_err = validate_ohlcv_dataframe(raw_df)
    if not is_ohlcv_valid:
        st.session_state["analysis_data"] = None
        st.error(
            f"No usable price data found for '{active_symbol}' ({ohlcv_err}). "
            "The stock may be invalid, delisted, newly listed, or have no data in the selected date range."
        )
        st.stop()

    currency = metadata.get("currency")
    display_name = active_company["name"]
    if display_name == active_symbol and metadata.get("shortName"):
        display_name = metadata["shortName"]
    display_exchange = active_company["exchange"]
    if display_exchange == "Manual Entry" and metadata.get("exchange"):
        display_exchange = metadata["exchange"]

    # Step 2: Check observation readiness & compute indicators independently
    readiness = check_analysis_readiness(raw_df)
    working_df = raw_df.copy()
    indicator_errors: dict[str, str] = {}

    if readiness["sma_20"]:
        try:
            working_df = add_sma(working_df, 20)
        except Exception as exc:
            indicator_errors["sma_20"] = str(exc)

    if readiness["sma_50"]:
        try:
            working_df = add_sma(working_df, 50)
        except Exception as exc:
            indicator_errors["sma_50"] = str(exc)

    if readiness["rsi_14"]:
        try:
            working_df = add_rsi(working_df, period=14)
        except Exception as exc:
            indicator_errors["rsi_14"] = str(exc)

    if readiness["macd"]:
        try:
            working_df = add_macd(working_df)
        except Exception as exc:
            indicator_errors["macd"] = str(exc)

    # Step 3: Run Backtest independently
    bt_error = None
    portfolio_df, trade_df, bt_processed_df, metrics = None, None, None, None
    if not readiness["backtest"]:
        bt_error = (
            f"SMA 20/50 crossover backtest requires at least 51 trading days of data "
            f"({readiness['total_rows']} available in the selected range)."
        )
    else:
        try:
            portfolio_df, trade_df, bt_processed_df, metrics = run_backtest(
                raw_df, initial_cash=float(initial_capital)
            )
        except ValueError as ve:
            bt_error = str(ve)
        except Exception as e:
            bt_error = str(e)

    # Step 4: Fetch News Sentiment independently (never block dashboard on news errors)
    sentiment_error = None
    try:
        sentiment_df = cached_sentiment_data(active_symbol)
    except DataProviderError as exc:
        sentiment_df = pd.DataFrame()
        sentiment_error = str(exc)
    except Exception:
        sentiment_df = pd.DataFrame()
        sentiment_error = "Unable to retrieve news sentiment from Yahoo Finance right now."

    # Store successful analysis results in session state
    st.session_state["analysis_data"] = {
        "symbol": active_symbol,
        "ticker": active_symbol,
        "company_name": display_name,
        "exchange": display_exchange,
        "start_date": start_date,
        "end_date": end_date,
        "initial_capital": float(initial_capital),
        "currency": currency,
        "raw_df": raw_df,
        "working_df": working_df,
        "readiness": readiness,
        "indicator_errors": indicator_errors,
        "portfolio_df": portfolio_df,
        "trade_df": trade_df,
        "bt_processed_df": bt_processed_df,
        "metrics": metrics,
        "bt_error": bt_error,
        "sentiment_df": sentiment_df,
        "sentiment_error": sentiment_error,
    }


# Retrieve stored analysis data
stored = st.session_state.get("analysis_data")

if stored is None:
    st.info(
        "Search for a company by name or ticker in the sidebar, select the matching exchange, "
        "and click **Run Analysis** to begin."
    )
else:
    # Prevent stale results from being shown if the user changed company or date inputs
    current_symbol = active_company["symbol"] if active_company is not None else None
    inputs_changed = (
        current_symbol != stored["symbol"]
        or start_date != stored["start_date"]
        or end_date != stored["end_date"]
    )
    if inputs_changed:
        if current_symbol is None:
            st.warning(
                f"Showing previous results is paused because a new search or selection is in progress. "
                f"Previous analysis was for **{stored['company_name']} (`{stored['symbol']}`)**. "
                "Select a company and click **Run Analysis** to continue."
            )
        else:
            st.warning(
                f"Selected inputs changed to **{active_company['name']} (`{current_symbol}`)** "
                f"for `{start_date}` to `{end_date}`. "
                f"Previous results were for **{stored['company_name']} (`{stored['symbol']}`)**. "
                "Click **Run Analysis** to load fresh results."
            )
    else:
        readiness = stored["readiness"]
        indicator_errors = stored.get("indicator_errors", {})

        # Recalculate backtest in-memory if only starting capital changed
        if float(initial_capital) != stored["initial_capital"]:
            if not readiness["backtest"]:
                stored["initial_capital"] = float(initial_capital)
            else:
                try:
                    portfolio_df, trade_df, bt_processed_df, metrics = run_backtest(
                        stored["raw_df"], initial_cash=float(initial_capital)
                    )
                    stored["portfolio_df"] = portfolio_df
                    stored["trade_df"] = trade_df
                    stored["bt_processed_df"] = bt_processed_df
                    stored["metrics"] = metrics
                    stored["initial_capital"] = float(initial_capital)
                    stored["bt_error"] = None
                except ValueError as ve:
                    stored["bt_error"] = str(ve)
                except Exception as e:
                    stored["bt_error"] = str(e)

        working_df = stored["working_df"]
        currency = stored["currency"]

        currency_note = f"Currency: `{currency}`" if currency else "Currency: unavailable from provider"
        st.caption(
            f"**{stored['company_name']}** (`{stored['symbol']}`) | "
            f"Exchange: **{stored['exchange']}** | {currency_note} | "
            f"Trading Days: **{readiness['total_rows']}**"
        )

        # Create UI Tabs
        tab_analysis, tab_backtest, tab_sentiment = st.tabs(["Analysis", "Backtest", "News Sentiment"])

        # ==========================================
        # TAB 1: TECHNICAL ANALYSIS
        # ==========================================
        with tab_analysis:
            st.subheader(f"{stored['company_name']} ({stored['symbol']}) — Price and Technical Indicators")

            # Top metric row
            latest_close = working_df["Close"].iloc[-1]
            first_close = working_df["Close"].iloc[0]
            price_change = latest_close - first_close
            pct_change = (price_change / first_close) * 100 if first_close != 0 else 0

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Latest Close", _format_money(latest_close, currency), delta=f"{pct_change:+.2f}%")
            m2.metric("Period High", _format_money(working_df["High"].max(), currency))
            m3.metric("Period Low", _format_money(working_df["Low"].min(), currency))
            avg_vol = working_df["Volume"].dropna().mean()
            m4.metric("Avg Daily Volume", f"{int(avg_vol):,}" if pd.notna(avg_vol) else "N/A")

            # Report per-indicator data availability notes without blocking the chart
            data_notes = []
            if show_sma and not readiness["sma_20"]:
                data_notes.append(f"SMA (20) requires at least 20 trading days ({readiness['total_rows']} available).")
            if show_sma and not readiness["sma_50"]:
                data_notes.append(f"SMA (50) requires at least 50 trading days ({readiness['total_rows']} available).")
            if show_rsi and not readiness["rsi_14"]:
                data_notes.append(f"RSI (14) requires at least 15 trading days ({readiness['total_rows']} available).")
            if show_macd and not readiness["macd"]:
                data_notes.append(f"MACD requires at least 26 trading days ({readiness['total_rows']} available).")
            for err_key, err_msg in indicator_errors.items():
                data_notes.append(f"{err_key.upper()} calculation error: {err_msg}")

            if data_notes:
                st.info(" ".join(data_notes))

            can_plot_rsi = show_rsi and readiness["rsi_14"] and "RSI" in working_df.columns
            can_plot_macd = show_macd and readiness["macd"] and "MACD" in working_df.columns

            # Build dynamic multi-pane Plotly chart
            rows_needed = 1
            if can_plot_rsi:
                rows_needed += 1
            if can_plot_macd:
                rows_needed += 1

            if rows_needed == 1:
                row_heights = [1.0]
            elif rows_needed == 2:
                row_heights = [0.65, 0.35]
            else:
                row_heights = [0.55, 0.22, 0.23]

            fig = make_subplots(
                rows=rows_needed,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.04,
                row_heights=row_heights,
            )

            # Pane 1: Price and SMAs
            fig.add_trace(
                go.Scatter(
                    x=working_df.index,
                    y=working_df["Close"],
                    name="Close",
                    line=dict(color="#1f77b4", width=1.5),
                ),
                row=1,
                col=1,
            )

            if show_sma:
                if "SMA_20" in working_df.columns:
                    fig.add_trace(
                        go.Scatter(
                            x=working_df.index,
                            y=working_df["SMA_20"],
                            name="SMA 20",
                            line=dict(color="#FF9800", width=1.2),
                        ),
                        row=1,
                        col=1,
                    )
                if "SMA_50" in working_df.columns:
                    fig.add_trace(
                        go.Scatter(
                            x=working_df.index,
                            y=working_df["SMA_50"],
                            name="SMA 50",
                            line=dict(color="#E91E63", width=1.2),
                        ),
                        row=1,
                        col=1,
                    )

            current_row = 2
            if can_plot_rsi:
                fig.add_trace(
                    go.Scatter(
                        x=working_df.index,
                        y=working_df["RSI"],
                        name="RSI (14)",
                        line=dict(color="#9C27B0", width=1.2),
                    ),
                    row=current_row,
                    col=1,
                )
                fig.add_hline(y=70, line_dash="dash", line_color="#D32F2F", row=current_row, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color="#388E3C", row=current_row, col=1)
                current_row += 1

            if can_plot_macd:
                fig.add_trace(
                    go.Scatter(
                        x=working_df.index,
                        y=working_df["MACD"],
                        name="MACD",
                        line=dict(color="#2196F3", width=1.2),
                    ),
                    row=current_row,
                    col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=working_df.index,
                        y=working_df["MACD_Signal"],
                        name="Signal",
                        line=dict(color="#FF9800", width=1.2),
                    ),
                    row=current_row,
                    col=1,
                )
                fig.add_bar(
                    x=working_df.index,
                    y=working_df["MACD_Hist"],
                    name="Histogram",
                    marker_color="#9E9E9E",
                    row=current_row,
                    col=1,
                )

            fig.update_layout(
                height=650,
                showlegend=True,
                hovermode="x unified",
                margin=dict(l=40, r=40, t=30, b=40),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, width="stretch")

        # ==========================================
        # TAB 2: BACKTEST ENGINE
        # ==========================================
        with tab_backtest:
            st.subheader("SMA 20/50 Crossover Backtest")

            if not show_sma:
                st.info(
                    "The crossover backtest strategy uses SMA (20/50). "
                    "Enable 'Show SMA (20/50)' in the sidebar to activate the backtest."
                )
            elif stored["bt_error"]:
                st.warning(f"Backtest cannot be completed: {stored['bt_error']}")
            else:
                metrics = stored["metrics"]
                portfolio_df = stored["portfolio_df"]
                trade_df = stored["trade_df"]
                bt_processed_df = stored["bt_processed_df"]

                # Render metric cards with accurate currency labels
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Initial Capital", _format_money(metrics["initial_capital"], currency))
                c2.metric(
                    "Final Value",
                    _format_money(metrics["final_value"], currency),
                    delta=f"{metrics['strategy_return_pct']:+.2f}%",
                )
                c3.metric("Strategy Return", f"{metrics['strategy_return_pct']:+.2f}%")
                c4.metric("Buy-and-Hold Return", f"{metrics['buy_hold_return_pct']:+.2f}%")

                # Unified Plotly figure from backtest.py
                bt_fig = plot_backtest(portfolio_df, trade_df, bt_processed_df)
                st.plotly_chart(bt_fig, width="stretch")

                st.subheader("Trade Log")
                if trade_df is not None and not trade_df.empty:
                    st.dataframe(trade_df, width="stretch")
                else:
                    st.info("No buy/sell crossover signals occurred during the selected time period.")

        # ==========================================
        # TAB 3: NEWS SENTIMENT
        # ==========================================
        with tab_sentiment:
            st.subheader(f"News Sentiment — {stored['company_name']} ({stored['symbol']})")

            sentiment_df = stored["sentiment_df"]
            sentiment_error = stored.get("sentiment_error")

            if sentiment_error:
                st.warning(f"News sentiment unavailable: {sentiment_error}")
            elif sentiment_df is None or sentiment_df.empty:
                st.info(f"No recent news headlines available from Yahoo Finance for '{stored['symbol']}'.")
            else:
                summary, avg_pol = get_sentiment_summary(sentiment_df)

                if avg_pol is None:
                    st.info("Sentiment data could not be computed.")
                elif avg_pol > POSITIVE_THRESHOLD:
                    st.success(f"Overall Sentiment: {summary}")
                elif avg_pol < NEGATIVE_THRESHOLD:
                    st.error(f"Overall Sentiment: {summary}")
                else:
                    st.warning(f"Overall Sentiment: {summary}")

                # Sentiment breakdown chart
                counts = sentiment_df["Sentiment"].value_counts().reset_index()
                counts.columns = ["Sentiment", "Count"]

                colour_map = {
                    "Positive": "#2E7D32",
                    "Negative": "#C62828",
                    "Neutral": "#757575",
                }
                fig_bar = px.bar(
                    counts,
                    x="Sentiment",
                    y="Count",
                    color="Sentiment",
                    color_discrete_map=colour_map,
                    title="Headline Sentiment Breakdown",
                )
                fig_bar.update_layout(height=350, margin=dict(l=40, r=40, t=40, b=40))
                st.plotly_chart(fig_bar, width="stretch")

                st.subheader("Individual Headlines")
                for _, row in sentiment_df.iterrows():
                    sentiment_tag = row["Sentiment"]
                    headline_text = (
                        f"**{row['Headline']}** — Polarity: `{row['polarity']}` "
                        f"| Subjectivity: `{row['subjectivity']}`"
                    )
                    if sentiment_tag == "Positive":
                        st.success(headline_text)
                    elif sentiment_tag == "Negative":
                        st.error(headline_text)
                    else:
                        st.info(headline_text)
