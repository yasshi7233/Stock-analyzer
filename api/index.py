"""FastAPI backend for Stock Analyzer on Vercel.

Reuses all existing pure-Python analytical, data, indicator, backtest,
sentiment, and validation modules verbatim without altering their logic.
"""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import math
from pathlib import Path
import sys
import threading
import time
from typing import Any

from fastapi import FastAPI, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
import pandas as pd

# Ensure project root is importable when running via Vercel or uvicorn
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from analytics import (
    BENCHMARK_CATALOG,
    BENCHMARK_METADATA,
    analyze_financial_statements,
    analyze_stock_vs_benchmark,
    build_overall_summary,
    build_peer_benchmark,
    calculate_basic_risk,
    calculate_period_returns,
    calculate_yearly_performance,
    compute_multi_normalized_comparison,
    explain_indicators,
    format_large_number,
    format_market_state,
    suggest_default_benchmark,
)
from backtest import DEFAULT_INITIAL_CAPITAL, run_backtest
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
from validation import (
    check_analysis_readiness,
    clean_search_query,
    clean_ticker_input,
    validate_date_range,
    validate_ohlcv_dataframe,
    validate_peer_symbols,
    validate_ticker_format,
)

# --- Thread-safe bounded in-process TTL cache (never caches exceptions) ---


class _TTLCache:
    def __init__(self, max_items: int = 128):
        self._max_items = max_items
        self._lock = threading.Lock()
        self._store: OrderedDict[Any, tuple[float, Any]] = OrderedDict()

    def get(self, key: Any, ttl: float, loader, bypass: bool = False):
        now = time.monotonic()
        if not bypass:
            with self._lock:
                entry = self._store.get(key)
                if entry is not None:
                    expires_at, value = entry
                    if expires_at > now:
                        self._store.move_to_end(key)
                        return value
                    del self._store[key]

        value = loader()

        with self._lock:
            self._store[key] = (now + ttl, value)
            self._store.move_to_end(key)
            while len(self._store) > self._max_items:
                self._store.popitem(last=False)

        return value


_cache = _TTLCache(max_items=192)

_US_EXCHANGES = ("NMS", "NYQ", "NGM", "NCM", "ASE", "NasdaqGS", "NYSE")

# --- Serialization helpers ---


def _clean_value(val: Any) -> Any:
    """Converts pandas/numpy/date values into strict JSON-safe primitives."""
    if val is None:
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    if isinstance(val, pd.Timestamp):
        if pd.isna(val):
            return None
        if val.hour == 0 and val.minute == 0 and val.second == 0:
            return val.strftime("%Y-%m-%d")
        return val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, date):
        return val.isoformat()
    if isinstance(val, str):
        return val
    if isinstance(val, (list, tuple)):
        return [_clean_value(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _clean_value(v) for k, v in val.items()}
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return str(val)


def _format_index_dates(index: pd.Index, include_time: bool = False) -> list[str]:
    dates: list[str] = []
    for ts in index:
        try:
            t = pd.Timestamp(ts)
            if include_time or t.hour != 0 or t.minute != 0:
                dates.append(t.strftime("%Y-%m-%d %H:%M"))
            else:
                dates.append(t.strftime("%Y-%m-%d"))
        except Exception:
            dates.append(str(ts))
    return dates


def _df_to_records(df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return []
    records = []
    for _, row in df.iterrows():
        records.append({str(k): _clean_value(v) for k, v in row.items()})
    return records


def _clean_float(val: Any, decimals: int = 4) -> float | None:
    """Converts a numeric value to a rounded JSON-safe float (or None for NaN/Inf)."""
    cleaned = _clean_value(val)
    if cleaned is None:
        return None
    if isinstance(cleaned, (int, float)):
        return round(float(cleaned), decimals)
    return None


def _serialize_ohlcv_series(
    df: pd.DataFrame | None, include_time: bool = False
) -> dict[str, list[Any]]:
    if df is None or df.empty:
        return {"dates": [], "open": [], "high": [], "low": [], "close": [], "volume": []}
    out: dict[str, list[Any]] = {
        "dates": _format_index_dates(df.index, include_time=include_time),
        "open": [_clean_float(v, 4) for v in df["Open"]] if "Open" in df.columns else [],
        "high": [_clean_float(v, 4) for v in df["High"]] if "High" in df.columns else [],
        "low": [_clean_float(v, 4) for v in df["Low"]] if "Low" in df.columns else [],
        "close": [_clean_float(v, 4) for v in df["Close"]] if "Close" in df.columns else [],
        "volume": [_clean_value(v) for v in df["Volume"]] if "Volume" in df.columns else [],
    }
    for col, key, dec in [
        ("SMA_20", "sma_20", 4),
        ("SMA_50", "sma_50", 4),
        ("RSI", "rsi", 4),
        ("MACD", "macd", 6),
        ("MACD_Signal", "macd_signal", 6),
        ("MACD_Hist", "macd_hist", 6),
    ]:
        if col in df.columns:
            out[key] = [_clean_float(v, dec) for v in df[col]]
    return out


def _serialize_fin_result(fin_result: dict, currency: str | None) -> dict[str, Any]:
    if not fin_result.get("available"):
        return {"available": False, "table": [], "display_table": [], "latest": None, "observations": []}

    fin_tbl = fin_result["table"]
    display_rows = []
    for _, row in fin_tbl.iterrows():
        display_rows.append(
            {
                "Period Ending": _clean_value(row["Period Ending"]),
                "Revenue": format_large_number(row["Revenue"], currency),
                "Net Profit / Loss": format_large_number(row["Net Profit / Loss"], currency),
                "Total Debt": format_large_number(row["Total Debt"], currency),
                "Total Assets": format_large_number(row["Total Assets"], currency),
                "Profit Margin (%)": (
                    f"{row['Profit Margin (%)']:.2f}%" if pd.notna(row["Profit Margin (%)"]) else "Data unavailable"
                ),
                "Revenue Growth (%)": (
                    f"{row['Revenue Growth (%)']:+.2f}%" if pd.notna(row["Revenue Growth (%)"]) else "Data unavailable"
                ),
                "Profit Growth (%)": (
                    f"{row['Profit Growth (%)']:+.2f}%" if pd.notna(row["Profit Growth (%)"]) else "Data unavailable"
                ),
            }
        )

    return {
        "available": True,
        "table": _df_to_records(fin_tbl),
        "display_table": display_rows,
        "latest": _clean_value(fin_result.get("latest")),
        "observations": list(fin_result.get("observations") or []),
    }


def _serialize_backtest_payload(
    portfolio_df: pd.DataFrame | None,
    trade_df: pd.DataFrame | None,
    bt_processed_df: pd.DataFrame | None,
    metrics: dict | None,
    bt_error: str | None,
) -> dict[str, Any]:
    if bt_error:
        return {"error": bt_error, "metrics": None, "portfolio": None, "price": None, "trades": []}
    return {
        "error": None,
        "metrics": _clean_value(metrics),
        "portfolio": {
            "dates": _format_index_dates(portfolio_df.index),
            "values": [_clean_value(v) for v in portfolio_df["Value"]],
        }
        if portfolio_df is not None and not portfolio_df.empty
        else None,
        "price": {
            "dates": _format_index_dates(bt_processed_df.index),
            "close": [_clean_value(v) for v in bt_processed_df["Close"]],
        }
        if bt_processed_df is not None and not bt_processed_df.empty
        else None,
        "trades": _df_to_records(trade_df),
    }


def _format_money(value: float | None, currency: str | None) -> str:
    if value is None or pd.isna(value):
        return "Data unavailable"
    if currency:
        return f"{currency} {value:,.2f}"
    return f"{value:,.2f}"


def _set_cache_headers(response: Response, ttl: int, bypass: bool = False) -> None:
    if bypass:
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers["Cache-Control"] = f"public, s-maxage={ttl}, stale-while-revalidate={ttl}"


# --- Cached provider wrappers ---


def _c_search_stocks(query: str):
    return _cache.get(("search", query), 300, lambda: search_stocks(query))


def _c_market_indices(bypass: bool = False):
    return _cache.get(("market_indices",), 180, fetch_market_indices_snapshot, bypass=bypass)


def _c_index_history(symbol: str, period: str, bypass: bool = False):
    return _cache.get(
        ("index_history", symbol, period),
        180,
        lambda: fetch_index_history(symbol, period=period),
        bypass=bypass,
    )


def _c_market_news(bypass: bool = False):
    return _cache.get(("market_news",), 300, fetch_market_news, bypass=bypass)


def _c_fetch_data(symbol: str, start_d: date, end_d: date, bypass: bool = False):
    return _cache.get(
        ("stock_data", symbol, start_d.isoformat(), end_d.isoformat()),
        300,
        lambda: fetch_stock_data(symbol, start=start_d, end=end_d),
        bypass=bypass,
    )


def _c_full_history(symbol: str, bypass: bool = False, auto_adjust: bool = True):
    return _cache.get(
        ("full_history", symbol, bool(auto_adjust)),
        300,
        lambda: fetch_full_history(symbol, auto_adjust=auto_adjust),
        bypass=bypass,
    )


def _c_intraday(symbol: str, bypass: bool = False):
    return _cache.get(
        ("intraday", symbol), 120, lambda: fetch_intraday_session(symbol), bypass=bypass
    )


def _c_overview(symbol: str, bypass: bool = False):
    return _cache.get(
        ("overview", symbol), 180, lambda: fetch_company_overview(symbol), bypass=bypass
    )


def _c_financials(symbol: str, bypass: bool = False):
    return _cache.get(
        ("financials", symbol), 600, lambda: fetch_financial_statements(symbol), bypass=bypass
    )


def _c_sec_filings(symbol: str, bypass: bool = False):
    return _cache.get(
        ("sec_filings", symbol), 600, lambda: fetch_sec_filings(symbol), bypass=bypass
    )


def _c_sentiment(symbol: str, bypass: bool = False):
    return _cache.get(
        ("sentiment", symbol),
        300,
        lambda: get_sentiment(symbol, raise_errors=True),
        bypass=bypass,
    )


def _c_news_verification(
    symbol: str,
    company_name: str | None,
    website: str | None,
    sec_filings: list[dict],
    country: str | None,
    bypass: bool = False,
):
    sec_tuple = tuple(
        tuple(sorted((k, str(v)) for k, v in f.items() if k in ("date", "type", "title", "edgarUrl")))
        for f in (sec_filings or [])
    )
    key = ("news_ver", symbol, company_name or "", website or "", sec_tuple, country or "")
    return _cache.get(
        key,
        300,
        lambda: fetch_news_and_verification(
            ticker=symbol,
            company_name=company_name,
            website=website,
            sec_filings=sec_filings or [],
            country=country,
        ),
        bypass=bypass,
    )


# --- FastAPI app ---

app = FastAPI(title="Stock Analyzer API", docs_url=None, redoc_url=None)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/market/landing")
def market_landing(
    response: Response,
    refresh: bool = Query(default=False),
):
    default_index = MARKET_INDICES[0][1]
    default_period = "1M"

    with ThreadPoolExecutor(max_workers=3) as pool:
        fut_indices = pool.submit(_c_market_indices, refresh)
        fut_news = pool.submit(_c_market_news, refresh)
        fut_hist = pool.submit(_c_index_history, default_index, default_period, refresh)

        try:
            snapshots = fut_indices.result()
        except Exception:
            snapshots = []
        try:
            headlines = fut_news.result()
        except Exception:
            headlines = []
        try:
            hist_df = fut_hist.result()
        except Exception:
            hist_df = pd.DataFrame()

    _set_cache_headers(response, 180, bypass=refresh)
    return {
        "indices": _clean_value(snapshots),
        "headlines": [
            {
                "Headline": item.get("Headline", ""),
                "Publisher": item.get("Publisher") or "Market News",
                "Published": item.get("Published") or "Date unavailable",
                "Link": item.get("Link") or "",
            }
            for item in (headlines or [])[:6]
        ],
        "market_indices": [
            {"label": f"{name} ({sym})", "name": name, "symbol": sym}
            for name, sym in MARKET_INDICES
        ],
        "default_index": default_index,
        "default_period": default_period,
        "default_history": {
            "dates": _format_index_dates(hist_df.index, include_time=(default_period in ("1D", "1W")))
            if hist_df is not None and not hist_df.empty
            else [],
            "close": [_clean_value(v) for v in hist_df["Close"]]
            if hist_df is not None and not hist_df.empty
            else [],
        },
    }


@app.get("/api/market/index-history")
def market_index_history(
    response: Response,
    symbol: str = Query(..., min_length=1),
    period: str = Query(default="1M"),
    refresh: bool = Query(default=False),
):
    clean_sym = clean_ticker_input(symbol)
    p = (period or "1M").upper()
    if p not in ("1D", "1W", "1M", "1Y"):
        p = "1M"

    try:
        hist_df = _c_index_history(clean_sym, p, bypass=refresh)
    except Exception:
        hist_df = pd.DataFrame()

    _set_cache_headers(response, 180, bypass=refresh)
    include_time = p in ("1D", "1W")
    if hist_df is None or hist_df.empty:
        return {"symbol": clean_sym, "period": p, "dates": [], "close": []}
    return {
        "symbol": clean_sym,
        "period": p,
        "dates": _format_index_dates(hist_df.index, include_time=include_time),
        "close": [_clean_value(v) for v in hist_df["Close"]],
    }


@app.get("/api/search")
def search_equities(response: Response, q: str = Query(default="")):
    cleaned = clean_search_query(q)
    if len(cleaned) < 2:
        _set_cache_headers(response, 300)
        return {"query": cleaned, "results": []}

    try:
        results = _c_search_stocks(cleaned)
    except DataProviderError as exc:
        return JSONResponse(status_code=503, content={"error": str(exc), "query": cleaned, "results": []})
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "error": "Unable to search Yahoo Finance right now. Please try again.",
                "query": cleaned,
                "results": [],
            },
        )

    _set_cache_headers(response, 300)
    return {"query": cleaned, "results": results}


@app.get("/api/verify-ticker")
def verify_ticker(response: Response, symbol: str = Query(default="")):
    cleaned = clean_ticker_input(symbol)
    is_fmt_valid, fmt_err = validate_ticker_format(cleaned)
    if not is_fmt_valid:
        return JSONResponse(status_code=400, content={"valid": False, "error": fmt_err})

    try:
        probe_df, probe_meta = fetch_stock_data(cleaned, period="1mo")
        has_valid_ohlcv, ohlcv_err = validate_ohlcv_dataframe(probe_df)
    except DataProviderError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "valid": False,
                "error": f"Unable to verify '{cleaned}' with Yahoo Finance: {exc}",
            },
        )
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "valid": False,
                "error": f"Unable to verify '{cleaned}' right now. Please try again.",
            },
        )

    if not has_valid_ohlcv:
        return JSONResponse(
            status_code=404,
            content={
                "valid": False,
                "error": f"'{cleaned}' is not a recognized or active Yahoo Finance stock symbol ({ohlcv_err}).",
            },
        )

    _set_cache_headers(response, 180)
    return {
        "valid": True,
        "company": {
            "symbol": cleaned,
            "name": probe_meta.get("shortName") or cleaned,
            "exchange": probe_meta.get("exchange") or "Direct Ticker",
        },
    }


@app.get("/api/intraday")
def intraday_data(
    response: Response,
    symbol: str = Query(..., min_length=1),
    refresh: bool = Query(default=False),
):
    cleaned = clean_ticker_input(symbol)
    ok, err = validate_ticker_format(cleaned)
    if not ok:
        return JSONResponse(status_code=400, content={"error": err})

    try:
        df = _c_intraday(cleaned, bypass=refresh)
    except Exception:
        df = pd.DataFrame()

    _set_cache_headers(response, 120, bypass=refresh)
    return {
        "symbol": cleaned,
        "series": _serialize_ohlcv_series(df, include_time=True),
    }


@app.get("/api/analyze")
def analyze_company(
    response: Response,
    symbol: str = Query(..., min_length=1),
    name: str = Query(default=""),
    exchange: str = Query(default=""),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    initial_capital: float = Query(default=DEFAULT_INITIAL_CAPITAL),
    refresh: bool = Query(default=False),
):
    active_symbol = clean_ticker_input(symbol)
    is_valid, ticker_err = validate_ticker_format(active_symbol)
    if not is_valid:
        return JSONResponse(status_code=400, content={"error": ticker_err})

    default_end = date.today()
    default_start = default_end - timedelta(days=365)
    try:
        bt_start = date.fromisoformat(start_date) if start_date else default_start
        bt_end = date.fromisoformat(end_date) if end_date else default_end
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "Invalid date format. Expected YYYY-MM-DD."})

    ok_dates, dates_err = validate_date_range(bt_start, bt_end)
    if not ok_dates:
        return JSONResponse(status_code=400, content={"error": dates_err})

    cap_val = max(1000.0, min(10000000.0, float(initial_capital)))
    display_name = name.strip() or active_symbol
    display_exchange = exchange.strip() or "Direct Ticker"

    # Phase 1: Parallel independent data fetches
    with ThreadPoolExecutor(max_workers=5) as pool:
        fut_raw = pool.submit(_c_fetch_data, active_symbol, bt_start, bt_end, refresh)
        fut_ov = pool.submit(_c_overview, active_symbol, refresh)
        fut_full = pool.submit(_c_full_history, active_symbol, refresh)
        fut_fin = pool.submit(_c_financials, active_symbol, refresh)
        fut_sent = pool.submit(_c_sentiment, active_symbol, refresh)

        try:
            raw_df, metadata = fut_raw.result()
        except DataProviderError as exc:
            return JSONResponse(
                status_code=503,
                content={"error": f"Unable to retrieve market data for '{active_symbol}': {exc}"},
            )
        except Exception:
            return JSONResponse(
                status_code=503,
                content={
                    "error": (
                        f"Unable to connect to market data service for '{active_symbol}'. "
                        "Please check your network connection and try again."
                    )
                },
            )

        is_ohlcv_valid, ohlcv_err = validate_ohlcv_dataframe(raw_df)
        if not is_ohlcv_valid:
            return JSONResponse(
                status_code=404,
                content={
                    "error": (
                        f"No usable price data found for '{active_symbol}' ({ohlcv_err}). "
                        "The stock may be invalid, delisted, newly listed, or have no data in the selected date range."
                    )
                },
            )

        try:
            fetched_overview = fut_ov.result()
        except Exception:
            fetched_overview = None

        try:
            fetched_full, full_meta = fut_full.result()
        except Exception:
            fetched_full, full_meta = pd.DataFrame(), {}

        try:
            financials = fut_fin.result()
        except Exception:
            financials = {"currency": metadata.get("currency")}

        sentiment_error = None
        try:
            sentiment_df = fut_sent.result()
        except DataProviderError as exc:
            sentiment_df = pd.DataFrame()
            sentiment_error = str(exc)
        except Exception:
            sentiment_df = pd.DataFrame()
            sentiment_error = "Unable to retrieve news sentiment from Yahoo Finance right now."

    # Merge company profile metadata with quote data
    overview: dict[str, Any] = {
        "symbol": active_symbol,
        "name": display_name,
        "exchange": display_exchange,
        "currency": metadata.get("currency"),
        "financial_currency": metadata.get("currency"),
        "retrieved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if fetched_overview:
        for k, v in fetched_overview.items():
            if k == "currency":
                continue
            if v is not None:
                overview[k] = v

    if overview.get("name") == active_symbol and metadata.get("shortName"):
        overview["name"] = metadata["shortName"]
    if (not overview.get("exchange") or overview.get("exchange") == "Direct Ticker") and metadata.get("exchange"):
        overview["exchange"] = metadata["exchange"]

    currency = metadata.get("currency")
    overview["currency"] = currency

    full_df = pd.DataFrame()
    price_adjustment = "Unadjusted daily prices (auto_adjust=False)"
    if fetched_full is not None and not fetched_full.empty:
        full_df = fetched_full
        price_adjustment = full_meta.get(
            "price_adjustment", "Dividend and split adjusted (auto_adjust=True)"
        )

    analysis_base_df = full_df if not full_df.empty else raw_df

    # Phase 2: SEC filings (US/ADR) and multi-source news verification
    sec_filings: list[dict] = []
    if overview.get("country") == "United States" or overview.get("exchange") in _US_EXCHANGES:
        try:
            sec_filings = _c_sec_filings(active_symbol, bypass=refresh)
        except Exception:
            sec_filings = []

    verified_result: dict[str, Any] = {
        "articles_df": pd.DataFrame(),
        "error": None,
        "rss_available": False,
    }
    has_provider_profile = bool(
        overview.get("website")
        or overview.get("sector")
        or overview.get("market_cap") is not None
        or not full_df.empty
    )
    if sentiment_error is None:
        if has_provider_profile:
            try:
                verified_result = _c_news_verification(
                    active_symbol,
                    overview.get("name"),
                    overview.get("website"),
                    sec_filings,
                    overview.get("country"),
                    bypass=refresh,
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

    # Pure indicator calculations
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

    # Backtest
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
                raw_df, initial_cash=cap_val
            )
        except ValueError as ve:
            bt_error = str(ve)
        except Exception as e:
            bt_error = str(e)

    # Financials
    fin_currency = financials.get("currency") or overview.get("financial_currency") or currency
    annual_fin = analyze_financial_statements(
        financials.get("annual_income", pd.DataFrame()),
        financials.get("annual_balance", pd.DataFrame()),
        currency=fin_currency,
        is_quarterly=False,
        cashflow_df=financials.get("annual_cashflow", pd.DataFrame()),
    )
    quarterly_fin = analyze_financial_statements(
        financials.get("quarterly_income", pd.DataFrame()),
        financials.get("quarterly_balance", pd.DataFrame()),
        currency=fin_currency,
        is_quarterly=True,
        cashflow_df=financials.get("quarterly_cashflow", pd.DataFrame()),
    )

    # Returns, risk, explanations, summary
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

    # Header snapshot (exact mirror of _extract_header_snapshot)
    latest_px = overview.get("current_price")
    if latest_px is None and not analysis_base_df.empty:
        latest_px = float(analysis_base_df["Close"].iloc[-1])
    prev_px = overview.get("previous_close")
    if prev_px is None and len(analysis_base_df) >= 2:
        prev_px = float(analysis_base_df["Close"].iloc[-2])
    header_chg_pct = None
    if latest_px is not None and prev_px and prev_px > 0:
        header_chg_pct = ((latest_px - prev_px) / prev_px) * 100.0

    # News summary metrics
    news_summary_text, avg_polarity = get_sentiment_summary(verified_df)
    if verified_df is not None and not verified_df.empty:
        total_n = len(verified_df)
        pos_pct = round(float((verified_df["Sentiment"] == "Positive").mean() * 100.0))
        neg_pct = round(float((verified_df["Sentiment"] == "Negative").mean() * 100.0))
        neu_pct = round(float((verified_df["Sentiment"] == "Neutral").mean() * 100.0))
        verified_count = int(
            verified_df["EvidenceStatus"]
            .isin(["Official confirmation found", "Supported by multiple independent sources"])
            .sum()
        )
    else:
        total_n, pos_pct, neg_pct, neu_pct, verified_count = 0, 0, 0, 0, 0

    _set_cache_headers(response, 180, bypass=refresh)
    return {
        "symbol": active_symbol,
        "company_name": overview.get("name") or display_name,
        "exchange": overview.get("exchange") or display_exchange,
        "currency": currency,
        "fin_currency": fin_currency,
        "market_cap_formatted": format_large_number(overview.get("market_cap"), currency),
        "header": {
            "latest_price": _clean_value(latest_px),
            "previous_close": _clean_value(prev_px),
            "price_text": _format_money(latest_px, currency),
            "change_pct": _clean_value(header_chg_pct),
            "market_state_label": format_market_state(overview.get("market_state")),
            "quote_timestamp": overview.get("quote_timestamp") or "Unavailable (delayed or historical)",
            "fetched_at": overview.get("retrieved_at") or "Unknown",
        },
        "overview": _clean_value(overview),
        "overall_summary": _clean_value(overall_summary),
        "price_adjustment": price_adjustment,
        "readiness": _clean_value(readiness),
        "full_readiness": _clean_value(full_readiness),
        "indicator_errors": indicator_errors,
        "indicator_explanations": _clean_value(indicator_explanations),
        "series": _serialize_ohlcv_series(working_df, include_time=False),
        "period_returns": _df_to_records(period_returns_df),
        "yearly_perf": _df_to_records(yearly_perf_df),
        "risk_full": _clean_value(risk_full),
        "annual_fin": _serialize_fin_result(annual_fin, fin_currency),
        "quarterly_fin": _serialize_fin_result(quarterly_fin, fin_currency),
        "bt_start_date": bt_start.isoformat(),
        "bt_end_date": bt_end.isoformat(),
        "initial_capital": cap_val,
        "backtest": _serialize_backtest_payload(
            portfolio_df, trade_df, bt_processed_df, metrics, bt_error
        ),
        "news": {
            "error": sentiment_error,
            "rss_available": bool(verified_result.get("rss_available", False)),
            "summary": news_summary_text,
            "avg_polarity": _clean_value(avg_polarity),
            "positive_threshold": POSITIVE_THRESHOLD,
            "negative_threshold": NEGATIVE_THRESHOLD,
            "counts": {
                "total": total_n,
                "pos_pct": pos_pct,
                "neg_pct": neg_pct,
                "neu_pct": neu_pct,
                "corroborated": verified_count,
            },
            "articles": _df_to_records(verified_df),
        },
    }


@app.get("/api/backtest")
def run_custom_backtest(
    response: Response,
    symbol: str = Query(..., min_length=1),
    start_date: str = Query(...),
    end_date: str = Query(...),
    initial_capital: float = Query(default=DEFAULT_INITIAL_CAPITAL),
):
    cleaned = clean_ticker_input(symbol)
    ok_t, t_err = validate_ticker_format(cleaned)
    if not ok_t:
        return JSONResponse(status_code=400, content={"error": t_err})

    try:
        bt_start = date.fromisoformat(start_date)
        bt_end = date.fromisoformat(end_date)
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "Invalid date format. Expected YYYY-MM-DD."})

    ok_d, d_err = validate_date_range(bt_start, bt_end)
    if not ok_d:
        return JSONResponse(status_code=400, content={"error": d_err})

    cap_val = max(1000.0, min(10000000.0, float(initial_capital)))

    try:
        new_bt_df, _ = _c_fetch_data(cleaned, bt_start, bt_end)
    except Exception as exc:
        return JSONResponse(status_code=503, content={"error": str(exc)})

    ok_bt, ok_bt_err = validate_ohlcv_dataframe(new_bt_df)
    if not ok_bt:
        _set_cache_headers(response, 180)
        return _serialize_backtest_payload(
            None, None, None, None, f"No usable price data in range ({ok_bt_err})."
        )
    if not check_analysis_readiness(new_bt_df)["backtest"]:
        _set_cache_headers(response, 180)
        return _serialize_backtest_payload(
            None,
            None,
            None,
            None,
            "SMA 20/50 crossover backtest requires at least 51 trading days of data.",
        )

    try:
        p_df, t_df, proc_df, m_dict = run_backtest(new_bt_df, initial_cash=cap_val)
    except ValueError as ve:
        return _serialize_backtest_payload(None, None, None, None, str(ve))
    except Exception as exc:
        return _serialize_backtest_payload(None, None, None, None, str(exc))

    _set_cache_headers(response, 180)
    return _serialize_backtest_payload(p_df, t_df, proc_df, m_dict, None)


def _fetch_compare_bundle(symbol: str, name: str, exchange: str):
    """Fetches profile, history, financials, and cached news for one company in parallel."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_ov = pool.submit(_c_overview, symbol)
        f_df = pool.submit(_c_full_history, symbol)
        f_fin = pool.submit(_c_financials, symbol)

        try:
            ov = f_ov.result()
        except Exception:
            ov = {"symbol": symbol, "name": name or symbol, "exchange": exchange or "Direct Ticker"}
        try:
            df, _ = f_df.result()
        except Exception:
            df = pd.DataFrame()
        try:
            fin_raw = f_fin.result()
        except Exception:
            fin_raw = {}

    # Cached multi-source news verification
    try:
        news_df = _c_news_verification(
            symbol,
            ov.get("name"),
            ov.get("website"),
            [],
            ov.get("country"),
        ).get("articles_df", pd.DataFrame())
    except Exception:
        news_df = pd.DataFrame()

    return ov, df, fin_raw, news_df


def _news_stats(ndf: pd.DataFrame) -> dict[str, Any]:
    if ndf is None or ndf.empty:
        return {
            "count": 0,
            "overall": "No articles available",
            "pos": "N/A",
            "neg": "N/A",
            "neu": "N/A",
            "avg": None,
        }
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
        "avg": _clean_value(avg),
    }


@app.get("/api/compare")
def compare_companies(
    response: Response,
    symbols: str | None = Query(default=None),
    names: str | None = Query(default=None),
    exchanges: str | None = Query(default=None),
    symbol_a: str | None = Query(default=None),
    symbol_b: str | None = Query(default=None),
    name_a: str = Query(default=""),
    name_b: str = Query(default=""),
    exchange_a: str = Query(default=""),
    exchange_b: str = Query(default=""),
    period: str = Query(default="1Y"),
    hypo_amount: float = Query(default=10000.0),
):
    # Support both new multi-peer `symbols=A,B,C,D,E` and legacy `symbol_a`/`symbol_b`
    if symbols:
        raw_syms = [s.strip() for s in symbols.split(",") if s.strip()]
        raw_names = [n.strip() for n in (names or "").split("|")] if names else []
        raw_exchs = [e.strip() for e in (exchanges or "").split("|")] if exchanges else []
    else:
        raw_syms = [s for s in (symbol_a, symbol_b) if s and s.strip()]
        raw_names = [name_a, name_b]
        raw_exchs = [exchange_a, exchange_b]

    ok_syms, clean_syms, sym_err = validate_peer_symbols(raw_syms, min_count=2, max_count=5)
    if not ok_syms:
        return JSONResponse(status_code=400, content={"error": sym_err})

    valid_periods = ("1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y")
    cmp_period = (period or "1Y").upper()
    if cmp_period not in valid_periods:
        cmp_period = "1Y"

    hypo_val = float(hypo_amount) if hypo_amount and hypo_amount > 0 else None

    # Fetch all peer bundles concurrently (TTL-cached per symbol)
    bundles = {}
    with ThreadPoolExecutor(max_workers=len(clean_syms)) as pool:
        futures = {}
        for i, sym in enumerate(clean_syms):
            nm = raw_names[i] if i < len(raw_names) else ""
            ex = raw_exchs[i] if i < len(raw_exchs) else ""
            futures[sym] = pool.submit(_fetch_compare_bundle, sym, nm, ex)
        for sym, fut in futures.items():
            bundles[sym] = fut.result()

    peers: list[dict[str, Any]] = []
    dfs_by_symbol: dict[str, pd.DataFrame] = {}

    for i, sym in enumerate(clean_syms):
        ov, df, fin_raw, news_df = bundles[sym]
        fallback_name = raw_names[i] if i < len(raw_names) else ""
        fallback_exch = raw_exchs[i] if i < len(raw_exchs) else ""
        disp_name = ov.get("name") or fallback_name or sym
        curr = ov.get("currency")
        fin_curr = fin_raw.get("currency") or curr
        annual_fin = analyze_financial_statements(
            fin_raw.get("annual_income", pd.DataFrame()),
            fin_raw.get("annual_balance", pd.DataFrame()),
            currency=fin_curr,
            cashflow_df=fin_raw.get("annual_cashflow", pd.DataFrame()),
        )
        dfs_by_symbol[sym] = df
        peers.append(
            {
                "symbol": sym,
                "name": disp_name,
                "sector": ov.get("sector") or "Data unavailable",
                "industry": ov.get("industry") or "Data unavailable",
                "exchange": ov.get("exchange") or fallback_exch or sym,
                "currency": curr,
                "fin_currency": fin_curr,
                "market_cap": ov.get("market_cap"),
                "annual_fin": annual_fin,
                "news_stats": _news_stats(news_df),
            }
        )

    # Multi-company normalized performance (base 100 across common overlapping dates)
    comp_res = compute_multi_normalized_comparison(dfs_by_symbol, cmp_period, hypo_val)
    if comp_res.get("available"):
        norm_df = comp_res["norm_df"]
        comparison = {
            "available": True,
            "symbols": comp_res["symbols"],
            "start_date": comp_res["start_date"],
            "end_date": comp_res["end_date"],
            "overlapping_days": comp_res["overlapping_days"],
            "dropped_unmatched_days": comp_res.get("dropped_unmatched_days", 0),
            "return_basis": comp_res.get("return_basis"),
            "dates": _format_index_dates(norm_df.index),
            "series": {
                sym: [_clean_float(v, 3) for v in norm_df[sym]] for sym in norm_df.columns
            },
            "returns": _clean_value(comp_res["returns"]),
            "risks": _clean_value(comp_res["risks"]),
            "hypothetical": _clean_value(comp_res["hypothetical"]),
        }
    else:
        comparison = {
            "available": False,
            "reason": comp_res.get("reason", "Historical comparison unavailable."),
        }

    # Peer-group financial benchmark (KPIs, medians, gaps, disclosures, insights)
    benchmark = build_peer_benchmark(peers)

    # Profile table
    def _row(label: str, getter):
        r = {"Attribute": label}
        for p in peers:
            r[p["symbol"]] = getter(p)
        return r

    profile_table = [
        _row("Company Name", lambda p: p["name"]),
        _row("Sector", lambda p: p["sector"]),
        _row("Industry", lambda p: p["industry"]),
        _row("Exchange", lambda p: p["exchange"]),
        _row("Trading Currency", lambda p: p["currency"] or "Data unavailable"),
        _row("Reporting Currency", lambda p: p["fin_currency"] or "Data unavailable"),
        _row("Market Cap (local)", lambda p: format_large_number(p["market_cap"], p["currency"])),
    ]

    # Latest annual financial statement summary table
    def _fmt_pct(val):
        return f"{val:+.2f}%" if val is not None and pd.notna(val) else "Unavailable"

    def _fin_row(label: str, getter):
        r = {"Metric": label}
        for p in peers:
            lat = p["annual_fin"].get("latest") or {}
            r[p["symbol"]] = getter(lat, p["fin_currency"])
        return r

    financial_table = [
        _fin_row("Latest Fiscal Period End", lambda l, _: l.get("Period Ending") or "Unavailable"),
        _fin_row("Revenue (local)", lambda l, c: format_large_number(l.get("Revenue"), c)),
        _fin_row("Revenue Growth YoY", lambda l, _: _fmt_pct(l.get("Revenue Growth (%)"))),
        _fin_row("Operating Income (local)", lambda l, c: format_large_number(l.get("Operating Income"), c)),
        _fin_row("Net Profit / Loss (local)", lambda l, c: format_large_number(l.get("Net Profit / Loss"), c)),
        _fin_row("Profit Growth YoY", lambda l, _: _fmt_pct(l.get("Profit Growth (%)"))),
        _fin_row("Total Debt (local)", lambda l, c: format_large_number(l.get("Total Debt"), c)),
        _fin_row("Total Assets (local)", lambda l, c: format_large_number(l.get("Total Assets"), c)),
        _fin_row("Free Cash Flow (local)", lambda l, c: format_large_number(l.get("Free Cash Flow"), c)),
    ]

    # News sentiment comparison table
    def _news_row(label: str, key: str):
        r = {"News Metric": label}
        for p in peers:
            r[p["symbol"]] = str(p["news_stats"].get(key, "N/A"))
        return r

    news_table = [
        _news_row("Articles Retrieved", "count"),
        _news_row("Overall Tone", "overall"),
        _news_row("Positive %", "pos"),
        _news_row("Negative %", "neg"),
        _news_row("Neutral %", "neu"),
    ]

    # Trading currency mismatch check
    trade_currencies = {p["currency"] for p in peers if p["currency"]}
    currency_mismatch = len(trade_currencies) > 1

    # Concise return/volatility takeaways across all selected peers
    takeaways: list[str] = []
    if comp_res.get("available"):
        rets = comp_res["returns"]
        best_sym = max(rets, key=lambda s: rets[s])
        worst_sym = min(rets, key=lambda s: rets[s])
        takeaways.append(
            f"Historical Return ({cmp_period}): {best_sym} led at {rets[best_sym]:+.2f}%, while {worst_sym} trailed at {rets[worst_sym]:+.2f}% (local currency, dividend-adjusted)."
        )
        vols = {
            s: r.get("annualized_volatility_pct")
            for s, r in comp_res["risks"].items()
            if r.get("annualized_volatility_pct") is not None
        }
        if len(vols) >= 2:
            calm_sym = min(vols, key=lambda s: vols[s])
            wild_sym = max(vols, key=lambda s: vols[s])
            takeaways.append(
                f"Annualized Volatility: {calm_sym} had the smallest price swings ({vols[calm_sym]:.2f}%), while {wild_sym} had the widest ({vols[wild_sym]:.2f}%)."
            )

    _set_cache_headers(response, 180)
    return {
        "symbols": clean_syms,
        "peers": [
            {
                "symbol": p["symbol"],
                "name": p["name"],
                "sector": p["sector"],
                "industry": p["industry"],
                "exchange": p["exchange"],
                "currency": p["currency"],
                "fin_currency": p["fin_currency"],
            }
            for p in peers
        ],
        "period": cmp_period,
        "currency_mismatch": currency_mismatch,
        "profile_table": profile_table,
        "comparison": comparison,
        "benchmark": _clean_value(benchmark),
        "financial_table": financial_table,
        "news_table": news_table,
        "takeaways": takeaways,
    }


@app.get("/api/benchmark-analysis")
def benchmark_analysis(
    response: Response,
    symbol: str = Query(..., min_length=1),
    benchmark: str | None = Query(default=None),
    exchange: str = Query(default=""),
    period: str = Query(default="1Y"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
):
    clean_sym = clean_ticker_input(symbol)
    ok_s, s_err = validate_ticker_format(clean_sym)
    if not ok_s:
        return JSONResponse(status_code=400, content={"error": s_err})

    default_name, default_sym = suggest_default_benchmark(clean_sym, exchange)

    if benchmark and benchmark.strip():
        chosen_bench = clean_ticker_input(benchmark)
        ok_b, b_err = validate_ticker_format(chosen_bench)
        if not ok_b:
            return JSONResponse(status_code=400, content={"error": b_err})
        bench_meta = BENCHMARK_METADATA.get(chosen_bench)
        bench_name = bench_meta["name"] if bench_meta else chosen_bench
        return_basis = bench_meta["return_basis"] if bench_meta else "price_return"
    else:
        chosen_bench = default_sym
        bench_name = default_name
        bench_meta = BENCHMARK_METADATA.get(chosen_bench)
        return_basis = bench_meta["return_basis"] if bench_meta else "price_return"

    # Match stock return adjustment strictly to the benchmark's return definition:
    # - Total Return benchmark (^SP500TR, ^XCMP) -> stock auto_adjust=True (dividends + splits)
    # - Price Return benchmark (^GSPC, ^IXIC, ^NSEI, ^BSESN) -> stock auto_adjust=False (splits only)
    stock_auto_adjust = return_basis == "total_return"

    p_key = (period or "1Y").upper()
    valid_periods = ("1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y", "MAX", "CUSTOM")
    if p_key not in valid_periods:
        p_key = "1Y"

    if p_key == "CUSTOM":
        ok_d, d_err = validate_date_range(start_date, end_date)
        if not ok_d:
            return JSONResponse(status_code=400, content={"error": d_err})

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_stock = pool.submit(_c_full_history, clean_sym, False, stock_auto_adjust)
        f_bench = pool.submit(_c_full_history, chosen_bench, False, False)
        try:
            stock_df, stock_meta = f_stock.result()
        except Exception as exc:
            return JSONResponse(status_code=503, content={"error": f"Unable to retrieve stock history: {exc}"})
        try:
            bench_df, _ = f_bench.result()
        except Exception as exc:
            return JSONResponse(status_code=503, content={"error": f"Unable to retrieve benchmark history: {exc}"})

    result = analyze_stock_vs_benchmark(
        stock_df=stock_df,
        bench_df=bench_df,
        period_key=p_key,
        bench_name=bench_name,
        bench_symbol=chosen_bench,
        stock_currency=stock_meta.get("currency"),
        stock_symbol=clean_sym,
        start_date=start_date,
        end_date=end_date,
        return_basis=return_basis,
    )
    result["default_benchmark"] = default_sym
    result["benchmark_options"] = BENCHMARK_CATALOG

    _set_cache_headers(response, 180)
    return _clean_value(result)


# --- Local static serving (Vercel serves public/ directly via CDN) ---
_PUBLIC_DIR = _ROOT_DIR / "public"
if _PUBLIC_DIR.is_dir():
    @app.get("/", include_in_schema=False)
    def serve_index():
        return FileResponse(_PUBLIC_DIR / "index.html")

    app.mount("/", StaticFiles(directory=str(_PUBLIC_DIR), html=True), name="static")
