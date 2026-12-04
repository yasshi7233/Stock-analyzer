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
