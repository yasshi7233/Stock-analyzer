from datetime import datetime, timezone
import pandas as pd
import yfinance as yf

from validation import REQUIRED_OHLCV_COLUMNS, clean_search_query, clean_ticker_input


class DataProviderError(Exception):
    """Base exception for market data provider failures (network, timeout, rate limit, outage)."""


class ProviderRateLimitError(DataProviderError):
    """Raised when Yahoo Finance rejects requests due to rate limiting."""


class ProviderTimeoutError(DataProviderError):
    """Raised when a Yahoo Finance request times out."""


class ProviderConnectionError(DataProviderError):
    """Raised when a network connection to Yahoo Finance cannot be established."""


class ProviderServiceError(DataProviderError):
    """Raised when Yahoo Finance returns a service or parsing error."""


def classify_provider_error(exc: Exception) -> DataProviderError:
    """Maps raw network/HTTP/yfinance exceptions into user-friendly DataProviderError subclasses."""
    if isinstance(exc, DataProviderError):
        return exc

    exc_name = type(exc).__name__.lower()
    msg = str(exc).lower()

    if (
        "ratelimit" in exc_name
        or "too many requests" in msg
        or "rate limit" in msg
        or "429" in msg
    ):
        return ProviderRateLimitError(
            "Yahoo Finance rate limit reached. Please wait a moment and try again."
        )

    if isinstance(exc, TimeoutError) or "timeout" in exc_name or "timed out" in msg or "timeout" in msg:
        return ProviderTimeoutError(
            "Request to Yahoo Finance timed out. Please try again in a moment."
        )

    if (
        isinstance(exc, ConnectionError)
        or "connection" in exc_name
        or "connection" in msg
        or "network" in msg
        or "dns" in msg
        or "name resolution" in msg
        or "unreachable" in msg
    ):
        return ProviderConnectionError(
            "Unable to connect to Yahoo Finance. Please check your internet connection."
        )

    return ProviderServiceError(
        "Yahoo Finance service is temporarily unavailable or returned an unexpected response."
    )


def _is_missing_ticker_exception(exc: Exception) -> bool:
    """Returns True if a yfinance exception indicates a missing/delisted ticker rather than an outage."""
    exc_name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return (
        "tickermissing" in exc_name
        or "pricesmissing" in exc_name
        or "tzmissing" in exc_name
        or "possibly delisted" in msg
        or "no price data found" in msg
        or "no timezone found" in msg
    )


def _safe_str(value) -> str:
    """Returns a stripped string if value is a non-empty string, else empty string."""
    if isinstance(value, str):
        return value.strip()
    return ""


def search_stocks(query: str, max_results: int = 12, timeout: int = 15) -> list[dict]:
    """Searches Yahoo Finance dynamically for matching equity stocks.

    Parameters:
        query: Company name, partial name, or ticker symbol.
        max_results: Maximum quotes to request from Yahoo Finance.
        timeout: Request timeout in seconds.

    Returns:
        List of dicts with keys: symbol, name, exchange, exchange_code, quote_type.
        Returns an empty list if query is blank or no equities match.

    Raises:
        DataProviderError: On network, timeout, rate limit, or Yahoo Finance service failures.
    """
    clean_query = clean_search_query(query)
    if not clean_query:
        return []

    try:
        search_obj = yf.Search(
            clean_query,
            max_results=max_results,
            news_count=0,
            lists_count=0,
            include_cb=False,
            include_nav_links=False,
            include_research=False,
            include_cultural_assets=False,
            enable_fuzzy_query=True,
            recommended=0,
            timeout=timeout,
            raise_errors=True,
        )
        raw_quotes = getattr(search_obj, "quotes", None) or []
    except Exception as exc:
        raise classify_provider_error(exc) from exc

    if not isinstance(raw_quotes, list):
        return []

    results_by_symbol: dict[str, dict] = {}
    for quote in raw_quotes:
        if not isinstance(quote, dict):
            continue

        quote_type = _safe_str(quote.get("quoteType")).upper()
        type_disp = _safe_str(quote.get("typeDisp")).upper()
        is_equity = quote_type == "EQUITY" or (not quote_type and type_disp == "EQUITY")
        if not is_equity:
            continue

        symbol = _safe_str(quote.get("symbol"))
        if not symbol:
            continue

        long_name = _safe_str(quote.get("longname"))
        short_name = _safe_str(quote.get("shortname"))
        company_name = long_name or short_name or symbol

        exch_disp = _safe_str(quote.get("exchDisp"))
        exch_code = _safe_str(quote.get("exchange"))
        exchange = exch_disp or exch_code or "Exchange unavailable"

        dedup_key = symbol.upper()
        if dedup_key in results_by_symbol:
            existing = results_by_symbol[dedup_key]
            if existing["name"] == existing["symbol"] and company_name != symbol:
                existing["name"] = company_name
            if existing["exchange"] == "Exchange unavailable" and exchange != "Exchange unavailable":
                existing["exchange"] = exchange
            if not existing["exchange_code"] and exch_code:
                existing["exchange_code"] = exch_code
            continue

        results_by_symbol[dedup_key] = {
            "symbol": symbol,
            "name": company_name,
            "exchange": exchange,
            "exchange_code": exch_code,
            "quote_type": "EQUITY",
        }

    return list(results_by_symbol.values())


def fetch_stock_data(ticker: str, period: str = "1y", start=None, end=None) -> tuple[pd.DataFrame, dict]:
    """Fetches historical OHLCV data and ticker info from Yahoo Finance.

    Parameters:
        ticker: Cleaned or raw ticker symbol (e.g. 'AAPL', 'RELIANCE.NS', '7203.T').
        period: Valid yfinance period string (e.g. '1y', '5y') if start/end not used.
        start: Optional start date (string or date object).
        end: Optional end date (string or date object).

    Returns:
        tuple (df, metadata)
        - df: Cleaned DataFrame with columns ['Open', 'High', 'Low', 'Close', 'Volume']
        - metadata: dict with keys 'currency', 'shortName', 'symbol', 'exchange'

    Raises:
        DataProviderError: On network, timeout, rate limit, or Yahoo Finance service failures.
    """
    clean_ticker = clean_ticker_input(ticker)
    metadata = {
        "currency": None,
        "shortName": clean_ticker,
        "symbol": clean_ticker,
        "exchange": None,
    }
    if not clean_ticker:
        return pd.DataFrame(), metadata

    stock = yf.Ticker(clean_ticker)

    try:
        if start is not None and end is not None:
            df = stock.history(start=start, end=end, auto_adjust=False)
        else:
            df = stock.history(period=period, auto_adjust=False)
    except Exception as exc:
        if _is_missing_ticker_exception(exc):
            df = pd.DataFrame()
        else:
            raise classify_provider_error(exc) from exc

    if df is None or df.empty:
        # Fallback to yf.download in case history returns empty
        try:
            df = yf.download(clean_ticker, start=start, end=end, progress=False, auto_adjust=False)
        except Exception as exc:
            if _is_missing_ticker_exception(exc):
                df = pd.DataFrame()
            else:
                raise classify_provider_error(exc) from exc

    try:
        # fast_info is significantly faster than stock.info
        fast_info = getattr(stock, "fast_info", None)
        if fast_info is not None:
            curr = _safe_str(getattr(fast_info, "currency", None))
            if curr:
                metadata["currency"] = curr
            exch = _safe_str(getattr(fast_info, "exchange", None))
            if exch:
                metadata["exchange"] = exch

        if (metadata["currency"] is None or metadata["shortName"] == clean_ticker) and hasattr(stock, "info"):
            info = stock.info
            if isinstance(info, dict) and info:
                if metadata["currency"] is None:
                    curr = _safe_str(info.get("currency"))
                    if curr:
                        metadata["currency"] = curr
                short_name = _safe_str(info.get("shortName") or info.get("longName"))
                if short_name:
                    metadata["shortName"] = short_name
                if metadata["exchange"] is None:
                    exch = _safe_str(info.get("fullExchangeName") or info.get("exchange"))
                    if exch:
                        metadata["exchange"] = exch
    except Exception:
        # Missing metadata should not abort price analysis
        pass

    if df is None or df.empty:
        return pd.DataFrame(), metadata

    # Handle MultiIndex columns if returned by yf.download
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    required_cols = list(REQUIRED_OHLCV_COLUMNS)
    available_cols = [c for c in required_cols if c in df.columns]
    if len(available_cols) < len(required_cols):
        return pd.DataFrame(), metadata

    df = df[required_cols].copy()
    # Normalize index to DatetimeIndex without timezone for clean plotting
    if hasattr(df.index, "tz") and df.index.tz is not None:
        df.index = df.index.tz_localize(None)

    for col in required_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df.dropna(subset=["Close"], inplace=True)
    if df.empty:
        return pd.DataFrame(), metadata

    return df, metadata


def _clean_ohlcv_df(df: pd.DataFrame) -> pd.DataFrame:
    """Normalizes columns, timezone, date ordering, duplicates, and numeric types."""
    if df is None or df.empty:
        return pd.DataFrame()

    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = out.columns.get_level_values(0)

    required_cols = list(REQUIRED_OHLCV_COLUMNS)
    if any(col not in out.columns for col in required_cols):
        return pd.DataFrame()

    out = out[required_cols].copy()
    if hasattr(out.index, "tz") and out.index.tz is not None:
        out.index = out.index.tz_localize(None)

    for col in required_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out.dropna(subset=["Close"], inplace=True)
    if out.empty:
        return pd.DataFrame()

    # Keep chronological order and deduplicate repeated timestamps
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    return out


def _safe_float(value) -> float | None:
    """Converts a value to float if finite and numeric, else returns None."""
    try:
        num = float(value)
        if pd.isna(num):
            return None
        return num
    except (TypeError, ValueError):
        return None


def _safe_int(value) -> int | None:
    """Converts a value to int if valid, else returns None."""
    num = _safe_float(value)
    if num is None:
        return None
    return int(num)


def _format_epoch_timestamp(epoch_value) -> str | None:
    """Formats a Unix epoch timestamp into a readable UTC string."""
    epoch_num = _safe_int(epoch_value)
    if epoch_num is None or epoch_num <= 0:
        return None
    try:
        dt = datetime.fromtimestamp(epoch_num, tz=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except (OSError, OverflowError, ValueError):
        return None


def fetch_company_overview(ticker: str) -> dict:
    """Fetches company background metadata and latest available market quote fields.

    Returns a dict with 'Data unavailable'/None for any fields not provided by Yahoo Finance.
    """
    clean_ticker = clean_ticker_input(ticker)
    overview = {
        "symbol": clean_ticker,
        "name": clean_ticker,
        "exchange": None,
        "country": None,
        "sector": None,
        "industry": None,
        "currency": None,
        "financial_currency": None,
        "website": None,
        "employees": None,
        "market_cap": None,
        "business_summary": None,
        "current_price": None,
        "previous_close": None,
        "open_price": None,
        "day_high": None,
        "day_low": None,
        "volume": None,
        "fifty_two_week_high": None,
        "fifty_two_week_low": None,
        "market_state": None,
        "quote_timestamp": None,
        "retrieved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if not clean_ticker:
        return overview

    stock = yf.Ticker(clean_ticker)

    info = {}
    try:
        raw_info = stock.info
        if isinstance(raw_info, dict):
            info = raw_info
    except Exception as exc:
        if not _is_missing_ticker_exception(exc):
            # Try fast_info before failing; raise only if fast_info also unavailable
            try:
                fi = getattr(stock, "fast_info", None)
                if fi is None:
                    raise classify_provider_error(exc) from exc
            except DataProviderError:
                raise
            except Exception:
                raise classify_provider_error(exc) from exc

    if info:
        overview["name"] = _safe_str(info.get("longName") or info.get("shortName")) or clean_ticker
        overview["exchange"] = _safe_str(info.get("fullExchangeName") or info.get("exchange")) or None
        overview["country"] = _safe_str(info.get("country")) or None
        overview["sector"] = _safe_str(info.get("sector")) or None
        overview["industry"] = _safe_str(info.get("industry")) or None
        overview["currency"] = _safe_str(info.get("currency")) or None
        overview["financial_currency"] = _safe_str(info.get("financialCurrency")) or overview["currency"]
        overview["website"] = _safe_str(info.get("website")) or None
        overview["employees"] = _safe_int(info.get("fullTimeEmployees"))
        overview["market_cap"] = _safe_float(info.get("marketCap"))
        overview["business_summary"] = _safe_str(info.get("longBusinessSummary")) or None

        overview["current_price"] = _safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
        overview["previous_close"] = _safe_float(info.get("regularMarketPreviousClose") or info.get("previousClose"))
        overview["open_price"] = _safe_float(info.get("regularMarketOpen") or info.get("open"))
        overview["day_high"] = _safe_float(info.get("regularMarketDayHigh") or info.get("dayHigh"))
        overview["day_low"] = _safe_float(info.get("regularMarketDayLow") or info.get("dayLow"))
        overview["volume"] = _safe_int(info.get("regularMarketVolume") or info.get("volume"))
        overview["fifty_two_week_high"] = _safe_float(info.get("fiftyTwoWeekHigh"))
        overview["fifty_two_week_low"] = _safe_float(info.get("fiftyTwoWeekLow"))
        overview["market_state"] = _safe_str(info.get("marketState")) or None
        overview["quote_timestamp"] = _format_epoch_timestamp(info.get("regularMarketTime"))

    # Fill any missing quote essentials from fast_info if available
    try:
        fi = getattr(stock, "fast_info", None)
        if fi is not None:
            if overview["currency"] is None:
                overview["currency"] = _safe_str(getattr(fi, "currency", None)) or None
            if overview["exchange"] is None:
                overview["exchange"] = _safe_str(getattr(fi, "exchange", None)) or None
            if overview["current_price"] is None:
                overview["current_price"] = _safe_float(getattr(fi, "last_price", None))
            if overview["previous_close"] is None:
                overview["previous_close"] = _safe_float(getattr(fi, "previous_close", None))
            if overview["open_price"] is None:
                overview["open_price"] = _safe_float(getattr(fi, "open", None))
            if overview["day_high"] is None:
                overview["day_high"] = _safe_float(getattr(fi, "day_high", None))
            if overview["day_low"] is None:
                overview["day_low"] = _safe_float(getattr(fi, "day_low", None))
            if overview["volume"] is None:
                overview["volume"] = _safe_int(getattr(fi, "last_volume", None))
            if overview["fifty_two_week_high"] is None:
                overview["fifty_two_week_high"] = _safe_float(getattr(fi, "year_high", None))
            if overview["fifty_two_week_low"] is None:
                overview["fifty_two_week_low"] = _safe_float(getattr(fi, "year_low", None))
            if overview["market_cap"] is None:
                overview["market_cap"] = _safe_float(getattr(fi, "market_cap", None))
    except Exception:
        pass

    return overview


def fetch_full_history(ticker: str, auto_adjust: bool = True) -> tuple[pd.DataFrame, dict]:
    """Fetches maximum available daily OHLCV history.

    - auto_adjust=True (default): split- and dividend-adjusted (Total Return basis).
    - auto_adjust=False: split-adjusted only, excluding dividends (Price Return basis),
      used when comparing against price-only market indices for apples-to-apples returns.
    """
    clean_ticker = clean_ticker_input(ticker)
    adjustment_label = (
        "Dividend and split adjusted (auto_adjust=True, Total Return)"
        if auto_adjust
        else "Split adjusted only, excluding dividends (auto_adjust=False, Price Return)"
    )
    metadata = {
        "currency": None,
        "shortName": clean_ticker,
        "symbol": clean_ticker,
        "exchange": None,
        "price_adjustment": adjustment_label,
        "auto_adjust": auto_adjust,
    }
    if not clean_ticker:
        return pd.DataFrame(), metadata

    stock = yf.Ticker(clean_ticker)
    missing_from_history = False
    try:
        df = stock.history(period="max", auto_adjust=auto_adjust)
    except Exception as exc:
        if _is_missing_ticker_exception(exc):
            df = pd.DataFrame()
            missing_from_history = True
        else:
            raise classify_provider_error(exc) from exc

    if (df is None or df.empty) and not missing_from_history:
        try:
            df = yf.download(clean_ticker, period="max", progress=False, auto_adjust=auto_adjust)
        except Exception as exc:
            if _is_missing_ticker_exception(exc):
                df = pd.DataFrame()
            else:
                raise classify_provider_error(exc) from exc

    try:
        fi = getattr(stock, "fast_info", None)
        if fi is not None:
            curr = _safe_str(getattr(fi, "currency", None))
            if curr:
                metadata["currency"] = curr
            exch = _safe_str(getattr(fi, "exchange", None))
            if exch:
                metadata["exchange"] = exch
    except Exception:
        pass

    cleaned = _clean_ohlcv_df(df)
    return cleaned, metadata


def fetch_intraday_session(ticker: str) -> pd.DataFrame:
    """Fetches 15-minute intraday OHLCV data for the latest available trading day."""
    clean_ticker = clean_ticker_input(ticker)
    if not clean_ticker:
        return pd.DataFrame()

    stock = yf.Ticker(clean_ticker)
    try:
        df = stock.history(period="5d", interval="15m", auto_adjust=True)
    except Exception as exc:
        if _is_missing_ticker_exception(exc):
            return pd.DataFrame()
        raise classify_provider_error(exc) from exc

    cleaned = _clean_ohlcv_df(df)
    if cleaned.empty:
        return pd.DataFrame()

    latest_day = cleaned.index.date[-1]
    day_df = cleaned[cleaned.index.date == latest_day].copy()
    return day_df


def fetch_financial_statements(ticker: str) -> dict:
    """Fetches annual and quarterly income statements, balance sheets, and cash flow statements from Yahoo Finance."""
    clean_ticker = clean_ticker_input(ticker)
    result = {
        "currency": None,
        "annual_income": pd.DataFrame(),
        "annual_balance": pd.DataFrame(),
        "annual_cashflow": pd.DataFrame(),
        "quarterly_income": pd.DataFrame(),
        "quarterly_balance": pd.DataFrame(),
        "quarterly_cashflow": pd.DataFrame(),
    }
    if not clean_ticker:
        return result

    stock = yf.Ticker(clean_ticker)
    has_info = False
    try:
        info = stock.info
        if isinstance(info, dict) and info:
            has_info = True
            result["currency"] = _safe_str(info.get("financialCurrency") or info.get("currency")) or None
    except Exception:
        pass

    if not has_info:
        return result

    if result["currency"] is None:
        try:
            fi = getattr(stock, "fast_info", None)
            if fi is not None:
                result["currency"] = _safe_str(getattr(fi, "currency", None)) or None
        except Exception:
            pass

    for attr, key in [
        ("income_stmt", "annual_income"),
        ("balance_sheet", "annual_balance"),
        ("cashflow", "annual_cashflow"),
        ("quarterly_income_stmt", "quarterly_income"),
        ("quarterly_balance_sheet", "quarterly_balance"),
        ("quarterly_cashflow", "quarterly_cashflow"),
    ]:
        try:
            stmt = getattr(stock, attr, None)
            if isinstance(stmt, pd.DataFrame) and not stmt.empty:
                result[key] = stmt.copy()
        except Exception:
            pass

    return result


def fetch_sec_filings(ticker: str) -> list[dict]:
    """Fetches recent SEC EDGAR filings via yfinance when available (US/ADR stocks)."""
    clean_ticker = clean_ticker_input(ticker)
    if not clean_ticker:
        return []
    stock = yf.Ticker(clean_ticker)
    try:
        filings = getattr(stock, "sec_filings", None)
        if isinstance(filings, list):
            return filings[:25]
    except Exception:
        pass
    return []


MARKET_INDICES = [
    ("NIFTY 50", "^NSEI"),
    ("SENSEX", "^BSESN"),
    ("NASDAQ Composite", "^IXIC"),
    ("S&P 500", "^GSPC"),
]


def fetch_market_indices_snapshot() -> list[dict]:
    """Fetches latest available index values and day-over-day changes using yfinance batch download."""
    symbols = [sym for _, sym in MARKET_INDICES]
    batch_df = pd.DataFrame()
    try:
        batch_df = yf.download(
            symbols,
            period="5d",
            progress=False,
            auto_adjust=False,
            group_by="ticker",
            threads=True,
        )
    except Exception:
        batch_df = pd.DataFrame()

    snapshots = []
    for name, symbol in MARKET_INDICES:
        entry = {
            "name": name,
            "symbol": symbol,
            "price": None,
            "change": None,
            "change_pct": None,
            "as_of": None,
            "currency": "INR" if symbol in ("^NSEI", "^BSESN") else "USD",
            "available": False,
        }
        try:
            sub_df = pd.DataFrame()
            if isinstance(batch_df, pd.DataFrame) and not batch_df.empty:
                if isinstance(batch_df.columns, pd.MultiIndex) and symbol in batch_df.columns.levels[0]:
                    sub_df = batch_df[symbol].copy()
                elif not isinstance(batch_df.columns, pd.MultiIndex):
                    sub_df = batch_df.copy()

            if sub_df.empty:
                sub_df = yf.Ticker(symbol).history(period="5d", auto_adjust=False)

            cleaned = _clean_ohlcv_df(sub_df)
            if not cleaned.empty:
                latest_close = float(cleaned["Close"].iloc[-1])
                prev_close = float(cleaned["Close"].iloc[-2]) if len(cleaned) >= 2 else None
                entry["price"] = latest_close
                entry["as_of"] = cleaned.index[-1].strftime("%Y-%m-%d")
                entry["available"] = True
                if prev_close and prev_close > 0:
                    entry["change"] = latest_close - prev_close
                    entry["change_pct"] = ((latest_close - prev_close) / prev_close) * 100.0
        except Exception:
            pass
        snapshots.append(entry)
    return snapshots


def fetch_index_history(symbol: str, period: str = "1Y") -> pd.DataFrame:
    """Fetches historical or intraday OHLCV data for a market index via yfinance."""
    clean_sym = clean_ticker_input(symbol)
    if not clean_sym:
        return pd.DataFrame()

    p = (period or "1Y").upper()
    if p == "1D":
        return fetch_intraday_session(clean_sym)

    stock = yf.Ticker(clean_sym)
    try:
        if p == "1W":
            df = stock.history(period="5d", interval="1h", auto_adjust=True)
            if df is None or df.empty:
                df = stock.history(period="5d", auto_adjust=True)
        elif p == "1M":
            df = stock.history(period="1mo", auto_adjust=True)
        else:
            df = stock.history(period="1y", auto_adjust=True)
    except Exception as exc:
        if _is_missing_ticker_exception(exc):
            return pd.DataFrame()
        raise classify_provider_error(exc) from exc

    return _clean_ohlcv_df(df)


def display_summary(df: pd.DataFrame, ticker: str, currency: str | None = None):
    """Displays a console summary of the stock data."""
    if df.empty:
        print(f"No data available for {ticker}")
        return

    prefix = f"{currency} " if currency else ""
    print(f"--- Summary for {ticker} ---")
    print(f"Total trading days: {len(df)}")
    print(f"Latest closing price: {prefix}{df['Close'].iloc[-1]:.2f}")
    print(f"Average daily volume: {int(df['Volume'].mean()):,}")
    print(df.head())


if __name__ == "__main__":
    user_ticker = input("Enter the stock ticker symbol (e.g., AAPL): ").strip().upper()
    if user_ticker:
        data, meta = fetch_stock_data(user_ticker)
        if not data.empty:
            display_summary(data, user_ticker, meta.get("currency"))
        else:
            print(f"No data could be retrieved for ticker '{user_ticker}'.")
