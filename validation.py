from datetime import date, datetime
import re
from typing import Any, Dict, Tuple

import pandas as pd


_VALID_TICKER_RE = re.compile(r"^[A-Z0-9.\-&^=/]+$")
_HAS_ALNUM_RE = re.compile(r"[A-Z0-9]")
REQUIRED_OHLCV_COLUMNS = ("Open", "High", "Low", "Close", "Volume")


def clean_ticker_input(ticker: Any) -> str:
    """Sanitizes and normalizes stock ticker input.

    Parameters:
        ticker: User-provided ticker string or object.

    Returns:
        Stripped, uppercase string if valid; empty string otherwise.
    """
    if not ticker or not isinstance(ticker, str):
        return ""
    return ticker.strip().upper()


def clean_search_query(query: Any) -> str:
    """Sanitizes a company or ticker search query.

    Parameters:
        query: User-provided search string.

    Returns:
        Trimmed string with collapsed internal whitespace, or empty string.
    """
    if not query or not isinstance(query, str):
        return ""
    return " ".join(query.strip().split())


def validate_ticker_format(ticker: Any) -> Tuple[bool, str]:
    """Validates that a ticker symbol has a usable format for Yahoo Finance.

    Parameters:
        ticker: Raw or cleaned ticker symbol.

    Returns:
        Tuple of (is_valid: bool, error_message: str).
    """
    cleaned = clean_ticker_input(ticker)
    if not cleaned:
        return False, "Please enter a non-empty ticker symbol."
    if len(cleaned) > 25:
        return False, "Ticker symbol is too long (maximum 25 characters)."
    if any(ch.isspace() for ch in cleaned):
        return False, "Ticker symbol cannot contain spaces."
    if not _VALID_TICKER_RE.match(cleaned) or not _HAS_ALNUM_RE.search(cleaned):
        return (
            False,
            "Ticker symbol contains invalid characters. Use letters, digits, or standard exchange suffixes (e.g., AAPL, RELIANCE.NS).",
        )
    return True, ""


def validate_date_range(start_date: Any, end_date: Any) -> Tuple[bool, str]:
    """Validates that start_date and end_date are valid dates and start_date precedes end_date.

    Parameters:
        start_date: Start date as a date object, datetime object, or ISO string (YYYY-MM-DD).
        end_date: End date as a date object, datetime object, or ISO string (YYYY-MM-DD).

    Returns:
        Tuple of (is_valid: bool, error_message: str).
    """
    if start_date is None or end_date is None:
        return False, "Start date and end date must not be empty."

    parsed_start = start_date
    if isinstance(parsed_start, str):
        try:
            parsed_start = date.fromisoformat(parsed_start.strip())
        except (ValueError, TypeError):
            return False, "Invalid start date format. Expected YYYY-MM-DD."

    parsed_end = end_date
    if isinstance(parsed_end, str):
        try:
            parsed_end = date.fromisoformat(parsed_end.strip())
        except (ValueError, TypeError):
            return False, "Invalid end date format. Expected YYYY-MM-DD."

    # Convert datetime to date for clean comparison if needed
    if isinstance(parsed_start, datetime):
        parsed_start = parsed_start.date()
    if isinstance(parsed_end, datetime):
        parsed_end = parsed_end.date()

    if not isinstance(parsed_start, date) or not isinstance(parsed_end, date):
        return False, "Start date and end date must be valid date objects."

    if parsed_start >= parsed_end:
        return False, "Start date must be before end date."

    return True, ""


def validate_ohlcv_dataframe(df: Any) -> Tuple[bool, str]:
    """Validates that historical market data has required OHLCV columns and usable prices.

    Parameters:
        df: Candidate pandas DataFrame returned from market data fetching.

    Returns:
        Tuple of (is_valid: bool, error_message: str).
    """
    if not isinstance(df, pd.DataFrame) or df.empty:
        return False, "No historical price data available."

    missing_cols = [col for col in REQUIRED_OHLCV_COLUMNS if col not in df.columns]
    if missing_cols:
        return False, f"Market data is missing required columns: {', '.join(missing_cols)}."

    close_series = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close_series.empty:
        return False, "Market data contains no valid numeric Close prices."

    if (close_series <= 0).all():
        return False, "Market data contains no positive Close prices."

    return True, ""


def check_analysis_readiness(df: Any) -> Dict[str, Any]:
    """Evaluates whether sufficient historical observations exist for each analysis feature.

    Parameters:
        df: Historical OHLCV DataFrame.

    Returns:
        Dict with 'total_rows' and boolean flags for price_chart, sma_20, sma_50,
        rsi_14, macd, and backtest.
    """
    if not isinstance(df, pd.DataFrame) or df.empty or "Close" not in df.columns:
        total_rows = 0
    else:
        total_rows = int(pd.to_numeric(df["Close"], errors="coerce").dropna().shape[0])

    return {
        "total_rows": total_rows,
        "price_chart": total_rows >= 1,
        "sma_20": total_rows >= 20,
        "sma_50": total_rows >= 50,
        "rsi_14": total_rows >= 15,
        "macd": total_rows >= 26,
        "backtest": total_rows >= 51,
    }


def validate_peer_symbols(
    symbols: Any, min_count: int = 2, max_count: int = 5
) -> Tuple[bool, list[str], str]:
    """Validates a list of stock symbols for peer benchmarking (2 to 5 unique valid tickers)."""
    if not isinstance(symbols, (list, tuple)):
        return False, [], "Peer symbols must be provided as a list."

    cleaned_unique: list[str] = []
    seen: set[str] = set()
    for raw in symbols:
        sym = clean_ticker_input(raw)
        if not sym:
            continue
        ok, err = validate_ticker_format(sym)
        if not ok:
            return False, [], f"Invalid ticker '{sym}': {err}"
        if sym in seen:
            return False, [], f"Duplicate listing '{sym}' selected. Choose distinct companies for peer comparison."
        seen.add(sym)
        cleaned_unique.append(sym)

    if len(cleaned_unique) < min_count:
        return False, cleaned_unique, f"Select at least {min_count} different companies to compare."
    if len(cleaned_unique) > max_count:
        return False, cleaned_unique, f"You can compare up to {max_count} companies at a time."

    return True, cleaned_unique, ""
