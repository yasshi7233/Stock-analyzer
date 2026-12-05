from datetime import date, datetime, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from streamlit_searchbox import st_searchbox

from analytics import (
    analyze_financial_statements,
    build_overall_summary,
    calculate_basic_risk,
    calculate_period_returns,
    calculate_yearly_performance,
    compute_normalized_comparison,
    explain_indicators,
    filter_history_by_period,
    format_large_number,
    format_market_state,
)
from backtest import DEFAULT_INITIAL_CAPITAL, plot_backtest, run_backtest
from fetch import (
    MARKET_INDICES,
    DataProviderError,
    fetch_company_overview,
    fetch_financial_statements,
    fetch_full_history,
    fetch_index_history,
    fetch_intraday_session,
    fetch_market_indices_snapshot,
    fetch_sec_filings,
    fetch_stock_data,
    search_stocks,
)
from indicators import add_macd, add_rsi, add_sma
from sentiment import (
    NEGATIVE_THRESHOLD,
    POSITIVE_THRESHOLD,
    fetch_market_news,
    fetch_news_and_verification,
    get_sentiment,
    get_sentiment_summary,
)
from ui_theme import (
    COLOR_NEGATIVE,
    COLOR_POSITIVE,
    COLOR_PRIMARY,
    COLOR_TEAL,
    COLOR_WARNING,
    GLOSSARY_TERMS,
    SEARCHBOX_STYLE_OVERRIDES,
    badge_html,
    inject_global_styles,
    render_app_header,
    render_glossary_control,
    render_index_card,
    render_market_welcome_banner,
    render_rsi_scale_bar,
    render_section_header,
    style_plotly_figure,
)
from validation import (
    check_analysis_readiness,
    clean_search_query,
    clean_ticker_input,
    validate_date_range,
    validate_ohlcv_dataframe,
    validate_ticker_format,
)

st.set_page_config(
    page_title="Stock Analyzer",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_styles()

SECTION_OPTIONS = [
    "Company Overview",
    "Market Analysis",
    "Financial Health",
    "News",
    "Compare Companies",
    "Backtesting",
]


def _format_company_option(item: dict) -> str:
    """Formats a stock search result with company name, ticker symbol, and exchange."""
    return f"{item['name']} ({item['symbol']}) — {item['exchange']}"


def _format_money(value: float | None, currency: str | None) -> str:
    """Formats a monetary value with its trading currency when available."""
    if value is None or pd.isna(value):
        return "Data unavailable"
    if currency:
        return f"{currency} {value:,.2f}"
    return f"{value:,.2f}"


def _pill_selector(label: str, options: list[str], default: str, key: str) -> str:
    """Renders compact segmented controls when available, falling back cleanly to horizontal radio."""
    if hasattr(st, "segmented_control"):
        val = st.segmented_control(label, options=options, default=default, key=key)
        return val if val in options else default
    idx = options.index(default) if default in options else 0
    return st.radio(label, options=options, index=idx, horizontal=True, key=key)


def _nav_to(section_name: str) -> None:
    """Switches the active navigation section cleanly via callback."""
    if section_name in SECTION_OPTIONS:
        st.session_state["active_section"] = section_name


def _toggle_landing_glossary() -> None:
    """Toggles the inline landing glossary drawer cleanly via callback."""
    st.session_state["landing_glossary_open"] = not st.session_state.get("landing_glossary_open", False)


# --- Cached Provider Wrappers (exceptions propagate and are never cached) ---
@st.cache_data(show_spinner=False, ttl=300)
def cached_search_stocks(query: str):
    """Caches equity search results keyed by normalized query string."""
    return search_stocks(query)


@st.cache_data(show_spinner=False, ttl=180)
def cached_market_indices_snapshot():
    """Caches benchmark market index snapshots."""
    return fetch_market_indices_snapshot()


@st.cache_data(show_spinner=False, ttl=180)
def cached_index_history(symbol: str, period: str):
    """Caches historical or intraday benchmark index series."""
    return fetch_index_history(symbol, period=period)


@st.cache_data(show_spinner=False, ttl=300)
def cached_market_news():
    """Caches recent broad market news headlines."""
    return fetch_market_news()


@st.cache_data(show_spinner=False, ttl=300)
def cached_fetch_data(ticker_symbol: str, start_d: date, end_d: date):
    """Caches date-bounded OHLCV data retrieval keyed by ticker and window."""
    return fetch_stock_data(ticker_symbol, start=start_d, end=end_d)


@st.cache_data(show_spinner=False, ttl=300)
def cached_fetch_full_history(ticker_symbol: str):
    """Caches full dividend-adjusted daily history."""
    return fetch_full_history(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=120)
def cached_fetch_intraday(ticker_symbol: str):
    """Caches 15-minute intraday bars for the latest session (1D view)."""
    return fetch_intraday_session(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=180)
def cached_fetch_overview(ticker_symbol: str):
    """Caches company profile and latest quote fields."""
    return fetch_company_overview(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=600)
def cached_fetch_financials(ticker_symbol: str):
    """Caches annual and quarterly accounting statements."""
    return fetch_financial_statements(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=600)
def cached_fetch_sec_filings(ticker_symbol: str):
    """Caches SEC EDGAR filings for US/ADR listings."""
    return fetch_sec_filings(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=300)
def cached_sentiment_data(ticker_symbol: str):
    """Caches basic Yahoo Finance news sentiment; provider errors propagate uncached."""
    return get_sentiment(ticker_symbol, raise_errors=True)


@st.cache_data(show_spinner=False, ttl=300)
def cached_news_verification(
    ticker_symbol: str,
    company_name: str | None,
    website: str | None,
    sec_filings_tuple: tuple,
    country: str | None,
):
    """Caches multi-source news retrieval and evidence verification."""
    filings_list = [dict(item) for item in sec_filings_tuple] if sec_filings_tuple else []
    return fetch_news_and_verification(
        ticker=ticker_symbol,
        company_name=company_name,
        website=website,
        sec_filings=filings_list,
        country=country,
    )


def _verify_direct_ticker(prefix: str, symbol: str) -> None:
    """Validates a direct ticker against Yahoo Finance market data before marking it as selected."""
    cleaned = clean_ticker_input(symbol)
    is_fmt_valid, fmt_err = validate_ticker_format(cleaned)
    if not is_fmt_valid:
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = fmt_err
        return

    try:
        probe_df, probe_meta = fetch_stock_data(cleaned, period="1mo")
        has_valid_ohlcv, ohlcv_err = validate_ohlcv_dataframe(probe_df)
    except DataProviderError as exc:
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = f"Unable to verify '{cleaned}' with Yahoo Finance: {exc}"
        return
    except Exception:
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = f"Unable to verify '{cleaned}' right now. Please try again."
        return

    if not has_valid_ohlcv:
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = (
            f"'{cleaned}' is not a recognized or active Yahoo Finance stock symbol ({ohlcv_err})."
        )
        return

    st.session_state[f"{prefix}_direct_company"] = {
        "symbol": cleaned,
        "name": probe_meta.get("shortName") or cleaned,
        "exchange": probe_meta.get("exchange") or "Direct Ticker",
    }
    st.session_state[f"{prefix}_direct_error"] = None


def _company_autocomplete(
    prefix: str,
    placeholder: str = "Company or ticker",
    label: str | None = None,
    in_sidebar: bool = True,
) -> dict | None:
    """Debounced dynamic equity search with Yahoo Finance suggestions and validated exact-ticker fallback."""
    for suffix, default_val in [
        ("results", []),
        ("last_query", ""),
        ("performed", False),
        ("error", None),
        ("direct_company", None),
        ("direct_error", None),
    ]:
        k = f"{prefix}_{suffix}"
        if k not in st.session_state:
            st.session_state[k] = default_val

    box_key = f"{prefix}_searchbox"
    container = st.sidebar if in_sidebar else st

    def _search_fn(searchterm: str) -> list[tuple[str, dict]]:
        cleaned = clean_search_query(searchterm)
        st.session_state[f"{prefix}_last_query"] = cleaned
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = None
        if box_key in st.session_state:
            st.session_state[box_key]["result"] = None

        if len(cleaned) < 2:
            st.session_state[f"{prefix}_results"] = []
            st.session_state[f"{prefix}_error"] = None
            st.session_state[f"{prefix}_performed"] = False
            return []

        try:
            results = cached_search_stocks(cleaned)
            st.session_state[f"{prefix}_results"] = results
            st.session_state[f"{prefix}_error"] = None
            st.session_state[f"{prefix}_performed"] = True
            return [(_format_company_option(item), item) for item in results]
        except DataProviderError as exc:
            st.session_state[f"{prefix}_results"] = []
            st.session_state[f"{prefix}_error"] = str(exc)
            st.session_state[f"{prefix}_performed"] = True
            return []
        except Exception:
            st.session_state[f"{prefix}_results"] = []
            st.session_state[f"{prefix}_error"] = "Unable to search Yahoo Finance right now. Please try again."
            st.session_state[f"{prefix}_performed"] = True
            return []

    def _reset_fn() -> None:
        st.session_state[f"{prefix}_results"] = []
        st.session_state[f"{prefix}_last_query"] = ""
        st.session_state[f"{prefix}_performed"] = False
        st.session_state[f"{prefix}_error"] = None
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = None

    def _submit_fn(_val) -> None:
        st.session_state[f"{prefix}_direct_company"] = None
        st.session_state[f"{prefix}_direct_error"] = None

    searchbox_kwargs = dict(
        placeholder=placeholder,
        label=label,
        default=None,
        clear_on_submit=False,
        edit_after_submit="option",
        debounce=450,
        min_execution_time=0,
        style_overrides=SEARCHBOX_STYLE_OVERRIDES,
        reset_function=_reset_fn,
        submit_function=_submit_fn,
        key=box_key,
    )
    if in_sidebar:
        with st.sidebar:
            selected = st_searchbox(_search_fn, **searchbox_kwargs)
    else:
        selected = st_searchbox(_search_fn, **searchbox_kwargs)

    last_q = st.session_state[f"{prefix}_last_query"]
    results = st.session_state[f"{prefix}_results"]
    err_msg = st.session_state[f"{prefix}_error"]
    performed = st.session_state[f"{prefix}_performed"]

    if selected is None and performed:
        if err_msg:
            container.error(err_msg)
            if container.button("Retry search", key=f"{prefix}_retry_btn", width="stretch"):
                if box_key in st.session_state:
                    st.session_state[box_key]["search"] = ""
                fresh_results = _search_fn(last_q)
                if box_key in st.session_state:
                    st.session_state[box_key]["search"] = last_q
                    st.session_state[box_key]["options_js"] = [
                        {"label": lbl, "value": i} for i, (lbl, _) in enumerate(fresh_results)
                    ]
                    st.session_state[box_key]["options_py"] = [val for _, val in fresh_results]
                st.rerun()
        elif not results:
            container.info(f"No matching equities found for '{last_q}'.")

    direct_company = st.session_state.get(f"{prefix}_direct_company")
    candidate_ticker = clean_ticker_input(last_q)
    is_candidate_valid, _ = validate_ticker_format(candidate_ticker)
    exact_in_results = any(item["symbol"].upper() == candidate_ticker for item in results)

    if selected is None and performed:
        should_offer_direct = bool(
            is_candidate_valid and (err_msg or not results or ("." in candidate_ticker and not exact_in_results))
        )
        if should_offer_direct and direct_company is None:
            container.button(
                f"Use exact ticker '{candidate_ticker}'",
                key=f"{prefix}_direct_btn",
                width="stretch",
                on_click=_verify_direct_ticker,
                args=(prefix, candidate_ticker),
                help="Verify and select this exact Yahoo Finance ticker symbol.",
            )
        elif not results and not is_candidate_valid:
            container.caption("Enter a valid company name or ticker format (e.g., AAPL, RELIANCE.NS).")

    if st.session_state.get(f"{prefix}_direct_error"):
        container.error(st.session_state[f"{prefix}_direct_error"])

    return selected if isinstance(selected, dict) else direct_company


def _run_full_company_analysis(
    active_company: dict,
    start_date: date,
    end_date: date,
    initial_capital: float,
) -> dict | None:
    """Fetches and computes all sections for the selected company, isolating non-critical failures."""
    active_symbol = active_company["symbol"]

    try:
        raw_df, metadata = cached_fetch_data(active_symbol, start_date, end_date)
    except DataProviderError as exc:
        st.session_state["analysis_data"] = None
        st.error(f"Unable to retrieve market data for '{active_symbol}': {exc}")
        return None
    except Exception:
        st.session_state["analysis_data"] = None
        st.error(
            f"Unable to connect to market data service for '{active_symbol}'. "
            "Please check your network connection and try again."
        )
        return None

    is_ohlcv_valid, ohlcv_err = validate_ohlcv_dataframe(raw_df)
    if not is_ohlcv_valid:
        st.session_state["analysis_data"] = None
        st.error(
            f"No usable price data found for '{active_symbol}' ({ohlcv_err}). "
            "The stock may be invalid, delisted, newly listed, or have no data in the selected date range."
        )
        return None

    overview = {
        "symbol": active_symbol,
        "name": active_company["name"],
        "exchange": active_company["exchange"],
        "currency": metadata.get("currency"),
        "financial_currency": metadata.get("currency"),
        "retrieved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        fetched_overview = cached_fetch_overview(active_symbol)
        if fetched_overview:
            for k, v in fetched_overview.items():
                if k == "currency":
                    continue
                if v is not None:
                    overview[k] = v
    except Exception:
        pass

    if overview.get("name") == active_symbol and metadata.get("shortName"):
        overview["name"] = metadata["shortName"]
    if (not overview.get("exchange") or overview.get("exchange") == "Direct Ticker") and metadata.get("exchange"):
        overview["exchange"] = metadata["exchange"]

    currency = metadata.get("currency")
    overview["currency"] = currency

    full_df = pd.DataFrame()
    price_adjustment = "Unadjusted daily prices (auto_adjust=False)"
    try:
        fetched_full, full_meta = cached_fetch_full_history(active_symbol)
        if fetched_full is not None and not fetched_full.empty:
            full_df = fetched_full
            price_adjustment = full_meta.get(
                "price_adjustment", "Dividend and split adjusted (auto_adjust=True)"
            )
    except Exception:
        full_df = pd.DataFrame()

    analysis_base_df = full_df if not full_df.empty else raw_df

    readiness = check_analysis_readiness(raw_df)
    full_readiness = check_analysis_readiness(analysis_base_df)
    working_df = analysis_base_df.copy()
    indicator_errors: dict[str, str] = {}

    if full_readiness["sma_20"]:
        try:
            working_df = add_sma(working_df, 20)
        except Exception as exc:
            indicator_errors["sma_20"] = str(exc)

    if full_readiness["sma_50"]:
        try:
            working_df = add_sma(working_df, 50)
        except Exception as exc:
            indicator_errors["sma_50"] = str(exc)

    if full_readiness["rsi_14"]:
        try:
            working_df = add_rsi(working_df, period=14)
        except Exception as exc:
            indicator_errors["rsi_14"] = str(exc)

    if full_readiness["macd"]:
        try:
            working_df = add_macd(working_df)
        except Exception as exc:
            indicator_errors["macd"] = str(exc)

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

    financials = {"currency": overview.get("financial_currency") or currency}
    try:
        financials = cached_fetch_financials(active_symbol)
    except Exception:
        pass

    fin_currency = financials.get("currency") or overview.get("financial_currency") or currency
    annual_fin = analyze_financial_statements(
        financials.get("annual_income", pd.DataFrame()),
        financials.get("annual_balance", pd.DataFrame()),
        currency=fin_currency,
        is_quarterly=False,
    )
    quarterly_fin = analyze_financial_statements(
        financials.get("quarterly_income", pd.DataFrame()),
        financials.get("quarterly_balance", pd.DataFrame()),
        currency=fin_currency,
        is_quarterly=True,
    )

    sentiment_error = None
    try:
        sentiment_df = cached_sentiment_data(active_symbol)
    except DataProviderError as exc:
        sentiment_df = pd.DataFrame()
        sentiment_error = str(exc)
    except Exception:
        sentiment_df = pd.DataFrame()
        sentiment_error = "Unable to retrieve news sentiment from Yahoo Finance right now."

    sec_filings: list[dict] = []
    if overview.get("country") == "United States" or overview.get("exchange") in (
        "NMS",
        "NYQ",
        "NGM",
        "NCM",
        "ASE",
        "NasdaqGS",
        "NYSE",
    ):
        try:
            sec_filings = cached_fetch_sec_filings(active_symbol)
        except Exception:
            sec_filings = []

    verified_result = {"articles_df": pd.DataFrame(), "error": None, "rss_available": False}
    has_provider_profile = bool(
        overview.get("website")
        or overview.get("sector")
        or overview.get("market_cap") is not None
        or not full_df.empty
    )
    if sentiment_error is None:
        if has_provider_profile:
            try:
                sec_tuple = tuple(
                    tuple(sorted((k, str(v)) for k, v in f.items() if k in ("date", "type", "title", "edgarUrl")))
                    for f in sec_filings
                )
                verified_result = cached_news_verification(
                    active_symbol,
                    overview.get("name"),
                    overview.get("website"),
                    sec_tuple,
                    overview.get("country"),
                )
                if sec_filings and verified_result.get("articles_df", pd.DataFrame()).empty:
                    verified_result = fetch_news_and_verification(
                        ticker=active_symbol,
                        company_name=overview.get("name"),
                        website=overview.get("website"),
                        sec_filings=sec_filings,
                        country=overview.get("country"),
                    )
            except Exception:
                verified_result = {"articles_df": pd.DataFrame(), "error": None, "rss_available": False}

        verified_df = verified_result.get("articles_df", pd.DataFrame())
        if verified_df.empty and sentiment_df is not None and not sentiment_df.empty:
            verified_df = sentiment_df.copy()
            verified_df["Publisher"] = "Yahoo Finance"
            verified_df["Published"] = "Date unavailable"
            verified_df["Link"] = ""
            verified_df["SentimentExplanation"] = verified_df["polarity"].apply(
                lambda p: f"Headline wording score {p:+.2f}."
            )
            verified_df["EvidenceStatus"] = "Unable to verify"
            verified_df["EvidenceExplanation"] = "Independent corroboration feed unavailable."
            verified_df["SupportingLinks"] = [[] for _ in range(len(verified_df))]
    else:
        verified_df = pd.DataFrame()

    period_returns_df = calculate_period_returns(analysis_base_df)
    yearly_perf_df = calculate_yearly_performance(analysis_base_df)
    indicator_explanations = explain_indicators(working_df, full_readiness)
    risk_full = calculate_basic_risk(analysis_base_df)
    overall_summary = build_overall_summary(
        overview=overview,
        period_returns_df=period_returns_df,
        risk_info=risk_full,
        indicator_explanations=indicator_explanations,
        annual_fin=annual_fin,
        news_df=verified_df,
        rss_available=verified_result.get("rss_available", False),
    )

    return {
        "symbol": active_symbol,
        "ticker": active_symbol,
        "company_name": overview.get("name") or active_company["name"],
        "exchange": overview.get("exchange") or active_company["exchange"],
        "start_date": start_date,
        "end_date": end_date,
        "bt_start_date": start_date,
        "bt_end_date": end_date,
        "initial_capital": float(initial_capital),
        "currency": currency,
        "fin_currency": fin_currency,
        "overview": overview,
        "raw_df": raw_df,
        "bt_raw_df": raw_df,
        "full_df": analysis_base_df,
        "working_df": working_df,
        "price_adjustment": price_adjustment,
        "readiness": readiness,
        "full_readiness": full_readiness,
        "indicator_errors": indicator_errors,
        "indicator_explanations": indicator_explanations,
        "period_returns_df": period_returns_df,
        "yearly_perf_df": yearly_perf_df,
        "risk_full": risk_full,
        "annual_fin": annual_fin,
        "quarterly_fin": quarterly_fin,
        "portfolio_df": portfolio_df,
        "trade_df": trade_df,
        "bt_processed_df": bt_processed_df,
        "metrics": metrics,
        "bt_error": bt_error,
        "sentiment_df": sentiment_df,
        "verified_news_df": verified_df,
        "rss_available": verified_result.get("rss_available", False),
        "sentiment_error": sentiment_error,
        "overall_summary": overall_summary,
    }


def _extract_header_snapshot(stored_payload: dict) -> tuple[float | None, float | None, float | None, str]:
    """Extracts latest price, previous close, % change, and formatted price label from stored payload."""
    ov = stored_payload["overview"]
    fdf = stored_payload["full_df"]
    curr = stored_payload["currency"]

    latest_px = ov.get("current_price")
    if latest_px is None and not fdf.empty:
        latest_px = float(fdf["Close"].iloc[-1])

    prev_px = ov.get("previous_close")
    if prev_px is None and len(fdf) >= 2:
        prev_px = float(fdf["Close"].iloc[-2])

    change_pct = None
    if latest_px is not None and prev_px and prev_px > 0:
        change_pct = ((latest_px - prev_px) / prev_px) * 100.0

    return latest_px, prev_px, change_pct, _format_money(latest_px, curr)


def _render_market_landing_dashboard() -> None:
    """Renders the colorful live market overview landing page before a company is analyzed."""
    render_market_welcome_banner()

    # Market Snapshot Header + Refresh
    hdr_col, ref_col = st.columns([5.2, 1.2])
    with hdr_col:
        st.markdown("### Global Market Snapshot")
    with ref_col:
        if st.button("Refresh Market", key="refresh_market_btn", width="stretch"):
            cached_market_indices_snapshot.clear()
            cached_index_history.clear()
            cached_market_news.clear()
            st.rerun()

    snapshots = cached_market_indices_snapshot()
    idx_cols = st.columns(4)
    for idx_num, (col, entry) in enumerate(zip(idx_cols, snapshots)):
        with col:
            render_index_card(entry, idx_num)

    if not any(item.get("available") for item in snapshots):
        st.warning("Live market index quotes are temporarily unavailable. You can still search and analyze any company in the sidebar.")

    # Interactive Market Chart (left) + Recent Market Headlines (right)
    left_col, right_col = st.columns([1.45, 1.0])

    with left_col:
        with st.container(border=True):
            st.markdown("### Market Performance")
            c_idx, c_per = st.columns([1.3, 1.4])
            index_map = {f"{name} ({sym})": sym for name, sym in MARKET_INDICES}
            with c_idx:
                chosen_label = st.selectbox(
                    "Market Index",
                    options=list(index_map.keys()),
                    key="landing_index_select",
                )
            with c_per:
                idx_period = _pill_selector(
                    "Period",
                    options=["1D", "1W", "1M", "1Y"],
                    default="1M",
                    key="landing_index_period",
                )

            chosen_sym = index_map[chosen_label]
            try:
                hist_df = cached_index_history(chosen_sym, idx_period)
            except Exception:
                hist_df = pd.DataFrame()

            if hist_df is not None and not hist_df.empty:
                start_v = float(hist_df["Close"].iloc[0])
                end_v = float(hist_df["Close"].iloc[-1])
                line_color = COLOR_PRIMARY if end_v >= start_v else COLOR_NEGATIVE
                fill_color = "rgba(79, 70, 229, 0.12)" if end_v >= start_v else "rgba(220, 38, 38, 0.10)"

                fig_idx = go.Figure(
                    go.Scatter(
                        x=hist_df.index,
                        y=hist_df["Close"],
                        mode="lines",
                        name=chosen_label,
                        line=dict(color=line_color, width=2.2),
                        fill="tozeroy",
                        fillcolor=fill_color,
                    )
                )
                style_plotly_figure(fig_idx, title=f"{chosen_label} · {idx_period}", height=320)
                fig_idx.update_yaxes(title_text="Index Level")
                fig_idx.update_xaxes(title_text="Date")
                st.plotly_chart(fig_idx, width="stretch", config={"displaylogo": False})
            else:
                st.info(f"Historical {idx_period} chart data is currently unavailable for {chosen_label}.")

    with right_col:
        with st.container(border=True):
            st.markdown("### Recent Market Headlines")
            headlines = cached_market_news()
            if not headlines:
                st.info("Recent market headlines are temporarily unavailable.")
            else:
                for item in headlines[:6]:
                    title = item["Headline"]
                    link = item.get("Link")
                    pub = item.get("Publisher") or "Market News"
                    dt_txt = item.get("Published") or "Date unavailable"
                    if link:
                        st.markdown(f"**[{title}]({link})**")
                    else:
                        st.markdown(f"**{title}**")
                    st.caption(f"{pub} · {dt_txt}")

    # Meaningful Quick Actions (No dummy company search buttons)
    st.markdown("### Quick Actions")
    qa1, qa2, qa3 = st.columns(3)
    with qa1:
        st.button(
            "Compare Companies",
            key="qa_compare_btn",
            width="stretch",
            on_click=_nav_to,
            args=("Compare Companies",),
        )
    with qa2:
        st.button(
            "Explore Market Analysis",
            key="qa_market_btn",
            width="stretch",
            on_click=_nav_to,
            args=("Market Analysis",),
        )
    with qa3:
        st.button(
            "Financial Glossary",
            key="qa_glossary_btn",
            width="stretch",
            on_click=_toggle_landing_glossary,
        )

    if st.session_state.get("landing_glossary_open"):
        with st.container(border=True):
            term = st.selectbox(
                "Select a Financial Term",
                options=list(GLOSSARY_TERMS.keys()),
                key="landing_glossary_select",
            )
            st.write(GLOSSARY_TERMS[term])


def _render_compare_companies(primary_company: dict | None = None) -> None:
    """Renders side-by-side comparison using the unified autocomplete search component."""
    render_section_header(
        "Compare Companies",
        "Compare business profiles, normalized historical growth, financial health, and recent news tone.",
    )

    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            st.markdown("#### Company A")
            comp_a = _company_autocomplete(
                "compare_a",
                placeholder="Company or ticker",
                in_sidebar=False,
            )
            if comp_a is None and primary_company is not None:
                comp_a = primary_company
                st.caption(f"Using analyzed company: {primary_company['name']} ({primary_company['symbol']})")
            elif comp_a is not None:
                st.markdown(
                    badge_html(f"{comp_a['name']} ({comp_a['symbol']}) · {comp_a['exchange']}", "info"),
                    unsafe_allow_html=True,
                )

    with col_b:
        with st.container(border=True):
            st.markdown("#### Company B")
            comp_b = _company_autocomplete(
                "compare_b",
                placeholder="Company or ticker",
                in_sidebar=False,
            )
            if comp_b is not None:
                st.markdown(
                    badge_html(f"{comp_b['name']} ({comp_b['symbol']}) · {comp_b['exchange']}", "teal"),
                    unsafe_allow_html=True,
                )

    c_ctrl1, c_ctrl2 = st.columns([2, 1])
    with c_ctrl1:
        cmp_period = _pill_selector(
            "Comparison Period",
            options=["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y"],
            default="1Y",
            key="compare_period_radio",
        )
    with c_ctrl2:
        hypo_amount = st.number_input(
            "Hypothetical Starting Amount",
            min_value=0.0,
            max_value=10000000.0,
            value=10000.0,
            step=1000.0,
            help="Illustrates how an equal starting amount in each stock's local currency would have changed historically.",
            key="compare_hypo_amount",
        )

    if not comp_a or not comp_b:
        st.info("Select both Company A and Company B above to generate a side-by-side comparison.")
        return

    if comp_a["symbol"] == comp_b["symbol"]:
        st.warning("Company A and Company B are the same listing. Select two different stocks.")
        return

    with st.spinner(f"Loading comparison data for {comp_a['symbol']} and {comp_b['symbol']}..."):
        try:
            ov_a = cached_fetch_overview(comp_a["symbol"])
        except Exception:
            ov_a = {"symbol": comp_a["symbol"], "name": comp_a["name"], "exchange": comp_a["exchange"]}
        try:
            ov_b = cached_fetch_overview(comp_b["symbol"])
        except Exception:
            ov_b = {"symbol": comp_b["symbol"], "name": comp_b["name"], "exchange": comp_b["exchange"]}

        try:
            df_a, _ = cached_fetch_full_history(comp_a["symbol"])
        except Exception:
            df_a = pd.DataFrame()
        try:
            df_b, _ = cached_fetch_full_history(comp_b["symbol"])
        except Exception:
            df_b = pd.DataFrame()

        try:
            fin_a_raw = cached_fetch_financials(comp_a["symbol"])
        except Exception:
            fin_a_raw = {}
        try:
            fin_b_raw = cached_fetch_financials(comp_b["symbol"])
        except Exception:
            fin_b_raw = {}

        try:
            news_a = fetch_news_and_verification(
                comp_a["symbol"], company_name=ov_a.get("name"), website=ov_a.get("website"), country=ov_a.get("country")
            ).get("articles_df", pd.DataFrame())
        except Exception:
            news_a = pd.DataFrame()
        try:
            news_b = fetch_news_and_verification(
                comp_b["symbol"], company_name=ov_b.get("name"), website=ov_b.get("website"), country=ov_b.get("country")
            ).get("articles_df", pd.DataFrame())
        except Exception:
            news_b = pd.DataFrame()

    name_a = ov_a.get("name") or comp_a["symbol"]
    name_b = ov_b.get("name") or comp_b["symbol"]
    curr_a = ov_a.get("currency")
    curr_b = ov_b.get("currency")
    fin_curr_a = fin_a_raw.get("currency") or curr_a
    fin_curr_b = fin_b_raw.get("currency") or curr_b

    st.markdown("### Company Profile")
    if not (curr_a and curr_b and curr_a == curr_b):
        st.info(
            f"Note: {name_a} trades in `{curr_a or 'Unavailable'}` and {name_b} trades in `{curr_b or 'Unavailable'}`. "
            "Absolute monetary values and local-currency returns are not converted across currencies."
        )

    info_table = pd.DataFrame(
        [
            {"Attribute": "Company Name", comp_a["symbol"]: name_a, comp_b["symbol"]: name_b},
            {"Attribute": "Sector", comp_a["symbol"]: ov_a.get("sector") or "Data unavailable", comp_b["symbol"]: ov_b.get("sector") or "Data unavailable"},
            {"Attribute": "Industry", comp_a["symbol"]: ov_a.get("industry") or "Data unavailable", comp_b["symbol"]: ov_b.get("industry") or "Data unavailable"},
            {"Attribute": "Exchange", comp_a["symbol"]: ov_a.get("exchange") or comp_a["exchange"], comp_b["symbol"]: ov_b.get("exchange") or comp_b["exchange"]},
            {"Attribute": "Trading Currency", comp_a["symbol"]: curr_a or "Data unavailable", comp_b["symbol"]: curr_b or "Data unavailable"},
            {
                "Attribute": "Market Cap (local currency)",
                comp_a["symbol"]: format_large_number(ov_a.get("market_cap"), curr_a),
                comp_b["symbol"]: format_large_number(ov_b.get("market_cap"), curr_b),
            },
        ]
    )
    st.dataframe(info_table, width="stretch", hide_index=True)

    st.markdown("### Normalized Historical Performance (Start = 100)")
    comp_res = compute_normalized_comparison(df_a, df_b, cmp_period, hypo_amount if hypo_amount > 0 else None)
    if not comp_res.get("available"):
        st.warning(comp_res.get("reason", "Historical comparison unavailable."))
    else:
        st.caption(
            f"{comp_res['overlapping_days']} overlapping trading days ({comp_res['start_date']} to {comp_res['end_date']}) "
            "using dividend-adjusted closing prices indexed to 100."
        )
        fig_cmp = go.Figure()
        fig_cmp.add_trace(
            go.Scatter(
                x=comp_res["norm_df"].index,
                y=comp_res["norm_df"]["A"],
                name=f"{name_a} ({comp_a['symbol']})",
                line=dict(color=COLOR_PRIMARY, width=2.2),
            )
        )
        fig_cmp.add_trace(
            go.Scatter(
                x=comp_res["norm_df"].index,
                y=comp_res["norm_df"]["B"],
                name=f"{name_b} ({comp_b['symbol']})",
                line=dict(color=COLOR_TEAL, width=2.2),
            )
        )
        style_plotly_figure(fig_cmp, title=f"Relative Performance ({cmp_period})", height=380)
        fig_cmp.update_yaxes(title_text="Indexed Value (Start = 100)")
        fig_cmp.update_xaxes(title_text="Date")
        st.plotly_chart(fig_cmp, width="stretch", config={"displaylogo": False})

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"{comp_a['symbol']} Return ({cmp_period})", f"{comp_res['return_a']:+.2f}%")
        m2.metric(f"{comp_b['symbol']} Return ({cmp_period})", f"{comp_res['return_b']:+.2f}%")
        ra_dd = comp_res["risk_a"].get("max_drawdown_pct")
        rb_dd = comp_res["risk_b"].get("max_drawdown_pct")
        m3.metric(f"{comp_a['symbol']} Max Drawdown", f"{ra_dd:.2f}%" if ra_dd is not None else "N/A")
        m4.metric(f"{comp_b['symbol']} Max Drawdown", f"{rb_dd:.2f}%" if rb_dd is not None else "N/A")

        if comp_res.get("hypothetical"):
            hyp = comp_res["hypothetical"]
            st.info(
                f"**Historical Illustration:** Starting with {hyp['start']:,.2f} units in each stock's local currency "
                f"on {comp_res['start_date']}, {comp_a['symbol']} would be **{curr_a or ''} {hyp['end_a']:,.2f}** "
                f"({comp_res['return_a']:+.2f}%) and {comp_b['symbol']} would be **{curr_b or ''} {hyp['end_b']:,.2f}** "
                f"({comp_res['return_b']:+.2f}%) by {comp_res['end_date']}."
            )

    st.markdown("### Financial Health (Latest Annual)")
    fin_a = analyze_financial_statements(
        fin_a_raw.get("annual_income", pd.DataFrame()),
        fin_a_raw.get("annual_balance", pd.DataFrame()),
        currency=fin_curr_a,
    )
    fin_b = analyze_financial_statements(
        fin_b_raw.get("annual_income", pd.DataFrame()),
        fin_b_raw.get("annual_balance", pd.DataFrame()),
        currency=fin_curr_b,
    )
    if ov_a.get("industry") != ov_b.get("industry"):
        st.caption(
            f"Comparability Note: {name_a} ({ov_a.get('industry') or 'Unknown industry'}) and "
            f"{name_b} ({ov_b.get('industry') or 'Unknown industry'}) operate in different industries."
        )

    la = fin_a.get("latest", {}) if fin_a.get("available") else {}
    lb = fin_b.get("latest", {}) if fin_b.get("available") else {}
    if la.get("Period Ending") and lb.get("Period Ending") and la["Period Ending"][:7] != lb["Period Ending"][:7]:
        st.caption(
            f"Reporting Calendar Note: Fiscal year ends differ ({comp_a['symbol']}: {la['Period Ending']} vs. "
            f"{comp_b['symbol']}: {lb['Period Ending']})."
        )

    def _fmt_pct(val):
        return f"{val:+.2f}%" if val is not None and pd.notna(val) else "Data unavailable"

    fin_cmp_table = pd.DataFrame(
        [
            {"Metric": "Latest Fiscal Period End", comp_a["symbol"]: la.get("Period Ending", "Data unavailable"), comp_b["symbol"]: lb.get("Period Ending", "Data unavailable")},
            {"Metric": "Revenue (local currency)", comp_a["symbol"]: format_large_number(la.get("Revenue"), fin_curr_a), comp_b["symbol"]: format_large_number(lb.get("Revenue"), fin_curr_b)},
            {"Metric": "Revenue Growth YoY", comp_a["symbol"]: _fmt_pct(la.get("Revenue Growth (%)")), comp_b["symbol"]: _fmt_pct(lb.get("Revenue Growth (%)"))},
            {"Metric": "Net Profit / Loss", comp_a["symbol"]: format_large_number(la.get("Net Profit / Loss"), fin_curr_a), comp_b["symbol"]: format_large_number(lb.get("Net Profit / Loss"), fin_curr_b)},
            {"Metric": "Profit Growth YoY", comp_a["symbol"]: _fmt_pct(la.get("Profit Growth (%)")), comp_b["symbol"]: _fmt_pct(lb.get("Profit Growth (%)"))},
            {"Metric": "Profit Margin", comp_a["symbol"]: f"{la['Profit Margin (%)']:.2f}%" if pd.notna(la.get("Profit Margin (%)")) else "Data unavailable", comp_b["symbol"]: f"{lb['Profit Margin (%)']:.2f}%" if pd.notna(lb.get("Profit Margin (%)")) else "Data unavailable"},
            {"Metric": "Total Debt", comp_a["symbol"]: format_large_number(la.get("Total Debt"), fin_curr_a), comp_b["symbol"]: format_large_number(lb.get("Total Debt"), fin_curr_b)},
        ]
    )
    st.dataframe(fin_cmp_table, width="stretch", hide_index=True)

    st.markdown("### News Sentiment Comparison")

    def _news_stats(ndf: pd.DataFrame) -> dict:
        if ndf is None or ndf.empty:
            return {"count": 0, "overall": "No articles available", "pos": "N/A", "neg": "N/A", "neu": "N/A", "avg": None}
        total = len(ndf)
        summary, avg = get_sentiment_summary(ndf)
        pos_pct = (ndf["Sentiment"] == "Positive").mean() * 100.0
        neg_pct = (ndf["Sentiment"] == "Negative").mean() * 100.0
        neu_pct = (ndf["Sentiment"] == "Neutral").mean() * 100.0
        return {
            "count": total,
            "overall": summary.split("|")[0].strip(),
            "pos": f"{pos_pct:.0f}%",
            "neg": f"{neg_pct:.0f}%",
            "neu": f"{neu_pct:.0f}%",
            "avg": avg,
        }

    na, nb = _news_stats(news_a), _news_stats(news_b)
    news_cmp_table = pd.DataFrame(
        [
            {"News Metric": "Articles Retrieved", comp_a["symbol"]: str(na["count"]), comp_b["symbol"]: str(nb["count"])},
            {"News Metric": "Overall Tone", comp_a["symbol"]: na["overall"], comp_b["symbol"]: nb["overall"]},
            {"News Metric": "Positive %", comp_a["symbol"]: na["pos"], comp_b["symbol"]: nb["pos"]},
            {"News Metric": "Negative %", comp_a["symbol"]: na["neg"], comp_b["symbol"]: nb["neg"]},
            {"News Metric": "Neutral %", comp_a["symbol"]: na["neu"], comp_b["symbol"]: nb["neu"]},
        ]
    )
    st.dataframe(news_cmp_table, width="stretch", hide_index=True)

    st.markdown("### Key Takeaways")
    bullets = []
    if comp_res.get("available"):
        if comp_res["return_a"] > comp_res["return_b"]:
            bullets.append(f"**Historical Return ({cmp_period}):** {name_a} had higher local-currency returns ({comp_res['return_a']:+.2f}% vs. {comp_res['return_b']:+.2f}%).")
        elif comp_res["return_b"] > comp_res["return_a"]:
            bullets.append(f"**Historical Return ({cmp_period}):** {name_b} had higher local-currency returns ({comp_res['return_b']:+.2f}% vs. {comp_res['return_a']:+.2f}%).")
        va = comp_res["risk_a"].get("daily_volatility_pct")
        vb = comp_res["risk_b"].get("daily_volatility_pct")
        if va is not None and vb is not None:
            calmer = name_a if va < vb else name_b
            bullets.append(f"**Daily Volatility:** {calmer} experienced smaller daily price swings (±{min(va, vb):.2f}% vs. ±{max(va, vb):.2f}%).")

    rga, rgb = la.get("Revenue Growth (%)"), lb.get("Revenue Growth (%)")
    if rga is not None and pd.notna(rga) and rgb is not None and pd.notna(rgb):
        stronger_rev = name_a if rga > rgb else name_b
        bullets.append(f"**Revenue Growth:** {stronger_rev} reported higher annual revenue growth ({max(rga, rgb):+.2f}% vs. {min(rga, rgb):+.2f}%).")

    pga, pgb = la.get("Profit Growth (%)"), lb.get("Profit Growth (%)")
    if pga is not None and pd.notna(pga) and pgb is not None and pd.notna(pgb):
        stronger_prof = name_a if pga > pgb else name_b
        bullets.append(f"**Profit Growth:** {stronger_prof} reported higher annual profit growth ({max(pga, pgb):+.2f}% vs. {min(pga, pgb):+.2f}%).")

    for b in bullets:
        st.markdown(f"- {b}")


# --- Initialize Core Session State ---
for key, default in [
    ("selected_company", None),
    ("analysis_data", None),
    ("active_section", SECTION_OPTIONS[0]),
    ("landing_glossary_open", False),
]:
    if key not in st.session_state:
        st.session_state[key] = default

if st.session_state.get("active_section") not in SECTION_OPTIONS:
    st.session_state["active_section"] = SECTION_OPTIONS[0]


# =====================================================================
# SIDEBAR (Cohesive Lavender-Indigo Sidebar)
# =====================================================================
st.sidebar.markdown(
    """
    <div class="sa-brand">
        <span class="sa-brand-badge">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="22 7 13.5 15.5 8.5 10.5 2 17"></polyline>
                <polyline points="16 7 22 7 22 13"></polyline>
            </svg>
        </span>
        <div>
            <div class="sa-brand-name">Stock Analyzer</div>
            <div class="sa-brand-sub">Market &amp; Equity Research</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

active_company = _company_autocomplete(
    "main_search",
    placeholder="Company or ticker",
    in_sidebar=True,
)
st.session_state["selected_company"] = active_company

if active_company is not None:
    st.sidebar.markdown(
        f"""
        <div class="sa-selected-box">
            <div class="sa-selected-name">{active_company['name']}</div>
            <div class="sa-selected-meta">{active_company['symbol']} · {active_company['exchange']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.sidebar.caption("Type 2+ characters for live stock suggestions.")

run_btn = st.sidebar.button(
    "Run Analysis",
    type="primary",
    disabled=(active_company is None),
    width="stretch",
)

st.sidebar.divider()

st.sidebar.radio(
    "Navigation",
    options=SECTION_OPTIONS,
    label_visibility="collapsed",
    key="active_section",
)

st.sidebar.divider()
render_glossary_control()


# Execute full analysis when Run Analysis is clicked
if run_btn:
    if active_company is None:
        st.session_state["analysis_data"] = None
        st.error("Select a valid company before running analysis.")
        st.stop()

    active_symbol = active_company["symbol"]
    is_ticker_valid, ticker_err = validate_ticker_format(active_symbol)
    if not is_ticker_valid:
        st.session_state["analysis_data"] = None
        st.error(ticker_err)
        st.stop()

    default_end = date.today()
    default_start = default_end - timedelta(days=365)
    cap_val = float(st.session_state.get("bt_capital_input", DEFAULT_INITIAL_CAPITAL))

    with st.spinner(f"Loading market, financial, and news data for {active_symbol}..."):
        payload = _run_full_company_analysis(active_company, default_start, default_end, cap_val)
        if payload is None:
            st.stop()
        st.session_state["analysis_data"] = payload
        st.session_state["bt_start_date"] = default_start
        st.session_state["bt_end_date"] = default_end


# =====================================================================
# MAIN WORKSPACE
# =====================================================================
active_section = st.session_state["active_section"]
stored = st.session_state.get("analysis_data")

if active_section == "Compare Companies":
    _render_compare_companies(primary_company=active_company)

elif stored is None:
    if active_section == "Company Overview":
        _render_market_landing_dashboard()
    else:
        render_section_header(
            active_section,
            f"Search a company in the sidebar and click Run Analysis to load {active_section}.",
        )
        st.info(
            f"No company has been analyzed yet. Use the sidebar search to select a stock and click **Run Analysis** to view {active_section}."
        )
        st.button(
            "Back to Market Overview",
            key="back_to_market_btn",
            on_click=_nav_to,
            args=("Company Overview",),
        )

else:
    current_symbol = active_company["symbol"] if active_company is not None else None
    inputs_changed = current_symbol != stored["symbol"]

    latest_px, prev_px, header_chg_pct, header_px_text = _extract_header_snapshot(stored)
    overview = stored["overview"]
    currency = stored["currency"]
    fin_currency = stored.get("fin_currency") or currency
    full_df = stored["full_df"]
    working_df = stored["working_df"]
    full_readiness = stored["full_readiness"]
    readiness = stored["readiness"]
    indicator_errors = stored.get("indicator_errors", {})

    if inputs_changed:
        render_app_header(
            company_name=stored["company_name"],
            symbol=stored["symbol"],
            exchange=stored["exchange"],
            sector=overview.get("sector") or "Data unavailable",
            price_text=header_px_text,
            change_pct=header_chg_pct,
            market_state_label=format_market_state(overview.get("market_state")),
            quote_timestamp=overview.get("quote_timestamp") or "Unavailable (delayed or historical)",
            fetched_at=overview.get("retrieved_at") or "Unknown",
        )
        if current_symbol is None:
            st.warning(
                f"Displayed header belongs to previous analysis (**{stored['company_name']} (`{stored['symbol']}`)**). "
                "Select a company and click **Run Analysis** to continue."
            )
        else:
            st.warning(
                f"Selected company changed to **{active_company['name']} (`{current_symbol}`)**. "
                f"Previous analysis was for **{stored['company_name']} (`{stored['symbol']}`)**. "
                "Click **Run Analysis** to load fresh results."
            )
    else:
        hdr_col, btn_col = st.columns([5.8, 1.1])
        with hdr_col:
            render_app_header(
                company_name=stored["company_name"],
                symbol=stored["symbol"],
                exchange=stored["exchange"],
                sector=overview.get("sector") or "Data unavailable",
                price_text=header_px_text,
                change_pct=header_chg_pct,
                market_state_label=format_market_state(overview.get("market_state")),
                quote_timestamp=overview.get("quote_timestamp") or "Unavailable (delayed or historical)",
                fetched_at=overview.get("retrieved_at") or "Unknown",
            )
        with btn_col:
            if st.button(
                "Refresh",
                width="stretch",
                help="Fetch latest quotes, financial statements, and news headlines.",
            ):
                cached_fetch_data.clear()
                cached_fetch_full_history.clear()
                cached_fetch_intraday.clear()
                cached_fetch_overview.clear()
                cached_fetch_financials.clear()
                cached_fetch_sec_filings.clear()
                cached_sentiment_data.clear()
                cached_news_verification.clear()
                refreshed = _run_full_company_analysis(
                    active_company,
                    stored["bt_start_date"],
                    stored["bt_end_date"],
                    stored["initial_capital"],
                )
                if refreshed is not None:
                    st.session_state["analysis_data"] = refreshed
                st.rerun()

        if not currency:
            st.caption("Trading currency unavailable from provider for this listing.")

        # ------------------------------------------
        # 1. COMPANY OVERVIEW
        # ------------------------------------------
        if active_section == "Company Overview":
            render_section_header(
                "Company Overview",
                "Business profile, market size, and overall observations synthesized from live data.",
            )

            o1, o2, o3, o4 = st.columns(4)
            o1.metric(
                "Market Capitalization",
                format_large_number(overview.get("market_cap"), currency),
                help="Total stock-market value of all company shares (Share Price × Total Shares).",
            )
            o2.metric("Industry", overview.get("industry") or "Data unavailable")
            o3.metric("Country", overview.get("country") or "Data unavailable")
            emp = overview.get("employees")
            o4.metric("Employees", f"{emp:,}" if emp is not None else "Data unavailable")

            col_left, col_right = st.columns([1.08, 1.0])
            with col_left:
                with st.container(border=True):
                    st.markdown("### Business Profile")
                    biz_summary = overview.get("business_summary")
                    if biz_summary:
                        if len(biz_summary) > 360:
                            st.write(biz_summary[:360].rsplit(" ", 1)[0] + "...")
                            with st.expander("Read full business description"):
                                st.write(biz_summary)
                        else:
                            st.write(biz_summary)
                    else:
                        st.info("Business description unavailable from Yahoo Finance.")

                    site = overview.get("website")
                    if site:
                        st.caption(f"Official Website: [{site}]({site})")

            with col_right:
                with st.container(border=True):
                    st.markdown("### Overall Summary")
                    overall = stored["overall_summary"]
                    for point in overall["summary_points"]:
                        st.markdown(f"- {point}")
                    st.caption("Synthesized strictly from retrieved data; informational only.")

            pos_col, risk_col = st.columns(2)
            with pos_col:
                st.markdown("#### Positive Observations")
                if overall["positives"]:
                    for pos in overall["positives"]:
                        st.markdown(f'<div class="sa-obs-item sa-obs-pos">{pos}</div>', unsafe_allow_html=True)
                else:
                    st.info("No standout positive highlights from available metrics.")
            with risk_col:
                st.markdown("#### Potential Risks")
                if overall["concerns"]:
                    for con in overall["concerns"]:
                        st.markdown(f'<div class="sa-obs-item sa-obs-warn">{con}</div>', unsafe_allow_html=True)
                else:
                    st.info("No major risks flagged from available metrics.")

            if overall["missing_info"]:
                with st.expander("Data availability notes"):
                    for miss in overall["missing_info"]:
                        st.markdown(f"- {miss}")

        # ------------------------------------------
        # 2. MARKET ANALYSIS
        # ------------------------------------------
        elif active_section == "Market Analysis":
            render_section_header(
                "Market Analysis",
                "Interactive price charts, SMA/RSI/MACD indicators, historical returns, and risk metrics.",
            )

            ctrl1, ctrl2 = st.columns([3.0, 1.5])
            with ctrl1:
                chart_period = _pill_selector(
                    "Time Period",
                    options=["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y", "MAX"],
                    default="1Y",
                    key="analysis_chart_period",
                )
            with ctrl2:
                chart_type = _pill_selector(
                    "Chart Type",
                    options=["Line Chart", "Candlestick Chart"],
                    default="Line Chart",
                    key="analysis_chart_style",
                )

            opt1, opt2, opt3, opt4, opt5 = st.columns([1.0, 1.0, 1.0, 1.0, 1.1])
            with opt1:
                show_volume = st.checkbox("Volume", value=True, key="show_volume")
            with opt2:
                show_sma = st.checkbox(
                    "SMA (20/50)",
                    value=True,
                    key="show_sma",
                    help="20-day and 50-day Simple Moving Averages.",
                )
            with opt3:
                show_rsi = st.checkbox(
                    "RSI (14)",
                    value=True,
                    key="show_rsi",
                    help="14-day Relative Strength Index (0–100 momentum).",
                )
            with opt4:
                show_macd = st.checkbox(
                    "MACD",
                    value=True,
                    key="show_macd",
                    help="Moving Average Convergence Divergence momentum lines.",
                )
            with opt5:
                use_custom_range = False
                with st.popover("Custom Dates", width="stretch"):
                    use_custom_range = st.checkbox("Use custom dates", value=False, key="use_custom_chart_dates")
                    c_start = st.date_input(
                        "From",
                        value=date.today() - timedelta(days=365),
                        key="chart_custom_start",
                    )
                    c_end = st.date_input("To", value=date.today(), key="chart_custom_end")
                    is_c_valid, c_err = validate_date_range(c_start, c_end)
                    if use_custom_range and not is_c_valid:
                        st.error(c_err)

            is_intraday_1d = (not use_custom_range) and (chart_period == "1D")
            if use_custom_range:
                is_c_valid, c_err = validate_date_range(c_start, c_end)
                if not is_c_valid:
                    st.error(c_err)
                    plot_df = pd.DataFrame()
                else:
                    mask = (working_df.index >= pd.Timestamp(c_start)) & (working_df.index <= pd.Timestamp(c_end))
                    plot_df = working_df.loc[mask].copy()
                    if plot_df.empty:
                        st.info("No trading sessions found in that custom range.")
            elif is_intraday_1d:
                with st.spinner(f"Loading intraday session for {stored['symbol']}..."):
                    try:
                        plot_df = cached_fetch_intraday(stored["symbol"])
                    except Exception:
                        plot_df = pd.DataFrame()
                if plot_df.empty:
                    st.warning(
                        f"Intraday 1D data is unavailable for '{stored['symbol']}'. Select 1W or another period."
                    )
            else:
                plot_df = filter_history_by_period(working_df, chart_period)

            if not plot_df.empty:
                data_notes = []
                if not is_intraday_1d:
                    if show_sma and not full_readiness["sma_20"]:
                        data_notes.append(f"SMA (20) requires at least 20 trading days ({full_readiness['total_rows']} available).")
                    if show_sma and not full_readiness["sma_50"]:
                        data_notes.append(f"SMA (50) requires at least 50 trading days ({full_readiness['total_rows']} available).")
                    if show_rsi and not full_readiness["rsi_14"]:
                        data_notes.append(f"RSI (14) requires at least 15 trading days ({full_readiness['total_rows']} available).")
                    if show_macd and not full_readiness["macd"]:
                        data_notes.append(f"MACD requires at least 26 trading days ({full_readiness['total_rows']} available).")
                for err_key, err_msg in indicator_errors.items():
                    data_notes.append(f"{err_key.upper()} calculation error: {err_msg}")
                if data_notes:
                    st.info(" ".join(data_notes))

                can_plot_rsi = (not is_intraday_1d) and show_rsi and full_readiness["rsi_14"] and "RSI" in plot_df.columns
                can_plot_macd = (not is_intraday_1d) and show_macd and full_readiness["macd"] and "MACD" in plot_df.columns

                rows_needed = 1 + (1 if show_volume else 0) + (1 if can_plot_rsi else 0) + (1 if can_plot_macd else 0)
                if rows_needed == 1:
                    row_heights = [1.0]
                elif rows_needed == 2:
                    row_heights = [0.7, 0.3]
                elif rows_needed == 3:
                    row_heights = [0.54, 0.23, 0.23]
                else:
                    row_heights = [0.48, 0.17, 0.17, 0.18]

                fig = make_subplots(
                    rows=rows_needed,
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.04,
                    row_heights=row_heights,
                )

                if chart_type == "Candlestick Chart":
                    fig.add_trace(
                        go.Candlestick(
                            x=plot_df.index,
                            open=plot_df["Open"],
                            high=plot_df["High"],
                            low=plot_df["Low"],
                            close=plot_df["Close"],
                            increasing_line_color=COLOR_POSITIVE,
                            decreasing_line_color=COLOR_NEGATIVE,
                            name="Price (OHLC)",
                        ),
                        row=1,
                        col=1,
                    )
                else:
                    fig.add_trace(
                        go.Scatter(
                            x=plot_df.index,
                            y=plot_df["Close"],
                            name="Close Price",
                            line=dict(color=COLOR_PRIMARY, width=2.2),
                        ),
                        row=1,
                        col=1,
                    )

                if not is_intraday_1d and show_sma:
                    if "SMA_20" in plot_df.columns:
                        fig.add_trace(
                            go.Scatter(x=plot_df.index, y=plot_df["SMA_20"], name="SMA 20", line=dict(color=COLOR_TEAL, width=1.5)),
                            row=1,
                            col=1,
                        )
                    if "SMA_50" in plot_df.columns:
                        fig.add_trace(
                            go.Scatter(x=plot_df.index, y=plot_df["SMA_50"], name="SMA 50", line=dict(color="#7C3AED", width=1.5)),
                            row=1,
                            col=1,
                        )

                current_row = 2
                if show_volume:
                    fig.add_bar(
                        x=plot_df.index,
                        y=plot_df["Volume"],
                        name="Volume",
                        marker_color="rgba(129, 140, 248, 0.55)",
                        row=current_row,
                        col=1,
                    )
                    current_row += 1

                if can_plot_rsi:
                    fig.add_trace(
                        go.Scatter(x=plot_df.index, y=plot_df["RSI"], name="RSI (14)", line=dict(color="#7C3AED", width=1.6)),
                        row=current_row,
                        col=1,
                    )
                    fig.add_hline(y=70, line_dash="dash", line_color=COLOR_NEGATIVE, row=current_row, col=1)
                    fig.add_hline(y=30, line_dash="dash", line_color=COLOR_POSITIVE, row=current_row, col=1)
                    current_row += 1

                if can_plot_macd:
                    fig.add_trace(
                        go.Scatter(x=plot_df.index, y=plot_df["MACD"], name="MACD", line=dict(color=COLOR_PRIMARY, width=1.5)),
                        row=current_row,
                        col=1,
                    )
                    fig.add_trace(
                        go.Scatter(x=plot_df.index, y=plot_df["MACD_Signal"], name="Signal", line=dict(color=COLOR_TEAL, width=1.5)),
                        row=current_row,
                        col=1,
                    )
                    fig.add_bar(
                        x=plot_df.index,
                        y=plot_df["MACD_Hist"],
                        name="MACD Hist",
                        marker_color="rgba(129, 140, 248, 0.55)",
                        row=current_row,
                        col=1,
                    )

                style_plotly_figure(fig, height=560 if rows_needed >= 3 else 450)
                st.plotly_chart(fig, width="stretch", config={"displaylogo": False})

                p_last = float(plot_df["Close"].iloc[-1])
                p_first = float(plot_df["Close"].iloc[0])
                p_pct = ((p_last - p_first) / p_first) * 100.0 if p_first != 0 else 0.0
                pm1, pm2, pm3, pm4 = st.columns(4)
                pm1.metric("Window End Close", _format_money(p_last, currency), delta=f"{p_pct:+.2f}%")
                pm2.metric("Window High", _format_money(float(plot_df["High"].max()), currency))
                pm3.metric("Window Low", _format_money(float(plot_df["Low"].min()), currency))
                avg_vol = plot_df["Volume"].dropna().mean()
                pm4.metric("Avg Volume (Window)", f"{int(avg_vol):,}" if pd.notna(avg_vol) else "N/A")

            st.divider()

            st.markdown("### Technical Indicators")
            ind_exp = stored["indicator_explanations"]
            st.caption(f"Calculated as of `{ind_exp.get('as_of_date', 'N/A')}`. Historical descriptions only, not investment signals.")

            ic1, ic2, ic3 = st.columns(3)
            with ic1:
                sma_blk = ind_exp.get("sma", {})
                with st.container(border=True):
                    st.markdown("#### Moving Averages (SMA 20/50)")
                    if sma_blk.get("available") and sma_blk.get("sma50") is not None:
                        v20, v50 = sma_blk["sma20"], sma_blk["sma50"]
                        st.markdown(
                            badge_html("Uptrend (20 > 50)" if v20 > v50 else "Soft Trend (20 < 50)", "positive" if v20 > v50 else "negative"),
                            unsafe_allow_html=True,
                        )
                        st.metric("SMA 20", f"{v20:,.2f}", delta=f"{((v20 - v50) / v50) * 100:+.2f}% vs SMA 50")
                    elif sma_blk.get("available"):
                        st.metric("SMA 20", f"{sma_blk['sma20']:,.2f}")
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(sma_blk.get("plain_english", "N/A"))

            with ic2:
                rsi_blk = ind_exp.get("rsi", {})
                with st.container(border=True):
                    st.markdown("#### RSI (14-Day)")
                    if rsi_blk.get("available"):
                        render_rsi_scale_bar(rsi_blk["value"])
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(rsi_blk.get("plain_english", "N/A"))

            with ic3:
                macd_blk = ind_exp.get("macd", {})
                with st.container(border=True):
                    st.markdown("#### MACD (12/26/9)")
                    if macd_blk.get("available"):
                        m_val, s_val = macd_blk["macd"], macd_blk["signal"]
                        st.markdown(
                            badge_html("Above Signal" if m_val > s_val else "Below Signal", "positive" if m_val > s_val else "negative"),
                            unsafe_allow_html=True,
                        )
                        st.metric("MACD Line", f"{m_val:.3f}", delta=f"Signal {s_val:.3f}")
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(macd_blk.get("plain_english", "N/A"))

            st.divider()

            st.markdown("### Historical Returns & Risk")
            st.caption(f"Price basis: {stored['price_adjustment']}.")

            perf_col1, perf_col2 = st.columns([1.0, 1.3])
            with perf_col1:
                ret_df = stored["period_returns_df"]
                if ret_df is not None and not ret_df.empty:
                    disp_ret = ret_df.copy()
                    disp_ret["Performance"] = disp_ret.apply(
                        lambda r: (
                            f"{r['Return (%)']:+.2f}%"
                            if pd.notna(r["Return (%)"])
                            else r["Status"]
                        ),
                        axis=1,
                    )
                    st.dataframe(disp_ret[["Period", "Reference Date", "Performance"]], width="stretch", hide_index=True)
                else:
                    st.info("Period return history unavailable.")

            with perf_col2:
                yr_df = stored["yearly_perf_df"]
                if yr_df is not None and not yr_df.empty:
                    yr_colors = [COLOR_POSITIVE if v >= 0 else COLOR_NEGATIVE for v in yr_df["Return (%)"]]
                    fig_yr = go.Figure(
                        go.Bar(
                            x=yr_df["Year"],
                            y=yr_df["Return (%)"],
                            marker_color=yr_colors,
                            text=[f"{v:+.1f}%" for v in yr_df["Return (%)"]],
                            textposition="outside",
                            name="Annual Return (%)",
                        )
                    )
                    style_plotly_figure(fig_yr, title="Calendar Year Returns (%)", height=320)
                    fig_yr.update_yaxes(title_text="Return (%)")
                    fig_yr.update_xaxes(title_text="Year")
                    st.plotly_chart(fig_yr, width="stretch", config={"displaylogo": False})
                else:
                    st.info("At least two calendar years of data are needed for yearly bars.")

            risk_window = calculate_basic_risk(plot_df) if not plot_df.empty and not is_intraday_1d else stored["risk_full"]
            if risk_window.get("available"):
                rc1, rc2, rc3, rc4 = st.columns(4)
                rc1.metric("Daily Volatility", f"±{risk_window['daily_volatility_pct']:.2f}%", help="Average magnitude of daily price swings.")
                rc2.metric("Max Drawdown", f"{risk_window['max_drawdown_pct']:.2f}%", help="Worst historical peak-to-bottom drop in this window.")
                rc3.metric("Best Single Day", f"{risk_window['largest_gain_pct']:+.2f}%", delta=risk_window["largest_gain_date"])
                rc4.metric("Worst Single Day", f"{risk_window['largest_loss_pct']:+.2f}%", delta=risk_window["largest_loss_date"])

                st.markdown(f"- {risk_window['volatility_explanation']}")
                st.markdown(f"- {risk_window['drawdown_explanation']}")
                st.markdown(f"- {risk_window['extremes_explanation']}")
            else:
                st.info("Not enough daily observations in this window to compute risk metrics.")

        # ------------------------------------------
        # 3. FINANCIAL HEALTH
        # ------------------------------------------
        elif active_section == "Financial Health":
            render_section_header(
                "Financial Health",
                f"Periodic accounting statements in reporting currency: {fin_currency or 'Data unavailable'}.",
            )

            fin_view = _pill_selector(
                "Reporting Frequency",
                options=["Annual", "Quarterly"],
                default="Annual",
                key="fin_freq_radio",
            )
            is_q = fin_view == "Quarterly"
            if is_q:
                st.caption("Quarterly figures cover ~3-month periods and differ from 12-month annual totals.")

            fin_data = stored["quarterly_fin"] if is_q else stored["annual_fin"]
            if not fin_data.get("available"):
                st.warning(f"{fin_view} financial statements are unavailable from Yahoo Finance for '{stored['symbol']}'.")
            else:
                fin_tbl = fin_data["table"]
                latest_fin = fin_data["latest"]

                fc1, fc2, fc3 = st.columns(3)
                fc1.metric(
                    f"Revenue ({latest_fin['Period Ending']})",
                    format_large_number(latest_fin.get("Revenue"), fin_currency),
                    delta=f"{latest_fin['Revenue Growth (%)']:+.2f}%" if pd.notna(latest_fin.get("Revenue Growth (%)")) else None,
                    help="Total business revenue before expenses.",
                )
                fc2.metric(
                    "Net Profit / Loss",
                    format_large_number(latest_fin.get("Net Profit / Loss"), fin_currency),
                    delta=f"{latest_fin['Profit Growth (%)']:+.2f}%" if pd.notna(latest_fin.get("Profit Growth (%)")) else None,
                    help="Bottom-line profit after all expenses and taxes.",
                )
                fc3.metric(
                    "Profit Margin",
                    f"{latest_fin['Profit Margin (%)']:.2f}%" if pd.notna(latest_fin.get("Profit Margin (%)")) else "Data unavailable",
                    help="Percentage of revenue converted into net profit.",
                )

                fc4, fc5, fc6 = st.columns(3)
                fc4.metric("Total Debt", format_large_number(latest_fin.get("Total Debt"), fin_currency))
                fc5.metric("Total Assets", format_large_number(latest_fin.get("Total Assets"), fin_currency))
                fc6.metric("Latest Period End", latest_fin["Period Ending"])

                fig_fin = go.Figure()
                if fin_tbl["Revenue"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Revenue"], name="Revenue", marker_color=COLOR_PRIMARY)
                if fin_tbl["Net Profit / Loss"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Net Profit / Loss"], name="Net Profit / Loss", marker_color=COLOR_POSITIVE)
                if fin_tbl["Total Debt"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Total Debt"], name="Total Debt", marker_color=COLOR_WARNING)
                style_plotly_figure(fig_fin, title=f"{fin_view} Revenue, Profit & Debt ({fin_currency or 'Local Currency'})", height=360)
                fig_fin.update_layout(barmode="group")
                fig_fin.update_xaxes(title_text="Fiscal Period")
                fig_fin.update_yaxes(title_text=f"Amount ({fin_currency or 'Currency'})")
                st.plotly_chart(fig_fin, width="stretch", config={"displaylogo": False})

                st.markdown("### Key Financial Observations")
                for obs in fin_data["observations"]:
                    st.markdown(f"- {obs}")

                display_fin = pd.DataFrame({"Period Ending": fin_tbl["Period Ending"]})
                display_fin["Revenue"] = fin_tbl["Revenue"].apply(lambda v: format_large_number(v, fin_currency))
                display_fin["Net Profit / Loss"] = fin_tbl["Net Profit / Loss"].apply(lambda v: format_large_number(v, fin_currency))
                display_fin["Total Debt"] = fin_tbl["Total Debt"].apply(lambda v: format_large_number(v, fin_currency))
                display_fin["Total Assets"] = fin_tbl["Total Assets"].apply(lambda v: format_large_number(v, fin_currency))
                display_fin["Profit Margin (%)"] = fin_tbl["Profit Margin (%)"].apply(lambda v: f"{v:.2f}%" if pd.notna(v) else "Data unavailable")
                display_fin["Revenue Growth (%)"] = fin_tbl["Revenue Growth (%)"].apply(lambda v: f"{v:+.2f}%" if pd.notna(v) else "Data unavailable")
                display_fin["Profit Growth (%)"] = fin_tbl["Profit Growth (%)"].apply(lambda v: f"{v:+.2f}%" if pd.notna(v) else "Data unavailable")
                st.dataframe(display_fin, width="stretch", hide_index=True)

        # ------------------------------------------
        # 4. NEWS & VERIFICATION
        # ------------------------------------------
        elif active_section == "News":
            render_section_header(
                "News",
                "Headline wording tone paired separately with evidence verification across official and independent sources.",
            )

            sentiment_error = stored.get("sentiment_error")
            news_df = stored.get("verified_news_df", pd.DataFrame())

            if sentiment_error:
                st.warning(f"News sentiment unavailable: {sentiment_error}")
            elif news_df is None or news_df.empty:
                st.info(f"No recent news headlines available from Yahoo Finance for '{stored['symbol']}'.")
            else:
                f1, f2, f3 = st.columns([1.2, 1.6, 1.0])
                with f1:
                    tone_filter = st.selectbox("Tone", options=["All news", "Positive", "Negative", "Neutral"], key="news_tone_filter")
                with f2:
                    ev_filter = st.selectbox(
                        "Evidence Status",
                        options=[
                            "All evidence statuses",
                            "With supporting evidence only",
                            "Official confirmation found",
                            "Supported by multiple independent sources",
                            "Reported but not officially confirmed",
                            "Conflicting information found",
                            "Unable to verify",
                        ],
                        key="news_ev_filter",
                    )
                with f3:
                    sort_order = st.selectbox("Sort", options=["Newest First", "Oldest First"], key="news_sort_order")

                summary, avg_pol = get_sentiment_summary(news_df)
                total_n = len(news_df)
                pos_pct = (news_df["Sentiment"] == "Positive").mean() * 100.0
                neg_pct = (news_df["Sentiment"] == "Negative").mean() * 100.0
                neu_pct = (news_df["Sentiment"] == "Neutral").mean() * 100.0
                verified_count = int(
                    news_df["EvidenceStatus"]
                    .isin(["Official confirmation found", "Supported by multiple independent sources"])
                    .sum()
                )

                n1, n2, n3, n4, n5 = st.columns(5)
                n1.metric("Articles Analyzed", str(total_n))
                n2.metric("Positive", f"{pos_pct:.0f}%")
                n3.metric("Negative", f"{neg_pct:.0f}%")
                n4.metric("Neutral", f"{neu_pct:.0f}%")
                n5.metric("Corroborated", f"{verified_count} / {total_n}")

                if avg_pol is None:
                    st.info("Sentiment data could not be computed.")
                elif avg_pol > POSITIVE_THRESHOLD:
                    st.success(f"Overall Sentiment: {summary}")
                elif avg_pol < NEGATIVE_THRESHOLD:
                    st.error(f"Overall Sentiment: {summary}")
                else:
                    st.warning(f"Overall Sentiment: {summary}")

                counts = news_df["Sentiment"].value_counts().reset_index()
                counts.columns = ["Sentiment", "Count"]
                colour_map = {"Positive": COLOR_POSITIVE, "Negative": COLOR_NEGATIVE, "Neutral": "#818CF8"}
                fig_bar = px.bar(counts, x="Sentiment", y="Count", color="Sentiment", color_discrete_map=colour_map)
                style_plotly_figure(fig_bar, title="Headline Tone Distribution", height=280)
                st.plotly_chart(fig_bar, width="stretch", config={"displaylogo": False})

                filtered_news = news_df.copy()
                if tone_filter != "All news":
                    filtered_news = filtered_news[filtered_news["Sentiment"] == tone_filter]
                if ev_filter == "With supporting evidence only":
                    filtered_news = filtered_news[
                        filtered_news["EvidenceStatus"].isin(
                            ["Official confirmation found", "Supported by multiple independent sources"]
                        )
                    ]
                elif ev_filter != "All evidence statuses":
                    filtered_news = filtered_news[filtered_news["EvidenceStatus"] == ev_filter]

                if sort_order == "Oldest First":
                    filtered_news = filtered_news.iloc[::-1]

                st.markdown(f"### Articles ({len(filtered_news)} showing)")
                if filtered_news.empty:
                    st.info("No articles match the selected filters.")
                else:
                    for _, row in filtered_news.iterrows():
                        s_tag = row["Sentiment"]
                        s_variant = "positive" if s_tag == "Positive" else ("negative" if s_tag == "Negative" else "neutral")
                        ev_status = row.get("EvidenceStatus", "Unable to verify")
                        ev_variant = (
                            "positive"
                            if ev_status == "Official confirmation found"
                            else (
                                "info"
                                if ev_status == "Supported by multiple independent sources"
                                else ("neutral" if ev_status == "Reported but not officially confirmed" else "warning")
                            )
                        )
                        with st.container(border=True):
                            if row.get("Link"):
                                st.markdown(f"**[{row['Headline']}]({row['Link']})**")
                            else:
                                st.markdown(f"**{row['Headline']}**")
                            st.markdown(
                                badge_html(f"{s_tag} ({row['polarity']:+.2f})", s_variant)
                                + " "
                                + badge_html(ev_status, ev_variant)
                                + f' <span style="font-size:12px; color:#475569;">· {row.get("Publisher", "Unknown")} · {row.get("Published", "Date unavailable")}</span>',
                                unsafe_allow_html=True,
                            )
                            st.caption(f"{row.get('SentimentExplanation', '')} | {row.get('EvidenceExplanation', '')}")
                            links = row.get("SupportingLinks") or []
                            if links:
                                st.markdown("Supporting sources: " + " · ".join(f"[{lbl}]({url})" for lbl, url in links))

        # ------------------------------------------
        # 5. BACKTESTING
        # ------------------------------------------
        elif active_section == "Backtesting":
            render_section_header(
                "Backtesting",
                "SMA 20/50 crossover simulation (100% invested when SMA 20 > SMA 50, zero fees, daily close execution).",
            )

            bc1, bc2, bc3 = st.columns([1.2, 1.0, 1.0])
            with bc1:
                bt_capital = st.number_input(
                    "Starting Capital",
                    min_value=1000.0,
                    max_value=10000000.0,
                    value=float(stored["initial_capital"]),
                    step=1000.0,
                    format="%.2f",
                    key="bt_capital_input",
                )
            with bc2:
                bt_start = st.date_input("Backtest Start Date", value=stored["bt_start_date"], key="bt_start_date")
            with bc3:
                bt_end = st.date_input("Backtest End Date", value=stored["bt_end_date"], key="bt_end_date")

            is_bt_date_valid, bt_date_err = validate_date_range(bt_start, bt_end)
            if not is_bt_date_valid:
                st.error(f"Invalid backtest date range: {bt_date_err}")
            else:
                if bt_start != stored["bt_start_date"] or bt_end != stored["bt_end_date"]:
                    with st.spinner(f"Updating backtest window for {stored['symbol']}..."):
                        try:
                            new_bt_df, _ = cached_fetch_data(stored["symbol"], bt_start, bt_end)
                            ok_bt, ok_bt_err = validate_ohlcv_dataframe(new_bt_df)
                            if not ok_bt:
                                stored["bt_error"] = f"No usable price data in range ({ok_bt_err})."
                            elif not check_analysis_readiness(new_bt_df)["backtest"]:
                                stored["bt_error"] = "SMA 20/50 crossover backtest requires at least 51 trading days of data."
                            else:
                                stored["bt_raw_df"] = new_bt_df
                                p_df, t_df, proc_df, m_dict = run_backtest(new_bt_df, initial_cash=float(bt_capital))
                                stored["portfolio_df"] = p_df
                                stored["trade_df"] = t_df
                                stored["bt_processed_df"] = proc_df
                                stored["metrics"] = m_dict
                                stored["initial_capital"] = float(bt_capital)
                                stored["bt_error"] = None
                            stored["bt_start_date"] = bt_start
                            stored["bt_end_date"] = bt_end
                        except Exception as exc:
                            stored["bt_error"] = str(exc)
                elif float(bt_capital) != stored["initial_capital"]:
                    if not check_analysis_readiness(stored["bt_raw_df"])["backtest"]:
                        stored["initial_capital"] = float(bt_capital)
                    else:
                        try:
                            p_df, t_df, proc_df, m_dict = run_backtest(
                                stored["bt_raw_df"], initial_cash=float(bt_capital)
                            )
                            stored["portfolio_df"] = p_df
                            stored["trade_df"] = t_df
                            stored["bt_processed_df"] = proc_df
                            stored["metrics"] = m_dict
                            stored["initial_capital"] = float(bt_capital)
                            stored["bt_error"] = None
                        except ValueError as ve:
                            stored["bt_error"] = str(ve)
                        except Exception as exc:
                            stored["bt_error"] = str(exc)

                if stored["bt_error"]:
                    st.warning(f"Backtest cannot be completed: {stored['bt_error']}")
                else:
                    metrics = stored["metrics"]
                    portfolio_df = stored["portfolio_df"]
                    trade_df = stored["trade_df"]
                    bt_processed_df = stored["bt_processed_df"]

                    c1, c2, c3, c4, c5 = st.columns(5)
                    c1.metric("Starting Capital", _format_money(metrics["initial_capital"], currency))
                    c2.metric(
                        "Final Portfolio Value",
                        _format_money(metrics["final_value"], currency),
                        delta=f"{metrics['strategy_return_pct']:+.2f}%",
                    )
                    c3.metric("Strategy Return", f"{metrics['strategy_return_pct']:+.2f}%")
                    c4.metric("Buy-and-Hold Return", f"{metrics['buy_hold_return_pct']:+.2f}%")
                    c5.metric("Simulated Trades", str(metrics["total_trades"]))

                    bt_fig = plot_backtest(portfolio_df, trade_df, bt_processed_df)
                    style_plotly_figure(bt_fig, title="Portfolio Value vs. Stock Price & Signals", height=420)
                    st.plotly_chart(bt_fig, width="stretch", config={"displaylogo": False})

                    st.markdown("### Trade Log")
                    if trade_df is not None and not trade_df.empty:
                        st.dataframe(trade_df, width="stretch", hide_index=True)
                    else:
                        st.info("No buy/sell crossover signals occurred during the selected period.")
