from datetime import date, datetime, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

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
    DataProviderError,
    fetch_company_overview,
    fetch_financial_statements,
    fetch_full_history,
    fetch_intraday_session,
    fetch_sec_filings,
    fetch_stock_data,
    search_stocks,
)
from indicators import add_macd, add_rsi, add_sma
from sentiment import (
    NEGATIVE_THRESHOLD,
    POSITIVE_THRESHOLD,
    fetch_news_and_verification,
    get_sentiment,
    get_sentiment_summary,
)
from ui_theme import (
    COLOR_NEGATIVE,
    COLOR_POSITIVE,
    COLOR_PRIMARY,
    COLOR_WARNING,
    SECTION_ACCENTS,
    badge_html,
    inject_global_styles,
    render_app_header,
    render_callout,
    render_feature_card,
    render_getting_started_guide,
    render_glossary_expander,
    render_rsi_scale_bar,
    render_section_header,
    render_welcome_banner,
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

# Configure page layout and visual identity (sidebar expanded on startup)
st.set_page_config(
    page_title="Stock Analyzer",
    layout="wide",
    page_icon="📈",
    initial_sidebar_state="expanded",
)
inject_global_styles()

SECTION_OPTIONS = [
    "🏢 Company Overview",
    "📈 Market & Stock Analysis",
    "💼 Financial Health",
    "📰 News & Verification",
    "⚖️ Compare Companies",
    "🧪 Backtesting",
]

SECTION_SUMMARIES = {
    "🏢 Company Overview": (
        "Understand what the company does, its size, market status, and an overall summary of strengths and risks."
    ),
    "📈 Market & Stock Analysis": (
        "Explore live share prices, multi-year growth charts, trading activity, price fluctuations, and technical indicators."
    ),
    "💼 Financial Health": (
        "Check revenue, net profit, profit margin, assets, and total debt across recent annual or quarterly reports."
    ),
    "📰 News & Verification": (
        "Read recent news headlines, see their positive/negative wording tone, and check independent supporting evidence."
    ),
    "⚖️ Compare Companies": (
        "Place any two companies side by side to compare growth charts, business fundamentals, and news tone."
    ),
    "🧪 Backtesting": (
        "Test how a simple moving-average crossover rule would have performed on historical prices (educational only)."
    ),
}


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
    """Uses st.segmented_control when available (Streamlit >=1.40), with horizontal radio fallback."""
    if hasattr(st, "segmented_control"):
        val = st.segmented_control(label, options=options, default=default, key=key)
        return val if val in options else default
    idx = options.index(default) if default in options else 0
    return st.radio(label, options=options, index=idx, horizontal=True, key=key)


# --- Cached Fetch Helpers (exceptions are never cached) ---
@st.cache_data(show_spinner=False, ttl=300)
def cached_search_stocks(query: str):
    """Caches equity search results keyed by normalized search query."""
    return search_stocks(query)


@st.cache_data(show_spinner=False, ttl=300)
def cached_fetch_data(ticker_symbol: str, start_d: date, end_d: date):
    """Caches custom-range market data retrieval keyed by ticker and date range."""
    return fetch_stock_data(ticker_symbol, start=start_d, end=end_d)


@st.cache_data(show_spinner=False, ttl=300)
def cached_fetch_full_history(ticker_symbol: str):
    """Caches full dividend-adjusted daily history for period returns, indicators, and charts."""
    return fetch_full_history(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=120)
def cached_fetch_intraday(ticker_symbol: str):
    """Caches 15-minute intraday bars for the latest trading session (1D view)."""
    return fetch_intraday_session(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=180)
def cached_fetch_overview(ticker_symbol: str):
    """Caches company overview metadata and latest quote fields."""
    return fetch_company_overview(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=600)
def cached_fetch_financials(ticker_symbol: str):
    """Caches annual and quarterly financial statements."""
    return fetch_financial_statements(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=600)
def cached_fetch_sec_filings(ticker_symbol: str):
    """Caches SEC EDGAR filings list for US/ADR companies."""
    return fetch_sec_filings(ticker_symbol)


@st.cache_data(show_spinner=False, ttl=300)
def cached_sentiment_data(ticker_symbol: str):
    """Caches basic Yahoo Finance news sentiment; provider errors propagate and are not cached."""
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


def _run_full_company_analysis(
    active_company: dict,
    start_date: date,
    end_date: date,
    initial_capital: float,
) -> dict | None:
    """Fetches and computes all sections for a selected company, isolating non-critical failures."""
    active_symbol = active_company["symbol"]

    # Step 1: Primary OHLCV check (for selected range & backtest compatibility)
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

    # Step 2: Overview, full dividend-adjusted history, statements, and filings (non-blocking)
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

    # Preserve currency extracted by fetch_stock_data (None if unavailable)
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

    # Step 3: Check observation readiness & compute technical indicators on full history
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

    # Step 4: Run preserved SMA 20/50 Crossover Backtest independently on selected range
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

    # Step 5: Financial statements (Annual & Quarterly)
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

    # Step 6: News Sentiment & Evidence Verification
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

    # Precompute analytics summaries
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
        "initial_capital": float(initial_capital),
        "currency": currency,
        "fin_currency": fin_currency,
        "overview": overview,
        "raw_df": raw_df,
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


def _render_company_picker_inline(prefix: str, default_company: dict | None = None) -> dict | None:
    """Reusable search & selection widget for comparing two companies."""
    label_suffix = "A" if prefix.endswith("a") else "B"
    if f"{prefix}_results" not in st.session_state:
        st.session_state[f"{prefix}_results"] = []
    if f"{prefix}_searched" not in st.session_state:
        st.session_state[f"{prefix}_searched"] = False
    if f"{prefix}_selected" not in st.session_state:
        st.session_state[f"{prefix}_selected"] = default_company
    if f"{prefix}_select_box" not in st.session_state:
        st.session_state[f"{prefix}_select_box"] = (
            _format_company_option(default_company) if default_company else None
        )

    with st.form(f"{prefix}_search_form", border=False):
        q = st.text_input(
            f"Search Company {label_suffix}",
            placeholder="Company name or ticker, e.g., Infosys, Apple, Reliance",
            key=f"{prefix}_query",
        )
        submitted = st.form_submit_button("Search", width="stretch")

    if submitted:
        cleaned = clean_search_query(q)
        if not cleaned:
            st.warning("Please enter a company name or ticker symbol.")
        else:
            with st.spinner(f"Searching for '{cleaned}'..."):
                try:
                    res = cached_search_stocks(cleaned)
                    st.session_state[f"{prefix}_results"] = res
                    st.session_state[f"{prefix}_searched"] = True
                    if len(res) == 1 and res[0]["symbol"].upper() == cleaned.upper():
                        st.session_state[f"{prefix}_selected"] = res[0]
                        st.session_state[f"{prefix}_select_box"] = _format_company_option(res[0])
                    else:
                        st.session_state[f"{prefix}_selected"] = None
                        st.session_state[f"{prefix}_select_box"] = None
                except DataProviderError as exc:
                    st.error(str(exc))

    results = st.session_state[f"{prefix}_results"]
    if results:
        opt_map = {_format_company_option(item): item for item in results}
        if st.session_state.get(f"{prefix}_select_box") not in opt_map:
            st.session_state[f"{prefix}_select_box"] = None
        chosen = st.selectbox(
            "Select matching listing",
            options=list(opt_map.keys()),
            key=f"{prefix}_select_box",
            placeholder="Choose company and exchange...",
        )
        st.session_state[f"{prefix}_selected"] = opt_map.get(chosen) if chosen else None
    elif st.session_state.get(f"{prefix}_searched"):
        st.info("No matching equities found on Yahoo Finance. Try another company name or ticker.")

    return st.session_state.get(f"{prefix}_selected")


def _render_compare_companies_tab(primary_company: dict | None = None):
    """Renders Feature 5: Side-by-side comparison of two companies."""
    render_section_header(
        "⚖️",
        "Compare Two Companies",
        "Search and select two companies to compare business profile, normalized historical growth, financial health, and news sentiment.",
        section_name="Compare Companies",
    )
    render_callout(
        "What does this comparison tell me?",
        "Comparing two stocks side by side highlights differences in scale, business growth, price swings, and media tone. "
        "Charts normalize both stocks to 100 at the start date so returns can be compared fairly even if share prices differ.",
        accent_color=SECTION_ACCENTS["Compare Companies"],
    )

    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            st.markdown("#### Company A")
            comp_a = _render_company_picker_inline("compare_a", default_company=primary_company)
            if comp_a:
                st.markdown(
                    badge_html(f"Selected: {comp_a['name']} ({comp_a['symbol']})", "info"),
                    unsafe_allow_html=True,
                )
    with col_b:
        with st.container(border=True):
            st.markdown("#### Company B")
            comp_b = _render_company_picker_inline("compare_b", default_company=None)
            if comp_b:
                st.markdown(
                    badge_html(f"Selected: {comp_b['name']} ({comp_b['symbol']})", "warning"),
                    unsafe_allow_html=True,
                )

    c_ctrl1, c_ctrl2 = st.columns([2, 1])
    with c_ctrl1:
        cmp_period = _pill_selector(
            "Comparison Time Period",
            options=["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y"],
            default="1Y",
            key="compare_period_radio",
        )
    with c_ctrl2:
        hypo_amount = st.number_input(
            "Hypothetical Starting Amount (Historical Illustration)",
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
        st.warning("Company A and Company B are the same stock. Pick two different stocks for a meaningful comparison.")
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

    # A. Company Information Comparison
    st.markdown("### 1. Company Profile Comparison")
    same_trading_curr = bool(curr_a and curr_b and curr_a == curr_b)
    if not same_trading_curr:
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

    # B. Historical Stock Performance Comparison
    st.markdown("### 2. Normalized Historical Stock Performance (Start = 100)")
    comp_res = compute_normalized_comparison(df_a, df_b, cmp_period, hypo_amount if hypo_amount > 0 else None)
    if not comp_res.get("available"):
        st.warning(comp_res.get("reason", "Historical comparison unavailable."))
    else:
        st.caption(
            f"Comparing {comp_res['overlapping_days']} overlapping trading days ({comp_res['start_date']} to {comp_res['end_date']}) "
            "using dividend-adjusted local-currency closing prices indexed to 100."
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
                line=dict(color="#EA580C", width=2.2),
            )
        )
        style_plotly_figure(fig_cmp, title=f"Relative Performance (Base 100 • {cmp_period})", height=400)
        fig_cmp.update_yaxes(title_text="Indexed Value (Start = 100)")
        fig_cmp.update_xaxes(title_text="Date")
        st.plotly_chart(fig_cmp, width="stretch")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"{comp_a['symbol']} Return ({cmp_period})", f"{comp_res['return_a']:+.2f}%")
        m2.metric(f"{comp_b['symbol']} Return ({cmp_period})", f"{comp_res['return_b']:+.2f}%")
        ra_dd = comp_res["risk_a"].get("max_drawdown_pct")
        rb_dd = comp_res["risk_b"].get("max_drawdown_pct")
        m3.metric(f"{comp_a['symbol']} Max Decline", f"{ra_dd:.2f}%" if ra_dd is not None else "N/A")
        m4.metric(f"{comp_b['symbol']} Max Decline", f"{rb_dd:.2f}%" if rb_dd is not None else "N/A")

        if comp_res.get("hypothetical"):
            hyp = comp_res["hypothetical"]
            st.info(
                f"**Historical Illustration (Not a Future Prediction):** Starting with {hyp['start']:,.2f} units "
                f"in each stock's local currency on {comp_res['start_date']}, {comp_a['symbol']} would be "
                f"**{curr_a or ''} {hyp['end_a']:,.2f}** ({comp_res['return_a']:+.2f}%) and {comp_b['symbol']} would be "
                f"**{curr_b or ''} {hyp['end_b']:,.2f}** ({comp_res['return_b']:+.2f}%) by {comp_res['end_date']}."
            )

    # C. Financial Comparison
    st.markdown("### 3. Financial Comparison (Latest Annual Statements)")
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
            f"Reporting Calendar Note: Latest fiscal year ends differ ({comp_a['symbol']}: {la['Period Ending']} vs. "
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

    # D. News Comparison
    st.markdown("### 4. Recent News Sentiment Comparison")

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
    if na["count"] == 0 or nb["count"] == 0:
        st.caption("Note: Missing news articles indicate coverage was not found—not negative sentiment.")

    # E. Category-wise Simple Summary
    st.markdown("### 5. Category-Wise Summary")
    bullets = []
    if comp_res.get("available"):
        if comp_res["return_a"] > comp_res["return_b"]:
            bullets.append(f"**Historical Stock Return ({cmp_period}):** {name_a} delivered higher local-currency returns ({comp_res['return_a']:+.2f}% vs. {comp_res['return_b']:+.2f}%).")
        elif comp_res["return_b"] > comp_res["return_a"]:
            bullets.append(f"**Historical Stock Return ({cmp_period}):** {name_b} delivered higher local-currency returns ({comp_res['return_b']:+.2f}% vs. {comp_res['return_a']:+.2f}%).")
        else:
            bullets.append(f"**Historical Stock Return ({cmp_period}):** Both stocks delivered identical returns ({comp_res['return_a']:+.2f}%).")

        va = comp_res["risk_a"].get("daily_volatility_pct")
        vb = comp_res["risk_b"].get("daily_volatility_pct")
        if va is not None and vb is not None:
            calmer = name_a if va < vb else name_b
            bullets.append(f"**Price Fluctuations:** {calmer} had smaller daily price swings (±{min(va, vb):.2f}% vs. ±{max(va, vb):.2f}%).")

    rga, rgb = la.get("Revenue Growth (%)"), lb.get("Revenue Growth (%)")
    if rga is not None and pd.notna(rga) and rgb is not None and pd.notna(rgb):
        stronger_rev = name_a if rga > rgb else name_b
        bullets.append(f"**Revenue Growth:** {stronger_rev} reported stronger latest annual revenue growth ({max(rga, rgb):+.2f}% vs. {min(rga, rgb):+.2f}%).")

    pga, pgb = la.get("Profit Growth (%)"), lb.get("Profit Growth (%)")
    if pga is not None and pd.notna(pga) and pgb is not None and pd.notna(pgb):
        stronger_prof = name_a if pga > pgb else name_b
        bullets.append(f"**Profit Performance:** {stronger_prof} showed stronger latest annual profit growth ({max(pga, pgb):+.2f}% vs. {min(pga, pgb):+.2f}%).")

    if na["avg"] is not None and nb["avg"] is not None:
        more_pos = name_a if na["avg"] > nb["avg"] else name_b
        bullets.append(f"**Recent News Tone:** {more_pos} had a more positive average headline polarity ({max(na['avg'], nb['avg']):+.3f} vs. {min(na['avg'], nb['avg']):+.3f}).")

    for b in bullets:
        st.markdown(f"- {b}")
    st.caption("Category-level observations only; no overall score or investment advice is assigned.")
    render_glossary_expander()


# --- Initialize Session State ---
for key, default in [
    ("search_results", []),
    ("last_search_query", ""),
    ("search_performed", False),
    ("search_error", None),
    ("search_validation_error", None),
    ("selected_company", None),
    ("company_select", None),
    ("manual_confirmed_company", None),
    ("direct_ticker_error", None),
    ("analysis_data", None),
    ("active_section", SECTION_OPTIONS[0]),
    ("sidebar_search_input", ""),
    ("example_search_hint", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

if st.session_state.get("active_section") not in SECTION_OPTIONS:
    st.session_state["active_section"] = SECTION_OPTIONS[0]


def _navigate_to_section(section_name: str) -> None:
    """Switches the active dashboard section cleanly via callback."""
    if section_name in SECTION_OPTIONS:
        st.session_state["active_section"] = section_name
        st.session_state["example_search_hint"] = None


def _execute_sidebar_search(raw_query: str) -> None:
    """Runs live Yahoo Finance company/ticker search and preserves ambiguous matches for user confirmation."""
    cleaned_query = clean_search_query(raw_query)
    st.session_state["manual_confirmed_company"] = None
    st.session_state["direct_ticker_error"] = None
    st.session_state["example_search_hint"] = None

    if not cleaned_query:
        st.session_state["search_validation_error"] = "Please enter a company name or ticker symbol to search."
        st.session_state["search_error"] = None
        st.session_state["search_results"] = []
        st.session_state["search_performed"] = False
        st.session_state["selected_company"] = None
        st.session_state["company_select"] = None
        return

    st.session_state["search_validation_error"] = None
    try:
        results = cached_search_stocks(cleaned_query)
        st.session_state["search_results"] = results
        st.session_state["last_search_query"] = cleaned_query
        st.session_state["search_performed"] = True
        st.session_state["search_error"] = None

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
        st.session_state["search_error"] = "Unexpected error while searching Yahoo Finance. Please try again."
        st.session_state["selected_company"] = None
        st.session_state["company_select"] = None


def _trigger_example_search(example_query: str) -> None:
    """Populates the single sidebar search field with an example company and fetches live matches."""
    st.session_state["sidebar_search_input"] = example_query
    _execute_sidebar_search(example_query)
    st.session_state["example_search_hint"] = example_query


def _confirm_manual_ticker(symbol: str) -> None:
    """Validates a direct ticker against Yahoo Finance market data before marking it as selected."""
    cleaned = clean_ticker_input(symbol)
    is_fmt_valid, fmt_err = validate_ticker_format(cleaned)
    if not is_fmt_valid:
        st.session_state["manual_confirmed_company"] = None
        st.session_state["selected_company"] = None
        st.session_state["direct_ticker_error"] = fmt_err
        return

    try:
        probe_df, probe_meta = fetch_stock_data(cleaned, period="1mo")
        has_valid_ohlcv, ohlcv_err = validate_ohlcv_dataframe(probe_df)
    except DataProviderError as exc:
        st.session_state["manual_confirmed_company"] = None
        st.session_state["selected_company"] = None
        st.session_state["direct_ticker_error"] = (
            f"Unable to verify '{cleaned}' with Yahoo Finance: {exc}"
        )
        return
    except Exception:
        st.session_state["manual_confirmed_company"] = None
        st.session_state["selected_company"] = None
        st.session_state["direct_ticker_error"] = (
            f"Unable to verify '{cleaned}' with Yahoo Finance right now. Please try again."
        )
        return

    if not has_valid_ohlcv:
        st.session_state["manual_confirmed_company"] = None
        st.session_state["selected_company"] = None
        st.session_state["direct_ticker_error"] = (
            f"'{cleaned}' is not a recognized or active Yahoo Finance stock symbol ({ohlcv_err})."
        )
        return

    company_obj = {
        "symbol": cleaned,
        "name": probe_meta.get("shortName") or cleaned,
        "exchange": probe_meta.get("exchange") or "Direct Ticker",
    }
    st.session_state["manual_confirmed_company"] = company_obj
    st.session_state["selected_company"] = company_obj
    st.session_state["direct_ticker_error"] = None
    st.session_state["example_search_hint"] = None


def _extract_header_snapshot(stored_payload: dict) -> tuple[float | None, float | None, float | None, str, str]:
    """Computes latest price, previous close, % change, formatted price, and date window label from stored payload."""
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

    price_text = _format_money(latest_px, curr)
    window_label = f"{stored_payload['start_date']} to {stored_payload['end_date']}"
    return latest_px, prev_px, change_pct, price_text, window_label


# =====================================================================
# SIDEBAR (Exact Order: Branding -> Single Search -> Results -> Selected -> Settings -> Run Analysis)
# =====================================================================

# 1. Application Branding
st.sidebar.markdown(
    """
    <div class="sa-brand-box">
        <div class="sa-brand-title">📈 Stock Analyzer</div>
        <div class="sa-brand-sub">Beginner-Friendly Global Equity Research</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 2 & 3. Single Company Search Input + Search Button (Enter or Click)
with st.sidebar.form("company_search_form", border=False):
    search_query_raw = st.text_input(
        label="Search Company or Ticker",
        placeholder="Company name or ticker",
        key="sidebar_search_input",
        help="Enter any company name or exact Yahoo Finance ticker (e.g., Apple, Tata Steel, AAPL, TATASTEEL.NS).",
    )
    search_submitted = st.form_submit_button("Search", width="stretch")

if search_submitted:
    with st.sidebar:
        with st.spinner("Searching Yahoo Finance equities..."):
            _execute_sidebar_search(search_query_raw)

# 4. Search Results & Integrated Ticker Fallback (No separate checkbox or second text field)
active_company = None
if st.session_state["search_validation_error"]:
    st.sidebar.warning(st.session_state["search_validation_error"])
elif st.session_state["search_performed"]:
    results = st.session_state["search_results"]
    last_q = st.session_state["last_search_query"]
    candidate_ticker = clean_ticker_input(last_q)
    is_candidate_valid, _ = validate_ticker_format(candidate_ticker)
    exact_in_results = any(item["symbol"].upper() == candidate_ticker for item in results)

    if results:
        option_map = {_format_company_option(item): item for item in results}
        selected_label = st.sidebar.selectbox(
            "Select matching company & exchange",
            options=list(option_map.keys()),
            key="company_select",
            placeholder="Choose a listing...",
            help="Select the exact stock exchange listing (e.g., NSE, BSE, NASDAQ, NYSE).",
        )
        selected_option = option_map.get(selected_label) if selected_label else None
        st.session_state["selected_company"] = selected_option
        active_company = selected_option
    else:
        if st.session_state["search_error"]:
            st.sidebar.error(st.session_state["search_error"])
        else:
            st.sidebar.info(f"No matching equities found for '{last_q}'.")

    # Integrated exact-ticker fallback in the same search flow when exact symbol isn't selected from results
    looks_like_explicit_ticker = bool(
        is_candidate_valid and (not results or st.session_state["search_error"] or ("." in candidate_ticker and not exact_in_results))
    )
    if looks_like_explicit_ticker and active_company is None:
        if (
            st.session_state["manual_confirmed_company"]
            and st.session_state["manual_confirmed_company"]["symbol"] == candidate_ticker
        ):
            active_company = st.session_state["manual_confirmed_company"]
            st.session_state["selected_company"] = active_company
        else:
            st.sidebar.button(
                f"Use exact ticker '{candidate_ticker}'",
                key="use_direct_ticker_btn",
                width="stretch",
                on_click=_confirm_manual_ticker,
                args=(candidate_ticker,),
                help="Verify and select this exact Yahoo Finance ticker without needing a separate input field.",
            )
    elif not results and not is_candidate_valid:
        st.sidebar.caption("Tip: Check company spelling or enter a valid ticker format (e.g., AAPL, RELIANCE.NS).")

    if st.session_state.get("direct_ticker_error"):
        st.sidebar.error(st.session_state["direct_ticker_error"])

# 5. Selected Company Info Card
if active_company is not None:
    st.sidebar.markdown(
        f"""
        <div class="sa-selected-card">
            <div class="label">Selected Company</div>
            <div class="name">{active_company['name']}</div>
            <div class="meta">{active_company['symbol']} · {active_company['exchange']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.sidebar.caption("Search and pick a listing above to enable analysis.")

# 6. Indicator Display Settings (Collapsed Expander)
with st.sidebar.expander("📊 Indicator Display Options", expanded=False):
    show_sma = st.checkbox(
        "Show SMA (20/50)",
        value=True,
        help="Overlays 20-day and 50-day Simple Moving Averages and enables the crossover backtest.",
    )
    show_rsi = st.checkbox(
        "Show RSI (14)",
        value=True,
        help="Displays the 14-day Relative Strength Index (0-100 momentum gauge).",
    )
    show_macd = st.checkbox(
        "Show MACD",
        value=True,
        help="Displays Moving Average Convergence Divergence momentum lines.",
    )

# 7. Custom Date Range & Backtest Settings (Collapsed Expander)
with st.sidebar.expander("📅 Custom Date Range & Backtest Settings", expanded=False):
    end_date = st.date_input(
        "End Date",
        value=date.today(),
        help="End of the custom window used for historical window stats and strategy backtesting.",
    )
    start_date = st.date_input(
        "Start Date",
        value=date.today() - timedelta(days=365),
        help="Start of the custom window used for historical window stats and strategy backtesting.",
    )
    is_date_valid, date_err_msg = validate_date_range(start_date, end_date)
    if not is_date_valid:
        st.error(date_err_msg)

    initial_capital = st.number_input(
        "Starting Capital",
        min_value=1000.0,
        max_value=10000000.0,
        value=float(DEFAULT_INITIAL_CAPITAL),
        step=1000.0,
        format="%.2f",
        help="Hypothetical starting portfolio cash for the SMA 20/50 crossover simulation.",
    )

# 8. Full-Width Prominent Primary Run Analysis Action Button (Always at Bottom)
run_btn = st.sidebar.button(
    "Run Analysis",
    type="primary",
    disabled=(active_company is None),
    width="stretch",
)


# Execute analysis when Run Analysis is pressed
if run_btn:
    if active_company is None:
        st.session_state["analysis_data"] = None
        st.error("Please search and select a valid company before running analysis.")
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

    with st.spinner(f"Fetching live market, financial, and news data for {active_symbol}..."):
        payload = _run_full_company_analysis(active_company, start_date, end_date, initial_capital)
        if payload is None:
            st.stop()
        st.session_state["analysis_data"] = payload
        st.session_state["active_section"] = SECTION_OPTIONS[0]
        st.session_state["example_search_hint"] = None


# =====================================================================
# SINGLE CLEAN TOP SECTION NAVIGATION
# =====================================================================
st.radio(
    "Navigation",
    options=SECTION_OPTIONS,
    horizontal=True,
    label_visibility="collapsed",
    key="active_section",
)
active_section = st.session_state["active_section"]
stored = st.session_state.get("analysis_data")


# Compare Companies is directly usable from navigation in any state
if active_section == "⚖️ Compare Companies":
    _render_compare_companies_tab(primary_company=active_company)

elif stored is None:
    if active_section == "🏢 Company Overview":
        # Startup Welcome Dashboard
        render_welcome_banner()

        if st.session_state.get("example_search_hint"):
            ex_q = st.session_state["example_search_hint"]
            if active_company is not None:
                st.success(
                    f"Exact match selected for **{ex_q}**: **{active_company['name']} (`{active_company['symbol']}`)**. "
                    "Click **Run Analysis** at the bottom of the left sidebar to load full insights."
                )
            elif st.session_state.get("search_results"):
                st.info(
                    f"Found {len(st.session_state['search_results'])} live listings for **{ex_q}** in the sidebar. "
                    "Pick your preferred exchange listing under **Select matching company & exchange**, then click **Run Analysis**."
                )

        # Clickable Example Searches (live Yahoo Finance lookup, zero hardcoded stock metrics)
        st.markdown("#### Quick Search Examples")
        st.caption("Click any company below to search live Yahoo Finance listings in the sidebar:")
        examples = ["Apple", "Tata Steel", "Reliance", "TCS", "Infosys", "Microsoft"]
        ex_cols = st.columns(len(examples))
        for col, ex_name in zip(ex_cols, examples):
            with col:
                st.button(
                    f"🔍 {ex_name}",
                    key=f"ex_chip_{ex_name}",
                    width="stretch",
                    on_click=_trigger_example_search,
                    args=(ex_name,),
                )

        # 6 Interactive Feature Cards (3x2 grid)
        st.markdown("#### Explore Research Sections")
        cards = [
            ("🏢", "Company Overview", "Plain-English business profile, size, sector, positives, and key risks.", "🏢 Company Overview", "Open Overview"),
            ("📈", "Market & Stock Analysis", "Live price, 1D–10Y interactive charts, trading volume, risk, and technical indicators.", "📈 Market & Stock Analysis", "Preview Section"),
            ("💼", "Financial Health", "Revenue growth, net profit, margins, assets, and total debt in plain English.", "💼 Financial Health", "Preview Section"),
            ("📰", "News & Verification", "Recent news sentiment checked against official filings and independent publishers.", "📰 News & Verification", "Preview Section"),
            ("⚖️", "Compare Companies", "Place any two companies side by side directly without running single analysis first.", "⚖️ Compare Companies", "Compare Now"),
            ("🧪", "Backtesting", "See how a simple SMA 20/50 crossover rule behaved on past prices.", "🧪 Backtesting", "Preview Section"),
        ]
        for row_start in (0, 3):
            row_cols = st.columns(3)
            for col, (icon, title, desc, target_sec, btn_txt) in zip(row_cols, cards[row_start : row_start + 3]):
                with col:
                    render_feature_card(icon, title, desc, SECTION_ACCENTS[title])
                    st.button(
                        btn_txt,
                        key=f"welcome_card_{title}",
                        width="stretch",
                        on_click=_navigate_to_section,
                        args=(target_sec,),
                    )

        st.markdown("#### Getting Started")
        render_getting_started_guide()
        render_glossary_expander()
    else:
        sec_clean = active_section.split(" ", 1)[1]
        sec_icon = active_section.split(" ", 1)[0]
        render_section_header(sec_icon, sec_clean, SECTION_SUMMARIES[active_section], section_name=sec_clean)
        st.info(
            "No company analysis has been run yet. Search and pick a company in the left sidebar, "
            "then click **Run Analysis** to populate this section with live data."
        )
        st.button(
            "← Back to Welcome Dashboard",
            key="back_to_welcome_btn",
            on_click=_navigate_to_section,
            args=(SECTION_OPTIONS[0],),
        )
        render_glossary_expander()

else:
    current_symbol = active_company["symbol"] if active_company is not None else None
    inputs_changed = (
        current_symbol != stored["symbol"]
        or start_date != stored["start_date"]
        or end_date != stored["end_date"]
    )

    latest_px, prev_px, header_chg_pct, header_px_text, date_window_label = _extract_header_snapshot(stored)
    ov_delta = None
    if header_chg_pct is not None:
        arrow = "▲" if header_chg_pct > 0 else ("▼" if header_chg_pct < 0 else "■")
        ov_delta = f"{arrow} {header_chg_pct:+.2f}%"

    if inputs_changed:
        render_app_header(
            company_name=stored["company_name"],
            symbol=stored["symbol"],
            exchange=stored["exchange"],
            sector=stored["overview"].get("sector") or "Data unavailable",
            industry=stored["overview"].get("industry") or "Data unavailable",
            price_text=header_px_text,
            change_pct=header_chg_pct,
            market_state_label=format_market_state(stored["overview"].get("market_state")),
            fetched_at=stored["overview"].get("retrieved_at") or "Unknown",
            date_window_label=date_window_label,
        )
        if current_symbol is None:
            st.warning(
                f"Previous analysis shown above is paused because a new search is in progress. "
                f"Last analyzed: **{stored['company_name']} (`{stored['symbol']}`)**. "
                "Select a listing in the sidebar and click **Run Analysis**."
            )
        else:
            st.warning(
                f"Sidebar inputs changed to **{active_company['name']} (`{current_symbol}`)** "
                f"for `{start_date}` to `{end_date}`, whereas cached results belong to "
                f"**{stored['company_name']} (`{stored['symbol']}`)**. Click **Run Analysis** to update."
            )
    else:
        readiness = stored["readiness"]
        full_readiness = stored["full_readiness"]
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

        currency = stored["currency"]
        fin_currency = stored.get("fin_currency") or currency
        overview = stored["overview"]
        full_df = stored["full_df"]
        working_df = stored["working_df"]

        # Compact Top Company Header + Refresh Data Button (Displayed once, never repeated per section)
        hdr_col, btn_col = st.columns([5.6, 1.2])
        with hdr_col:
            render_app_header(
                company_name=stored["company_name"],
                symbol=stored["symbol"],
                exchange=stored["exchange"],
                sector=overview.get("sector") or "Data unavailable",
                industry=overview.get("industry") or "Data unavailable",
                price_text=header_px_text,
                change_pct=header_chg_pct,
                market_state_label=format_market_state(overview.get("market_state")),
                fetched_at=overview.get("retrieved_at") or "Unknown",
                date_window_label=date_window_label,
            )
        with btn_col:
            if st.button(
                "🔄 Refresh Data",
                width="stretch",
                help="Clear cached provider responses and fetch latest market, financial, and news data.",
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
                    active_company, start_date, end_date, initial_capital
                )
                if refreshed is not None:
                    st.session_state["analysis_data"] = refreshed
                st.rerun()

        if not currency:
            st.caption("Trading currency unavailable from provider for this listing.")

        # ==========================================
        # SECTION 1: COMPANY OVERVIEW & OVERALL SUMMARY
        # ==========================================
        if active_section == "🏢 Company Overview":
            render_section_header(
                "🏢",
                "Company Overview",
                "Plain-English business background, market size, and overall observations synthesized from live data.",
                section_name="Company Overview",
            )

            # Organized 3x2 Information Cards
            o1, o2, o3 = st.columns(3)
            o1.metric(
                "Market Capitalization",
                format_large_number(overview.get("market_cap"), currency),
                help="Total market value of all outstanding shares (Share Price × Total Shares).",
            )
            o2.metric("Latest Stock Price", _format_money(latest_px, currency), delta=ov_delta)
            o3.metric("Country", overview.get("country") or "Data unavailable")

            d1, d2, d3 = st.columns(3)
            d1.metric("Industry", overview.get("industry") or "Data unavailable")
            emp = overview.get("employees")
            d2.metric("Employees", f"{emp:,}" if emp is not None else "Data unavailable")
            site = overview.get("website")
            with d3:
                with st.container(border=True):
                    st.caption("Company Website")
                    if site:
                        st.markdown(f"**[{site}]({site})**")
                    else:
                        st.markdown("**Data unavailable**")

            st.markdown("#### What Does This Company Do?")
            biz_summary = overview.get("business_summary")
            if biz_summary:
                if len(biz_summary) > 380:
                    preview = biz_summary[:380].rsplit(" ", 1)[0] + "..."
                    st.write(preview)
                    with st.expander("Read full business description"):
                        st.write(biz_summary)
                else:
                    st.write(biz_summary)
            else:
                st.info("Detailed business description is unavailable from Yahoo Finance for this listing.")

            with st.expander("Beginner Guide: Key Company Terms Explained"):
                st.markdown(
                    "- **Market Capitalization:** The total value of all the company's shares in the stock market.\n"
                    "- **Sector & Industry:** The broad economic category (e.g., Technology) and specific business area.\n"
                    "- **Trading Currency:** The currency used on the selected exchange (`INR` in India, `USD` in the US, `JPY` in Japan)."
                )

            st.divider()
            st.subheader("Overall Company Summary")
            st.caption(
                "Automatically synthesized from actual price, indicator, financial, risk, and news results. "
                "Informational only — not a buy, sell, or hold recommendation."
            )
            overall = stored["overall_summary"]
            with st.container(border=True):
                for point in overall["summary_points"]:
                    st.markdown(f"- {point}")

            s_col1, s_col2 = st.columns(2)
            with s_col1:
                st.markdown("##### Positive Observations")
                if overall["positives"]:
                    for pos in overall["positives"]:
                        st.markdown(f'<div class="sa-obs-item sa-obs-pos">▲ {pos}</div>', unsafe_allow_html=True)
                else:
                    st.info("No standout positive highlights identified from available data.")
            with s_col2:
                st.markdown("##### Potential Concerns & Risks")
                if overall["concerns"]:
                    for con in overall["concerns"]:
                        st.markdown(f'<div class="sa-obs-item sa-obs-warn">▼ {con}</div>', unsafe_allow_html=True)
                else:
                    st.info("No major concerns highlighted from available metrics.")

            if overall["missing_info"]:
                with st.expander("Unavailable or Incomplete Data Notes"):
                    for miss in overall["missing_info"]:
                        st.markdown(f"- {miss}")

            render_callout(
                "What does this overview tell me?",
                "Look here first to understand what the business does, how large it is in the stock market, "
                "and how recent returns, profit trends, and news tone fit together before diving into deeper sections.",
                accent_color=SECTION_ACCENTS["Company Overview"],
            )
            render_glossary_expander()

        # ==========================================
        # SECTION 2: MARKET AND STOCK ANALYSIS
        # ==========================================
        elif active_section == "📈 Market & Stock Analysis":
            render_section_header(
                "📈",
                "Market & Stock Analysis",
                "Live stock price, multi-year growth charts, trading activity, historical volatility, and technical indicators.",
                section_name="Market & Stock Analysis",
            )

            # A. Latest Available Market Information
            mkt_state = format_market_state(overview.get("market_state"))
            state_variant = "positive" if "Open" in mkt_state else "neutral"
            st.markdown(
                badge_html(mkt_state, state_variant)
                + f' <span style="font-size:0.83rem; opacity:0.8;">Quote time: <code>{overview.get("quote_timestamp") or "Unavailable"}</code> • Prices from Yahoo Finance may be delayed.</span>',
                unsafe_allow_html=True,
            )

            delta_str = None
            if latest_px is not None and prev_px and prev_px > 0:
                chg = latest_px - prev_px
                chg_pct = (chg / prev_px) * 100.0
                arrow = "▲" if chg > 0 else ("▼" if chg < 0 else "■")
                delta_str = f"{arrow} {chg:+,.2f} ({chg_pct:+.2f}%)"

            q1, q2, q3, q4 = st.columns(4)
            q1.metric("Latest Stock Price", _format_money(latest_px, currency), delta=delta_str)
            q2.metric("Previous Close", _format_money(prev_px, currency))
            q3.metric("Session Open", _format_money(overview.get("open_price"), currency))
            vol_val = overview.get("volume")
            q4.metric("Trading Volume", f"{vol_val:,}" if vol_val is not None else "Data unavailable")

            q5, q6, q7, q8 = st.columns(4)
            q5.metric("Day High", _format_money(overview.get("day_high"), currency))
            q6.metric("Day Low", _format_money(overview.get("day_low"), currency))
            q7.metric("52-Week High", _format_money(overview.get("fifty_two_week_high"), currency))
            q8.metric("52-Week Low", _format_money(overview.get("fifty_two_week_low"), currency))

            st.divider()

            # C. Interactive Historical Charts & Time Period Controls
            st.markdown("#### Interactive Price & Indicator Chart")
            c_left, c_right = st.columns([3.2, 1.8])
            with c_left:
                chart_period = _pill_selector(
                    "Time Period",
                    options=["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y", "MAX"],
                    default="1Y",
                    key="analysis_chart_period",
                )
            with c_right:
                chart_type = _pill_selector(
                    "Chart Style",
                    options=["Line Chart", "Candlestick Chart"],
                    default="Line Chart",
                    key="analysis_chart_style",
                )

            opt_c1, opt_c2 = st.columns([1.2, 2.8])
            with opt_c1:
                show_volume = st.toggle("Show Trading Volume", value=True, key="analysis_show_volume")
            with opt_c2:
                use_custom_range = False
                with st.expander("Custom Date Range (Optional)", expanded=False):
                    st.caption(f"Uses sidebar dates: `{start_date}` to `{end_date}`.")
                    use_custom_range = st.checkbox("Apply custom sidebar date range to chart", value=False, key="use_custom_chart_dates")

            is_intraday_1d = (not use_custom_range) and (chart_period == "1D")
            if use_custom_range:
                mask = (working_df.index >= pd.Timestamp(start_date)) & (working_df.index <= pd.Timestamp(end_date))
                plot_df = working_df.loc[mask].copy()
                if plot_df.empty:
                    plot_df = stored["raw_df"].copy()
            elif is_intraday_1d:
                with st.spinner(f"Loading 1D intraday prices for {stored['symbol']}..."):
                    try:
                        plot_df = cached_fetch_intraday(stored["symbol"])
                    except Exception:
                        plot_df = pd.DataFrame()
                if plot_df.empty:
                    st.warning(
                        f"Intraday 1D data is unavailable for '{stored['symbol']}' on Yahoo Finance. "
                        "Select 1W or another period to view daily history."
                    )
            else:
                plot_df = filter_history_by_period(working_df, chart_period)

            if not plot_df.empty:
                p_last = float(plot_df["Close"].iloc[-1])
                p_first = float(plot_df["Close"].iloc[0])
                p_pct = ((p_last - p_first) / p_first) * 100.0 if p_first != 0 else 0.0
                pm1, pm2, pm3, pm4 = st.columns(4)
                pm1.metric("Window End Close", _format_money(p_last, currency), delta=f"{p_pct:+.2f}%")
                pm2.metric("Window High", _format_money(float(plot_df["High"].max()), currency))
                pm3.metric("Window Low", _format_money(float(plot_df["Low"].min()), currency))
                avg_vol = plot_df["Volume"].dropna().mean()
                pm4.metric("Avg Volume (Window)", f"{int(avg_vol):,}" if pd.notna(avg_vol) else "N/A")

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
                            line=dict(color=COLOR_PRIMARY, width=2),
                        ),
                        row=1,
                        col=1,
                    )

                if not is_intraday_1d and show_sma:
                    if "SMA_20" in plot_df.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=plot_df.index,
                                y=plot_df["SMA_20"],
                                name="SMA 20",
                                line=dict(color="#EA580C", width=1.4),
                            ),
                            row=1,
                            col=1,
                        )
                    if "SMA_50" in plot_df.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=plot_df.index,
                                y=plot_df["SMA_50"],
                                name="SMA 50",
                                line=dict(color="#7C3AED", width=1.4),
                            ),
                            row=1,
                            col=1,
                        )

                current_row = 2
                if show_volume:
                    fig.add_bar(
                        x=plot_df.index,
                        y=plot_df["Volume"],
                        name="Volume",
                        marker_color="rgba(100, 116, 139, 0.45)",
                        row=current_row,
                        col=1,
                    )
                    current_row += 1

                if can_plot_rsi:
                    fig.add_trace(
                        go.Scatter(
                            x=plot_df.index,
                            y=plot_df["RSI"],
                            name="RSI (14)",
                            line=dict(color="#7C3AED", width=1.5),
                        ),
                        row=current_row,
                        col=1,
                    )
                    fig.add_hline(y=70, line_dash="dash", line_color=COLOR_NEGATIVE, row=current_row, col=1)
                    fig.add_hline(y=30, line_dash="dash", line_color=COLOR_POSITIVE, row=current_row, col=1)
                    current_row += 1

                if can_plot_macd:
                    fig.add_trace(
                        go.Scatter(
                            x=plot_df.index,
                            y=plot_df["MACD"],
                            name="MACD",
                            line=dict(color=COLOR_PRIMARY, width=1.5),
                        ),
                        row=current_row,
                        col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=plot_df.index,
                            y=plot_df["MACD_Signal"],
                            name="Signal",
                            line=dict(color="#EA580C", width=1.5),
                        ),
                        row=current_row,
                        col=1,
                    )
                    fig.add_bar(
                        x=plot_df.index,
                        y=plot_df["MACD_Hist"],
                        name="MACD Hist",
                        marker_color="rgba(148, 163, 184, 0.65)",
                        row=current_row,
                        col=1,
                    )

                style_plotly_figure(fig, height=640 if rows_needed >= 3 else 500)
                st.plotly_chart(fig, width="stretch", config={"displaylogo": False})

            st.divider()

            # E. Technical Indicator Cards (SMA, RSI, MACD)
            st.markdown("#### Technical Indicators Explained")
            ind_exp = stored["indicator_explanations"]
            st.caption(
                f"Calculated on full available daily history as of `{ind_exp.get('as_of_date', 'N/A')}`. "
                "Indicators describe historical price action and are NOT guaranteed buy/sell signals."
            )

            ic1, ic2, ic3 = st.columns(3)
            with ic1:
                sma_blk = ind_exp.get("sma", {})
                with st.container(border=True):
                    st.markdown("##### Moving Averages (SMA 20 & 50)")
                    if sma_blk.get("available") and sma_blk.get("sma50") is not None:
                        v20, v50 = sma_blk["sma20"], sma_blk["sma50"]
                        obs_badge = (
                            badge_html("▲ Uptrend (20 > 50)", "positive")
                            if v20 > v50
                            else badge_html("▼ Soft Trend (20 < 50)", "negative")
                        )
                        st.markdown(obs_badge, unsafe_allow_html=True)
                        st.metric("SMA 20 vs SMA 50", f"{v20:,.2f}", delta=f"{((v20 - v50) / v50) * 100:+.2f}% vs SMA 50")
                    elif sma_blk.get("available"):
                        st.markdown(badge_html("SMA 20 Only", "neutral"), unsafe_allow_html=True)
                        st.metric("SMA 20", f"{sma_blk['sma20']:,.2f}")
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(sma_blk.get("plain_english", "N/A"))
                    with st.expander("What does this mean?"):
                        st.write(sma_blk.get("what_it_means", ""))
                        st.caption(sma_blk.get("result", ""))

            with ic2:
                rsi_blk = ind_exp.get("rsi", {})
                with st.container(border=True):
                    st.markdown("##### Relative Strength Index (RSI 14)")
                    if rsi_blk.get("available"):
                        render_rsi_scale_bar(rsi_blk["value"])
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(rsi_blk.get("plain_english", "N/A"))
                    with st.expander("What does this mean?"):
                        st.write(rsi_blk.get("what_it_means", ""))
                        st.caption(rsi_blk.get("result", ""))

            with ic3:
                macd_blk = ind_exp.get("macd", {})
                with st.container(border=True):
                    st.markdown("##### Momentum (MACD 12/26/9)")
                    if macd_blk.get("available"):
                        m_val, s_val = macd_blk["macd"], macd_blk["signal"]
                        m_badge = (
                            badge_html("▲ Above Signal", "positive")
                            if m_val > s_val
                            else badge_html("▼ Below Signal", "negative")
                        )
                        st.markdown(m_badge, unsafe_allow_html=True)
                        st.metric("MACD Line", f"{m_val:.3f}", delta=f"Signal {s_val:.3f}")
                    else:
                        st.markdown(badge_html("Insufficient Data", "warning"), unsafe_allow_html=True)
                    st.write(macd_blk.get("plain_english", "N/A"))
                    with st.expander("What does this mean?"):
                        st.write(macd_blk.get("what_it_means", ""))
                        st.caption(macd_blk.get("result", ""))

            st.divider()

            # B & D. Period Returns & Year-by-Year Performance
            st.markdown("#### Historical Performance & Calendar Year Returns")
            st.caption(f"Price basis: **{stored['price_adjustment']}**. Incomplete periods are marked accordingly.")

            perf_col1, perf_col2 = st.columns([1.05, 1.35])
            with perf_col1:
                st.markdown("##### Standard Return Periods")
                ret_df = stored["period_returns_df"]
                if ret_df is not None and not ret_df.empty:
                    disp_ret = ret_df.copy()
                    disp_ret["Performance"] = disp_ret.apply(
                        lambda r: (
                            f"▲ {r['Return (%)']:+.2f}%"
                            if pd.notna(r["Return (%)"]) and r["Return (%)"] > 0
                            else (
                                f"▼ {r['Return (%)']:+.2f}%"
                                if pd.notna(r["Return (%)"]) and r["Return (%)"] < 0
                                else ("0.00%" if pd.notna(r["Return (%)"]) else r["Status"])
                            )
                        ),
                        axis=1,
                    )
                    st.dataframe(disp_ret[["Period", "Reference Date", "Performance"]], width="stretch", hide_index=True)
                else:
                    st.info("Historical return periods are unavailable.")

            with perf_col2:
                st.markdown("##### Calendar Year-by-Year Returns")
                yr_df = stored["yearly_perf_df"]
                if yr_df is not None and not yr_df.empty:
                    yr_chart_colors = [COLOR_POSITIVE if v >= 0 else COLOR_NEGATIVE for v in yr_df["Return (%)"]]
                    fig_yr = go.Figure(
                        go.Bar(
                            x=yr_df["Year"],
                            y=yr_df["Return (%)"],
                            marker_color=yr_chart_colors,
                            text=[f"{v:+.1f}%" for v in yr_df["Return (%)"]],
                            textposition="outside",
                            name="Annual Return (%)",
                        )
                    )
                    style_plotly_figure(fig_yr, height=340)
                    fig_yr.update_yaxes(title_text="Return (%)")
                    fig_yr.update_xaxes(title_text="Calendar Year")
                    st.plotly_chart(fig_yr, width="stretch", config={"displaylogo": False})

                    with st.expander("View Year-by-Year Return Table"):
                        disp_yr = yr_df.drop(columns=["SortYear"]).copy()
                        disp_yr["Direction"] = disp_yr.apply(
                            lambda r: f"▲ {r['Direction']}" if r["Return (%)"] > 0 else (f"▼ {r['Direction']}" if r["Return (%)"] < 0 else r["Direction"]),
                            axis=1,
                        )
                        st.dataframe(disp_yr, width="stretch", hide_index=True)
                else:
                    st.info("At least two calendar years of history are needed to compute annual returns.")

            st.divider()

            # F. Basic Risk Analysis
            st.markdown("#### Basic Risk Analysis")
            risk_window = calculate_basic_risk(plot_df) if not plot_df.empty and not is_intraday_1d else stored["risk_full"]
            if risk_window.get("available"):
                rc1, rc2, rc3, rc4 = st.columns(4)
                rc1.metric("Typical Daily Swing", f"±{risk_window['daily_volatility_pct']:.2f}%")
                rc2.metric("Max Decline (Drawdown)", f"{risk_window['max_drawdown_pct']:.2f}%")
                rc3.metric("Largest Daily Gain", f"▲ {risk_window['largest_gain_pct']:+.2f}%", delta=risk_window["largest_gain_date"])
                rc4.metric("Largest Daily Loss", f"▼ {risk_window['largest_loss_pct']:+.2f}%", delta=risk_window["largest_loss_date"])

                with st.container(border=True):
                    st.markdown(f"- {risk_window['volatility_explanation']}")
                    st.markdown(f"- {risk_window['drawdown_explanation']}")
                    st.markdown(f"- {risk_window['extremes_explanation']}")
                    st.caption("Historical risk measurements reflect past price swings and do not guarantee future risk levels.")
            else:
                st.info("Not enough daily observations in this window to measure price fluctuation and drawdown risk.")

            render_callout(
                "What do these charts and indicators tell me?",
                "Period returns show how much the stock rose or fell over fixed timelines, while volatility and drawdown show how bumpy the ride was. "
                "SMA tracks trend direction; RSI and MACD describe short-term momentum without predicting future prices.",
                accent_color=SECTION_ACCENTS["Market & Stock Analysis"],
            )
            render_glossary_expander()

        # ==========================================
        # SECTION 3: FINANCIAL HEALTH
        # ==========================================
        elif active_section == "💼 Financial Health":
            render_section_header(
                "💼",
                "Financial Health",
                f"Periodic accounting statements (separate from share prices). Reporting currency: {fin_currency or 'Data unavailable'}.",
                section_name="Financial Health",
            )

            fin_view = _pill_selector(
                "Statement Frequency",
                options=["Annual", "Quarterly"],
                default="Annual",
                key="fin_freq_radio",
            )
            is_q = fin_view == "Quarterly"
            if is_q:
                st.info("Quarterly figures cover ~3-month periods and should not be compared directly to 12-month annual totals.")

            fin_data = stored["quarterly_fin"] if is_q else stored["annual_fin"]
            if not fin_data.get("available"):
                st.warning(
                    f"{fin_view} financial statements are unavailable from Yahoo Finance for '{stored['symbol']}'."
                )
            else:
                fin_tbl = fin_data["table"]
                latest_fin = fin_data["latest"]

                fc1, fc2, fc3 = st.columns(3)
                fc1.metric(
                    f"Revenue ({latest_fin['Period Ending']})",
                    format_large_number(latest_fin.get("Revenue"), fin_currency),
                    delta=f"{latest_fin['Revenue Growth (%)']:+.2f}%"
                    if pd.notna(latest_fin.get("Revenue Growth (%)"))
                    else None,
                )
                fc2.metric(
                    "Net Profit / Loss",
                    format_large_number(latest_fin.get("Net Profit / Loss"), fin_currency),
                    delta=f"{latest_fin['Profit Growth (%)']:+.2f}%"
                    if pd.notna(latest_fin.get("Profit Growth (%)"))
                    else None,
                )
                fc3.metric(
                    "Profit Margin",
                    f"{latest_fin['Profit Margin (%)']:.2f}%" if pd.notna(latest_fin.get("Profit Margin (%)")) else "Data unavailable",
                )

                fc4, fc5, fc6 = st.columns(3)
                fc4.metric("Total Debt", format_large_number(latest_fin.get("Total Debt"), fin_currency))
                fc5.metric("Total Assets", format_large_number(latest_fin.get("Total Assets"), fin_currency))
                fc6.metric("Latest Reporting Date", latest_fin["Period Ending"])

                # Interactive Revenue, Net Profit, and Total Debt bar chart
                fig_fin = go.Figure()
                if fin_tbl["Revenue"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Revenue"], name="Revenue", marker_color=COLOR_PRIMARY)
                if fin_tbl["Net Profit / Loss"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Net Profit / Loss"], name="Net Profit / Loss", marker_color=COLOR_POSITIVE)
                if fin_tbl["Total Debt"].notna().any():
                    fig_fin.add_bar(x=fin_tbl["Period Ending"], y=fin_tbl["Total Debt"], name="Total Debt", marker_color=COLOR_WARNING)
                style_plotly_figure(
                    fig_fin,
                    title=f"{fin_view} Revenue, Profit & Debt ({fin_currency or 'Local Currency'})",
                    height=380,
                )
                fig_fin.update_layout(barmode="group")
                fig_fin.update_xaxes(title_text="Fiscal Period Ending")
                fig_fin.update_yaxes(title_text=f"Amount ({fin_currency or 'Currency'})")
                st.plotly_chart(fig_fin, width="stretch", config={"displaylogo": False})

                st.markdown("#### What These Financial Results Mean")
                with st.container(border=True):
                    for obs in fin_data["observations"]:
                        st.markdown(f"- {obs}")

                with st.expander("View Formatted Financial Statement Table", expanded=True):
                    display_fin = pd.DataFrame({"Period Ending": fin_tbl["Period Ending"]})
                    display_fin["Revenue"] = fin_tbl["Revenue"].apply(lambda v: format_large_number(v, fin_currency))
                    display_fin["Net Profit / Loss"] = fin_tbl["Net Profit / Loss"].apply(lambda v: format_large_number(v, fin_currency))
                    display_fin["Total Debt"] = fin_tbl["Total Debt"].apply(lambda v: format_large_number(v, fin_currency))
                    display_fin["Total Assets"] = fin_tbl["Total Assets"].apply(lambda v: format_large_number(v, fin_currency))
                    display_fin["Profit Margin (%)"] = fin_tbl["Profit Margin (%)"].apply(
                        lambda v: f"{v:.2f}%" if pd.notna(v) else "Data unavailable"
                    )
                    display_fin["Revenue Growth (%)"] = fin_tbl["Revenue Growth (%)"].apply(
                        lambda v: f"{v:+.2f}%" if pd.notna(v) else "Data unavailable"
                    )
                    display_fin["Profit Growth (%)"] = fin_tbl["Profit Growth (%)"].apply(
                        lambda v: f"{v:+.2f}%" if pd.notna(v) else "Data unavailable"
                    )
                    st.dataframe(display_fin, width="stretch", hide_index=True)

                with st.expander("Beginner Guide: Financial Terms Explained"):
                    st.markdown(
                        "- **Revenue:** Total money earned from business sales before expenses.\n"
                        "- **Net Profit / Loss:** Earnings remaining after all costs, interest, and taxes.\n"
                        "- **Total Debt:** Borrowed funds. Debt is common in business and does not automatically indicate poor health.\n"
                        "- **Total Assets:** Everything of value owned or controlled by the company.\n"
                        "- **Profit Margin:** Profit kept from every 100 units of revenue."
                    )

            render_callout(
                "What do these financial statements tell me?",
                "Consistent revenue growth shows customer demand, rising net profit shows efficient operations, "
                "and manageable debt compared to assets suggests financial resilience during slower economic periods.",
                accent_color=SECTION_ACCENTS["Financial Health"],
            )
            render_glossary_expander()

        # ==========================================
        # SECTION 4: NEWS ANALYSIS & EVIDENCE VERIFICATION
        # ==========================================
        elif active_section == "📰 News & Verification":
            render_section_header(
                "📰",
                "News & Verification",
                "Headline sentiment tone scored via TextBlob alongside separate corroboration checks against official filings and independent sources.",
                section_name="News & Verification",
            )

            sentiment_error = stored.get("sentiment_error")
            news_df = stored.get("verified_news_df", pd.DataFrame())

            if sentiment_error:
                st.warning(f"News sentiment unavailable: {sentiment_error}")
            elif news_df is None or news_df.empty:
                st.info(f"No recent news headlines available from Yahoo Finance for '{stored['symbol']}'.")
            else:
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
                n2.metric("Positive Tone", f"{pos_pct:.0f}%")
                n3.metric("Negative Tone", f"{neg_pct:.0f}%")
                n4.metric("Neutral Tone", f"{neu_pct:.0f}%")
                n5.metric("With Supporting Evidence", f"{verified_count} / {total_n}")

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
                colour_map = {"Positive": COLOR_POSITIVE, "Negative": COLOR_NEGATIVE, "Neutral": "#64748B"}
                fig_bar = px.bar(
                    counts,
                    x="Sentiment",
                    y="Count",
                    color="Sentiment",
                    color_discrete_map=colour_map,
                )
                style_plotly_figure(fig_bar, title="Headline Tone Distribution", height=300)
                st.plotly_chart(fig_bar, width="stretch", config={"displaylogo": False})

                # Interactive News Filters & Date Sort
                f1, f2, f3 = st.columns([1.2, 1.6, 1.0])
                with f1:
                    tone_filter = st.selectbox(
                        "Filter by Tone",
                        options=["All news", "Positive", "Negative", "Neutral"],
                        key="news_tone_filter",
                    )
                with f2:
                    ev_filter = st.selectbox(
                        "Filter by Evidence Status",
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
                    sort_order = st.selectbox(
                        "Sort by Date",
                        options=["Newest First", "Oldest First"],
                        key="news_sort_order",
                    )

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

                st.markdown(f"#### Financial News Feed ({len(filtered_news)} showing)")
                if filtered_news.empty:
                    st.info("No articles match the selected filters.")
                else:
                    for _, row in filtered_news.iterrows():
                        s_tag = row["Sentiment"]
                        s_variant = "positive" if s_tag == "Positive" else ("negative" if s_tag == "Negative" else "neutral")
                        s_text = "▲ Positive" if s_tag == "Positive" else ("▼ Negative" if s_tag == "Negative" else "■ Neutral")

                        ev_status = row.get("EvidenceStatus", "Unable to verify")
                        if ev_status == "Official confirmation found":
                            ev_variant = "positive"
                        elif ev_status == "Supported by multiple independent sources":
                            ev_variant = "primary"
                        elif ev_status == "Conflicting information found":
                            ev_variant = "warning"
                        elif ev_status == "Reported but not officially confirmed":
                            ev_variant = "neutral"
                        else:
                            ev_variant = "warning"

                        with st.container(border=True):
                            if row.get("Link"):
                                st.markdown(f"**[{row['Headline']}]({row['Link']})**")
                            else:
                                st.markdown(f"**{row['Headline']}**")
                            st.markdown(
                                badge_html(f"{s_text} ({row['polarity']:+.2f})", s_variant)
                                + " "
                                + badge_html(ev_status, ev_variant)
                                + f' <span style="font-size:0.8rem; opacity:0.78;">• {row.get("Publisher", "Unknown")} • {row.get("Published", "Date unavailable")}</span>',
                                unsafe_allow_html=True,
                            )
                            st.caption(
                                f"Tone: {row.get('SentimentExplanation', '')} | "
                                f"Verification: {row.get('EvidenceExplanation', '')}"
                            )
                            links = row.get("SupportingLinks") or []
                            if links:
                                link_md = " | ".join(f"[{lbl}]({url})" for lbl, url in links)
                                st.markdown(f"**Supporting sources:** {link_md}")

            render_callout(
                "How should I read News Sentiment and Evidence Status?",
                "Sentiment measures only whether headline wording leans positive, neutral, or negative. "
                "Evidence Status separately tells you whether a claim is backed by official filings, multiple independent outlets, or remains unverified.",
                accent_color=SECTION_ACCENTS["News & Verification"],
            )
            render_glossary_expander()

        # ==========================================
        # SECTION 6: BACKTESTING (PRESERVED LOGIC, POLISHED UI)
        # ==========================================
        elif active_section == "🧪 Backtesting":
            render_section_header(
                "🧪",
                "SMA 20/50 Crossover Backtest",
                "Educational simulation: 100% invested when SMA 20 crosses above SMA 50, and 100% cash otherwise (assumes zero fees, zero slippage, daily close execution).",
                section_name="Backtesting",
            )

            if not show_sma:
                st.info(
                    "The crossover backtest strategy uses SMA (20/50). "
                    "Enable 'Show SMA (20/50)' in the sidebar's Indicator Display Options to activate the backtest."
                )
            elif stored["bt_error"]:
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
                style_plotly_figure(bt_fig, title="Backtest: Portfolio Value vs. Stock Price & Signals", height=440)
                st.plotly_chart(bt_fig, width="stretch", config={"displaylogo": False})

                st.subheader("Simulated Trade Log")
                if trade_df is not None and not trade_df.empty:
                    disp_trades = trade_df.copy()
                    disp_trades["Action"] = disp_trades["Action"].apply(
                        lambda a: "▲ BUY" if a == "BUY" else ("▼ SELL" if a == "SELL" else a)
                    )
                    st.dataframe(disp_trades, width="stretch", hide_index=True)
                else:
                    st.info("No buy/sell crossover signals occurred during the selected time period.")

            render_callout(
                "What does this backtest tell me?",
                "Compare Strategy Return against Buy-and-Hold Return to see whether moving-average timing helped or hurt over your chosen historical dates. "
                "Real trading also has brokerage fees and taxes, and past crossover signals do not guarantee future profits.",
                accent_color=SECTION_ACCENTS["Backtesting"],
            )
            render_glossary_expander()
