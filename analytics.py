from datetime import datetime
import numpy as np
import pandas as pd


def _format_indian_comma(val: float) -> str:
    """Formats a positive float with Indian numbering commas (e.g., 9,21,165.10)."""
    whole, dec = f"{val:.2f}".split(".")
    if len(whole) <= 3:
        return f"{whole}.{dec}"
    last_three = whole[-3:]
    rest = whole[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return f"{','.join(reversed(groups))},{last_three}.{dec}"


def format_large_number(value, currency: str | None = None) -> str:
    """Formats large monetary values using Lakhs/Crores for INR and M/B/T internationally."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "Data unavailable"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "Data unavailable"

    sign = "-" if num < 0 else ""
    abs_num = abs(num)
    prefix = f"{currency} " if currency else ""

    if currency and currency.upper() == "INR":
        if abs_num >= 1e7:
            formatted = f"{_format_indian_comma(abs_num / 1e7)} Cr"
        elif abs_num >= 1e5:
            formatted = f"{_format_indian_comma(abs_num / 1e5)} L"
        else:
            formatted = _format_indian_comma(abs_num)
        return f"{sign}{prefix}{formatted}"

    if abs_num >= 1e12:
        formatted = f"{abs_num / 1e12:.2f}T"
    elif abs_num >= 1e9:
        formatted = f"{abs_num / 1e9:.2f}B"
    elif abs_num >= 1e6:
        formatted = f"{abs_num / 1e6:.2f}M"
    elif abs_num >= 1e3:
        formatted = f"{abs_num / 1e3:.2f}K"
    else:
        formatted = f"{abs_num:,.2f}"
    return f"{sign}{prefix}{formatted}"


def format_market_state(state: str | None) -> str:
    """Translates Yahoo Finance marketState codes into plain English."""
    if not state:
        return "Status unavailable"
    code = state.upper().strip()
    mapping = {
        "REGULAR": "Market Open",
        "PRE": "Pre-Market (Regular Session Closed)",
        "PREPRE": "Pre-Market (Regular Session Closed)",
        "POST": "After-Hours (Regular Session Closed)",
        "POSTPOST": "Market Closed",
        "CLOSED": "Market Closed",
    }
    return mapping.get(code, f"Status: {state}")


def calculate_period_returns(df: pd.DataFrame) -> pd.DataFrame:
    """Computes returns across standard time periods from sorted daily Close prices.

    Incomplete historical periods (where history does not reach back far enough) are
    explicitly marked as unavailable rather than mislabeled as complete periods.
    """
    if df is None or df.empty or "Close" not in df.columns:
        return pd.DataFrame()

    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close.empty:
        return pd.DataFrame()

    latest_date = close.index[-1]
    latest_price = float(close.iloc[-1])
    first_date = close.index[0]

    def _compute_return(ref_price: float | None) -> float | None:
        if ref_price is None or ref_price <= 0:
            return None
        return round(((latest_price - ref_price) / ref_price) * 100.0, 2)

    rows = []

    # 1. Latest trading session
    if len(close) >= 2:
        prev_close = float(close.iloc[-2])
        ret = _compute_return(prev_close)
        rows.append(
            {
                "Period": "Latest Session",
                "Reference Date": close.index[-2].strftime("%Y-%m-%d"),
                "Return (%)": ret,
                "Status": "Available" if ret is not None else "Data unavailable",
            }
        )
    else:
        rows.append(
            {"Period": "Latest Session", "Reference Date": "N/A", "Return (%)": None, "Status": "Insufficient history"}
        )

    # 2. Calendar offset lookbacks
    lookbacks = [
        ("1 Week", pd.DateOffset(weeks=1)),
        ("1 Month", pd.DateOffset(months=1)),
        ("3 Months", pd.DateOffset(months=3)),
        ("6 Months", pd.DateOffset(months=6)),
    ]

    for label, offset in lookbacks:
        target = latest_date - offset
        prior = close.loc[close.index <= target]
        if prior.empty or first_date > target:
            rows.append(
                {"Period": label, "Reference Date": "N/A", "Return (%)": None, "Status": "Insufficient history"}
            )
        else:
            ref_price = float(prior.iloc[-1])
            ret = _compute_return(ref_price)
            rows.append(
                {
                    "Period": label,
                    "Reference Date": prior.index[-1].strftime("%Y-%m-%d"),
                    "Return (%)": ret,
                    "Status": "Available",
                }
            )

    # 3. Year to Date (previous calendar year's final available close)
    prev_year_end = pd.Timestamp(year=latest_date.year - 1, month=12, day=31)
    prior_ytd = close.loc[close.index <= prev_year_end]
    if prior_ytd.empty:
        rows.append(
            {
                "Period": "Year to Date (YTD)",
                "Reference Date": "N/A",
                "Return (%)": None,
                "Status": "Insufficient history (listed this year)",
            }
        )
    else:
        ref_price = float(prior_ytd.iloc[-1])
        rows.append(
            {
                "Period": "Year to Date (YTD)",
                "Reference Date": prior_ytd.index[-1].strftime("%Y-%m-%d"),
                "Return (%)": _compute_return(ref_price),
                "Status": "Available",
            }
        )

    # 4. Multi-year lookbacks
    for label, years in [("1 Year", 1), ("3 Years", 3), ("5 Years", 5), ("10 Years", 10)]:
        target = latest_date - pd.DateOffset(years=years)
        prior = close.loc[close.index <= target]
        if prior.empty or first_date > target:
            rows.append(
                {"Period": label, "Reference Date": "N/A", "Return (%)": None, "Status": "Insufficient history"}
            )
        else:
            ref_price = float(prior.iloc[-1])
            rows.append(
                {
                    "Period": label,
                    "Reference Date": prior.index[-1].strftime("%Y-%m-%d"),
                    "Return (%)": _compute_return(ref_price),
                    "Status": "Available",
                }
            )

    return pd.DataFrame(rows)


def filter_history_by_period(df: pd.DataFrame, period_key: str) -> pd.DataFrame:
    """Slices a daily OHLCV DataFrame for standard quick-period buttons."""
    if df is None or df.empty:
        return pd.DataFrame()
    if period_key == "MAX":
        return df.copy()

    latest_date = df.index[-1]
    if period_key == "YTD":
        start_cutoff = pd.Timestamp(year=latest_date.year, month=1, day=1)
        # Include prior year's last day if available so YTD chart starts cleanly from reference
        prev_year_rows = df.loc[df.index < start_cutoff]
        if not prev_year_rows.empty:
            start_cutoff = prev_year_rows.index[-1]
    else:
        offsets = {
            "1W": pd.DateOffset(weeks=1),
            "1M": pd.DateOffset(months=1),
            "3M": pd.DateOffset(months=3),
            "6M": pd.DateOffset(months=6),
            "1Y": pd.DateOffset(years=1),
            "3Y": pd.DateOffset(years=3),
            "5Y": pd.DateOffset(years=5),
            "10Y": pd.DateOffset(years=10),
        }
        offset = offsets.get(period_key)
        if offset is None:
            return df.copy()
        start_cutoff = latest_date - offset

    return df.loc[df.index >= start_cutoff].copy()


def calculate_yearly_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Computes calendar year-by-year stock performance using previous year's final close."""
    if df is None or df.empty or "Close" not in df.columns:
        return pd.DataFrame()

    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close.empty:
        return pd.DataFrame()

    current_year = datetime.now().year
    years = sorted(close.index.year.unique())
    rows = []

    for yr in years:
        yr_series = close[close.index.year == yr]
        if yr_series.empty:
            continue
        end_price = float(yr_series.iloc[-1])

        prev_yr_series = close[close.index.year == (yr - 1)]
        if prev_yr_series.empty:
            # Skip incomplete first listing year for completed-year table unless it is the current YTD year
            if yr == current_year:
                start_price = float(yr_series.iloc[0])
                pct = ((end_price - start_price) / start_price) * 100.0 if start_price > 0 else 0.0
                direction = "Increased" if pct > 0 else ("Decreased" if pct < 0 else "Unchanged")
                rows.append(
                    {
                        "Year": f"{yr} (YTD since listing)",
                        "SortYear": yr,
                        "Starting Reference Price": round(start_price, 2),
                        "Ending Price": round(end_price, 2),
                        "Return (%)": round(pct, 2),
                        "Direction": direction,
                    }
                )
            continue

        start_price = float(prev_yr_series.iloc[-1])
        pct = ((end_price - start_price) / start_price) * 100.0 if start_price > 0 else 0.0
        direction = "Increased" if pct > 0 else ("Decreased" if pct < 0 else "Unchanged")
        label = f"{yr} (YTD)" if yr == current_year else str(yr)

        rows.append(
            {
                "Year": label,
                "SortYear": yr,
                "Starting Reference Price": round(start_price, 2),
                "Ending Price": round(end_price, 2),
                "Return (%)": round(pct, 2),
                "Direction": direction,
            }
        )

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).sort_values("SortYear").reset_index(drop=True)


def calculate_basic_risk(df: pd.DataFrame) -> dict:
    """Computes straightforward historical risk metrics and plain-English explanations."""
    if df is None or df.empty or "Close" not in df.columns:
        return {"available": False}

    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if len(close) < 2:
        return {"available": False}

    daily_returns = close.pct_change().dropna() * 100.0
    if daily_returns.empty:
        return {"available": False}

    daily_vol = float(daily_returns.std())
    annualized_vol = float(daily_vol * np.sqrt(252))
    largest_gain = float(daily_returns.max())
    largest_gain_date = daily_returns.idxmax().strftime("%Y-%m-%d")
    largest_loss = float(daily_returns.min())
    largest_loss_date = daily_returns.idxmin().strftime("%Y-%m-%d")

    running_peak = close.cummax()
    drawdown = ((close - running_peak) / running_peak) * 100.0
    max_drawdown = float(drawdown.min())
    max_dd_date = drawdown.idxmin().strftime("%Y-%m-%d")

    if daily_vol < 1.2:
        fluctuation_desc = "relatively mild day-to-day price swings"
    elif daily_vol < 2.5:
        fluctuation_desc = "moderate day-to-day price fluctuations"
    else:
        fluctuation_desc = "wide day-to-day price fluctuations (higher volatility)"

    return {
        "available": True,
        "daily_volatility_pct": round(daily_vol, 2),
        "annualized_volatility_pct": round(annualized_vol, 2),
        "max_drawdown_pct": round(max_drawdown, 2),
        "max_drawdown_date": max_dd_date,
        "largest_gain_pct": round(largest_gain, 2),
        "largest_gain_date": largest_gain_date,
        "largest_loss_pct": round(largest_loss, 2),
        "largest_loss_date": largest_loss_date,
        "volatility_explanation": (
            f"On a typical trading day in this period, the stock moved about ±{daily_vol:.2f}%, "
            f"indicating {fluctuation_desc}."
        ),
        "drawdown_explanation": (
            f"The stock experienced a maximum decline of {abs(max_drawdown):.2f}% from a previous peak "
            f"(reaching its steepest drop on {max_dd_date})."
        ),
        "extremes_explanation": (
            f"Its biggest single-day rise was {largest_gain:+.2f}% ({largest_gain_date}) and its "
            f"biggest single-day drop was {largest_loss:+.2f}% ({largest_loss_date})."
        ),
    }


def explain_indicators(df: pd.DataFrame, readiness: dict) -> dict:
    """Builds dynamic 3-part beginner explanations for SMA, RSI, and MACD from actual values."""
    if df is None or df.empty:
        return {}

    latest_date = df.index[-1].strftime("%Y-%m-%d")
    close_val = float(df["Close"].iloc[-1])
    explanations: dict[str, dict] = {"as_of_date": latest_date}

    # 1. SMA 20 & SMA 50
    if readiness.get("sma_20") and readiness.get("sma_50") and "SMA_20" in df.columns and "SMA_50" in df.columns:
        sma20 = df["SMA_20"].dropna()
        sma50 = df["SMA_50"].dropna()
        if not sma20.empty and not sma50.empty:
            v20 = float(sma20.iloc[-1])
            v50 = float(sma50.iloc[-1])
            diff_pct = ((v20 - v50) / v50) * 100.0 if v50 != 0 else 0.0
            if diff_pct > 1.0:
                interp = (
                    f"The 20-day average ({v20:,.2f}) is above the 50-day average ({v50:,.2f}) by {diff_pct:.2f}%. "
                    "This suggests recent prices have been trending higher than the medium-term average, though trends can change."
                )
            elif diff_pct < -1.0:
                interp = (
                    f"The 20-day average ({v20:,.2f}) is below the 50-day average ({v50:,.2f}) by {abs(diff_pct):.2f}%. "
                    "This suggests recent prices have been trending lower than the medium-term average, though trends can reverse."
                )
            else:
                interp = (
                    f"The 20-day average ({v20:,.2f}) and 50-day average ({v50:,.2f}) are very close ({diff_pct:+.2f}%). "
                    "This suggests sideways movement or similar short- and medium-term average prices."
                )
            explanations["sma"] = {
                "available": True,
                "what_it_means": (
                    "Simple Moving Average (SMA) smooths out daily noise by showing the average closing price "
                    "over the last 20 trading sessions (short-term) and 50 trading sessions (medium-term)."
                ),
                "result": f"As of {latest_date}: Close = {close_val:,.2f} | SMA 20 = {v20:,.2f} | SMA 50 = {v50:,.2f}",
                "plain_english": interp,
                "sma20": v20,
                "sma50": v50,
            }
    elif readiness.get("sma_20") and "SMA_20" in df.columns and not df["SMA_20"].dropna().empty:
        v20 = float(df["SMA_20"].dropna().iloc[-1])
        pos = "above" if close_val > v20 else "below"
        explanations["sma"] = {
            "available": True,
            "what_it_means": (
                "Simple Moving Average (SMA) shows the average closing price over a set number of trading days."
            ),
            "result": f"As of {latest_date}: Close = {close_val:,.2f} | SMA 20 = {v20:,.2f} (SMA 50 unavailable: <50 days)",
            "plain_english": (
                f"The current close ({close_val:,.2f}) is {pos} the 20-day average ({v20:,.2f}). "
                "At least 50 trading days are required to also compute SMA 50."
            ),
            "sma20": v20,
            "sma50": None,
        }
    else:
        explanations["sma"] = {
            "available": False,
            "what_it_means": "Simple Moving Average (SMA) measures average prices over 20 and 50 trading sessions.",
            "result": "Insufficient historical data",
            "plain_english": "At least 20 trading days are required for SMA 20 and 50 trading days for SMA 50.",
        }

    # 2. RSI (14)
    if readiness.get("rsi_14") and "RSI" in df.columns and not df["RSI"].dropna().empty:
        rsi_val = float(df["RSI"].dropna().iloc[-1])
        if rsi_val >= 70:
            rsi_interp = (
                f"RSI is {rsi_val:.1f} (70 or above), which is conventionally called 'overbought'. "
                "This means recent price gains have been unusually strong compared with losses; "
                "it does NOT guarantee that the price will fall."
            )
        elif rsi_val <= 30:
            rsi_interp = (
                f"RSI is {rsi_val:.1f} (30 or below), which is conventionally called 'oversold'. "
                "This means recent price declines have been unusually strong compared with gains; "
                "it does NOT guarantee that the price will bounce back."
            )
        else:
            rsi_interp = (
                f"RSI is {rsi_val:.1f}, which sits inside the conventional neutral zone (30 to 70). "
                "Recent upward and downward movements are relatively balanced."
            )
        explanations["rsi"] = {
            "available": True,
            "value": rsi_val,
            "what_it_means": (
                "Relative Strength Index (RSI, 0 to 100) measures the speed and strength of recent price gains "
                "versus recent price losses over 14 trading days."
            ),
            "result": f"As of {latest_date}: RSI (14) = {rsi_val:.2f}",
            "plain_english": rsi_interp,
        }
    else:
        explanations["rsi"] = {
            "available": False,
            "what_it_means": "RSI measures the strength of recent price movements on a 0–100 scale.",
            "result": "Insufficient historical data",
            "plain_english": "At least 15 trading days of data are required to compute 14-day RSI.",
        }

    # 3. MACD
    if readiness.get("macd") and all(c in df.columns for c in ("MACD", "MACD_Signal", "MACD_Hist")):
        macd_val = float(df["MACD"].iloc[-1])
        sig_val = float(df["MACD_Signal"].iloc[-1])
        hist_val = float(df["MACD_Hist"].iloc[-1])
        prev_hist = float(df["MACD_Hist"].iloc[-2]) if len(df) >= 2 else hist_val

        if macd_val > sig_val:
            trend_part = "The MACD line is above the Signal line, indicating positive short-term momentum."
        elif macd_val < sig_val:
            trend_part = "The MACD line is below the Signal line, indicating softer or negative short-term momentum."
        else:
            trend_part = "The MACD line and Signal line are nearly equal."

        if abs(hist_val) > abs(prev_hist):
            mom_part = "The gap (histogram) widened slightly, showing strengthening momentum—not a guarantee of future price direction."
        else:
            mom_part = "The gap (histogram) narrowed slightly, showing momentum may be cooling—not a guarantee of future price direction."

        explanations["macd"] = {
            "available": True,
            "macd": macd_val,
            "signal": sig_val,
            "hist": hist_val,
            "what_it_means": (
                "MACD compares a fast (12-day) and slow (26-day) exponential moving average, along with a 9-day Signal line "
                "and Histogram, to track shifts in momentum."
            ),
            "result": f"As of {latest_date}: MACD = {macd_val:.3f} | Signal = {sig_val:.3f} | Histogram = {hist_val:+.3f}",
            "plain_english": f"{trend_part} {mom_part}",
        }
    else:
        explanations["macd"] = {
            "available": False,
            "what_it_means": "MACD tracks shifts in price momentum using fast and slow moving averages.",
            "result": "Insufficient historical data",
            "plain_english": "At least 26 trading days of data are required to compute MACD.",
        }

    return explanations


def _find_statement_row(df: pd.DataFrame, candidates: list[str]) -> pd.Series | None:
    """Finds the first matching line-item row in a yfinance financial statement."""
    if df is None or df.empty:
        return None
    lower_map = {str(idx).strip().lower(): idx for idx in df.index}
    for name in candidates:
        key = name.lower()
        if key in lower_map:
            return df.loc[lower_map[key]]
    return None


def analyze_financial_statements(
    income_df: pd.DataFrame,
    balance_df: pd.DataFrame,
    currency: str | None = None,
    is_quarterly: bool = False,
    cashflow_df: pd.DataFrame | None = None,
) -> dict:
    """Parses financial statements chronologically and generates beginner-friendly commentary."""
    if income_df is None or income_df.empty:
        return {"available": False, "table": pd.DataFrame(), "observations": []}

    # Order reporting columns chronologically (oldest -> newest)
    try:
        sorted_cols = sorted(income_df.columns, key=lambda c: pd.Timestamp(c))
    except Exception:
        sorted_cols = list(income_df.columns)

    rev_series = _find_statement_row(income_df, ["Total Revenue", "Operating Revenue", "Revenue"])
    op_series = _find_statement_row(
        income_df, ["Operating Income", "Total Operating Income As Reported", "EBIT"]
    )
    net_series = _find_statement_row(
        income_df,
        ["Net Income", "Net Income Common Stockholders", "Net Income Including Noncontrolling Interests"],
    )
    debt_series = _find_statement_row(balance_df, ["Total Debt"])
    if debt_series is None and balance_df is not None and not balance_df.empty:
        lt_debt = _find_statement_row(balance_df, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"])
        st_debt = _find_statement_row(balance_df, ["Current Debt", "Current Debt And Capital Lease Obligation"])
        if lt_debt is not None or st_debt is not None:
            debt_series = pd.Series(index=balance_df.columns, dtype=float)
            for col in balance_df.columns:
                lt_v = lt_debt.get(col) if lt_debt is not None else np.nan
                st_v = st_debt.get(col) if st_debt is not None else np.nan
                if pd.notna(lt_v) or pd.notna(st_v):
                    debt_series[col] = (0.0 if pd.isna(lt_v) else float(lt_v)) + (0.0 if pd.isna(st_v) else float(st_v))

    assets_series = _find_statement_row(balance_df, ["Total Assets"])

    # Cash flow statement lookups (never substitute 0 for missing values)
    fcf_series = _find_statement_row(cashflow_df, ["Free Cash Flow"])
    ocf_series = _find_statement_row(
        cashflow_df, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]
    )
    capex_series = _find_statement_row(cashflow_df, ["Capital Expenditure"])

    def _lookup_by_period(series: pd.Series | None, target_col) -> float | None:
        if series is None:
            return None
        if target_col in series.index and pd.notna(series[target_col]):
            return float(series[target_col])
        # Fall back to matching YYYY-MM-DD in case timestamps differ slightly between statements
        try:
            target_str = pd.Timestamp(target_col).strftime("%Y-%m-%d")
        except Exception:
            return None
        for idx_val in series.index:
            try:
                if pd.Timestamp(idx_val).strftime("%Y-%m-%d") == target_str and pd.notna(series[idx_val]):
                    return float(series[idx_val])
            except Exception:
                continue
        return None

    records = []
    prev_rev = None
    prev_net = None

    for col in sorted_cols:
        try:
            period_label = pd.Timestamp(col).strftime("%Y-%m-%d")
        except Exception:
            period_label = str(col)

        rev = _lookup_by_period(rev_series, col)
        op_inc = _lookup_by_period(op_series, col)
        net = _lookup_by_period(net_series, col)

        debt = _lookup_by_period(debt_series, col) if (balance_df is not None and not balance_df.empty) else None
        assets = _lookup_by_period(assets_series, col) if (balance_df is not None and not balance_df.empty) else None

        fcf = _lookup_by_period(fcf_series, col)
        if fcf is None and cashflow_df is not None and not cashflow_df.empty:
            ocf = _lookup_by_period(ocf_series, col)
            capex = _lookup_by_period(capex_series, col)
            if ocf is not None and capex is not None:
                # yfinance reports CapEx as negative; handle positive convention defensively
                fcf = ocf + capex if capex <= 0 else ocf - capex

        margin = round((net / rev) * 100.0, 2) if (rev is not None and rev > 0 and net is not None) else None
        op_margin = round((op_inc / rev) * 100.0, 2) if (rev is not None and rev > 0 and op_inc is not None) else None
        debt_to_assets = (
            round((debt / assets) * 100.0, 2) if (debt is not None and assets is not None and assets > 0) else None
        )
        fcf_margin = round((fcf / rev) * 100.0, 2) if (rev is not None and rev > 0 and fcf is not None) else None
        rev_growth = (
            round(((rev - prev_rev) / abs(prev_rev)) * 100.0, 2)
            if (rev is not None and prev_rev is not None and prev_rev > 0)
            else None
        )
        profit_growth = (
            round(((net - prev_net) / prev_net) * 100.0, 2)
            if (net is not None and prev_net is not None and prev_net > 0)
            else None
        )

        records.append(
            {
                "Period Ending": period_label,
                "Revenue": rev,
                "Operating Income": op_inc,
                "Net Profit / Loss": net,
                "Total Debt": debt,
                "Total Assets": assets,
                "Free Cash Flow": fcf,
                "Profit Margin (%)": margin,
                "Operating Margin (%)": op_margin,
                "Debt-to-Assets (%)": debt_to_assets,
                "Free Cash Flow Margin (%)": fcf_margin,
                "Revenue Growth (%)": rev_growth,
                "Profit Growth (%)": profit_growth,
            }
        )

        if rev is not None:
            prev_rev = rev
        if net is not None:
            prev_net = net

    table = pd.DataFrame(records)
    if table.empty:
        return {"available": False, "table": table, "observations": []}

    latest = table.iloc[-1]
    prev = table.iloc[-2] if len(table) >= 2 else None
    period_word = "quarter" if is_quarterly else "financial year"
    observations = []

    if pd.notna(latest["Revenue"]):
        rev_text = f"In the latest {period_word} (ending {latest['Period Ending']}), revenue was {format_large_number(latest['Revenue'], currency)}."
        if pd.notna(latest["Revenue Growth (%)"]):
            g = latest["Revenue Growth (%)"]
            direction = "grew" if g > 0 else ("declined" if g < 0 else "remained flat")
            rev_text += f" Revenue {direction} by {abs(g):.2f}% compared with the prior comparable {period_word}."
        observations.append(rev_text)

    if pd.notna(latest["Net Profit / Loss"]):
        net_val = float(latest["Net Profit / Loss"])
        if net_val > 0:
            net_text = f"The company was profitable with a net profit of {format_large_number(net_val, currency)}."
        elif net_val < 0:
            net_text = f"The company reported a net loss of {format_large_number(abs(net_val), currency)}."
        else:
            net_text = "The company broke even with zero net profit."

        if prev is not None and pd.notna(prev["Net Profit / Loss"]):
            prev_net_val = float(prev["Net Profit / Loss"])
            if pd.notna(latest["Profit Growth (%)"]):
                pg = latest["Profit Growth (%)"]
                p_dir = "increased" if pg > 0 else ("decreased" if pg < 0 else "stayed flat")
                net_text += f" Profit {p_dir} by {abs(pg):.2f}% versus the prior {period_word}."
            elif prev_net_val <= 0 and net_val > 0:
                net_text += f" It swung from a prior-period loss ({format_large_number(prev_net_val, currency)}) to a profit."
            elif prev_net_val < 0 and net_val < 0:
                if abs(net_val) < abs(prev_net_val):
                    net_text += " The loss narrowed compared with the previous period."
                else:
                    net_text += " The loss widened compared with the previous period."
        observations.append(net_text)

    if pd.notna(latest["Profit Margin (%)"]):
        m_val = float(latest["Profit Margin (%)"])
        m_text = f"Profit margin was {m_val:.2f}% (meaning roughly {m_val:.1f} units of profit per 100 units of revenue)."
        if prev is not None and pd.notna(prev["Profit Margin (%)"]):
            diff_m = m_val - float(prev["Profit Margin (%)"])
            if diff_m > 0.3:
                m_text += f" Margin improved by {diff_m:.2f} percentage points from the prior period."
            elif diff_m < -0.3:
                m_text += f" Margin declined by {abs(diff_m):.2f} percentage points from the prior period."
        observations.append(m_text)

    if pd.notna(latest["Total Debt"]):
        debt_val = float(latest["Total Debt"])
        d_text = f"Total debt stood at {format_large_number(debt_val, currency)}."
        if prev is not None and pd.notna(prev["Total Debt"]):
            prev_d = float(prev["Total Debt"])
            if debt_val > prev_d:
                d_text += " Debt increased compared with the prior period. Having debt is normal for many businesses, especially capital-intensive ones."
            elif debt_val < prev_d:
                d_text += " Debt decreased compared with the prior period."
        observations.append(d_text)

    return {
        "available": True,
        "table": table,
        "latest": latest.to_dict(),
        "observations": observations,
    }


def build_overall_summary(
    overview: dict,
    period_returns_df: pd.DataFrame,
    risk_info: dict,
    indicator_explanations: dict,
    annual_fin: dict,
    news_df: pd.DataFrame,
    rss_available: bool = True,
) -> dict:
    """Synthesizes actual results across all modules into beginner-friendly plain-English takeaways."""
    summary_points: list[str] = []
    positives: list[str] = []
    concerns: list[str] = []
    missing_info: list[str] = []

    currency = overview.get("currency")
    fin_currency = overview.get("financial_currency") or currency
    name = overview.get("name") or overview.get("symbol")

    # 1. Current price movement
    curr_price = overview.get("current_price")
    prev_close = overview.get("previous_close")
    if curr_price is not None and prev_close and prev_close > 0:
        chg_pct = ((curr_price - prev_close) / prev_close) * 100.0
        dir_word = "up" if chg_pct > 0 else ("down" if chg_pct < 0 else "flat")
        summary_points.append(
            f"{name} is trading at {curr_price:,.2f}"
            + (f" {currency}" if currency else "")
            + f", {dir_word} {abs(chg_pct):.2f}% compared with its previous close."
        )
    else:
        missing_info.append("Live/latest session quote change could not be retrieved.")

    # 2. Historical stock returns
    if period_returns_df is not None and not period_returns_df.empty:
        one_yr = period_returns_df[period_returns_df["Period"] == "1 Year"]
        if not one_yr.empty and pd.notna(one_yr["Return (%)"].iloc[0]):
            r1y = float(one_yr["Return (%)"].iloc[0])
            summary_points.append(f"Over the past 1 year, the stock returned {r1y:+.2f}% (dividend-adjusted).")
            if r1y > 10:
                positives.append(f"Strong 1-year stock gain of {r1y:+.2f}%.")
            elif r1y < -10:
                concerns.append(f"The stock has declined {r1y:.2f}% over the past 1 year.")
        else:
            missing_info.append("Full 1-year return history is unavailable (likely newly listed or limited history).")

    # 3. Technical indicator observations
    sma_info = indicator_explanations.get("sma", {})
    if sma_info.get("available") and sma_info.get("sma50") is not None:
        if sma_info["sma20"] > sma_info["sma50"]:
            summary_points.append("Short-term average price (SMA 20) sits above the medium-term average (SMA 50), pointing to a recent upward trend.")
        else:
            summary_points.append("Short-term average price (SMA 20) sits below the medium-term average (SMA 50), pointing to a softer recent trend.")
    else:
        missing_info.append("Full SMA 20/50 trend comparison requires at least 50 trading days.")

    rsi_info = indicator_explanations.get("rsi", {})
    if rsi_info.get("available"):
        rsi_v = rsi_info["value"]
        if rsi_v >= 70:
            concerns.append(f"RSI is elevated at {rsi_v:.1f} (overbought range), reflecting rapid recent gains.")
        elif rsi_v <= 30:
            concerns.append(f"RSI is low at {rsi_v:.1f} (oversold range), reflecting heavy recent selling pressure.")

    # 4. Financial health
    if annual_fin.get("available"):
        latest = annual_fin["latest"]
        rev_g = latest.get("Revenue Growth (%)")
        net_val = latest.get("Net Profit / Loss")
        margin = latest.get("Profit Margin (%)")
        debt_val = latest.get("Total Debt")

        if net_val is not None and pd.notna(net_val):
            if net_val > 0:
                positives.append(f"Profitable in its latest annual period ({format_large_number(net_val, fin_currency)} net profit).")
            else:
                concerns.append(f"Reported an annual net loss ({format_large_number(abs(net_val), fin_currency)}) in the latest fiscal year.")
        if rev_g is not None and pd.notna(rev_g):
            if rev_g > 0:
                positives.append(f"Annual revenue grew {rev_g:+.2f}% year-over-year.")
            elif rev_g < 0:
                concerns.append(f"Annual revenue declined {rev_g:.2f}% year-over-year.")
        if margin is not None and pd.notna(margin):
            summary_points.append(f"Latest annual profit margin is {margin:.2f}%.")
        if debt_val is not None and pd.notna(debt_val):
            summary_points.append(f"Latest reported total debt is {format_large_number(debt_val, fin_currency)}.")
    else:
        missing_info.append("Annual financial statements were unavailable from Yahoo Finance for this stock.")

    # 5. Historical risk
    if risk_info.get("available"):
        dd = abs(risk_info["max_drawdown_pct"])
        vol = risk_info["daily_volatility_pct"]
        summary_points.append(f"Typical daily fluctuation is ±{vol:.2f}%, with a maximum historical drop of {dd:.2f}% from peak in the analyzed period.")
        if dd >= 35:
            concerns.append(f"Experienced a large peak-to-trough decline of {dd:.2f}% in the analyzed period.")
    else:
        missing_info.append("Not enough price history to measure volatility and drawdown risk.")

    # 6. News & evidence verification
    if news_df is not None and not news_df.empty:
        total_n = len(news_df)
        pos_n = int((news_df["Sentiment"] == "Positive").sum())
        neg_n = int((news_df["Sentiment"] == "Negative").sum())
        verified_n = int(
            news_df["EvidenceStatus"]
            .isin(["Official confirmation found", "Supported by multiple independent sources"])
            .sum()
        )
        summary_points.append(
            f"Across {total_n} recent news article(s), {pos_n} lean positive and {neg_n} lean negative; "
            f"{verified_n} have official or multi-source supporting evidence."
        )
        if verified_n > 0:
            positives.append(f"{verified_n} recent news report(s) have official or independent corroborating links.")
        if not rss_available:
            missing_info.append("External news corroboration feed could not be reached during this session.")
    else:
        missing_info.append("No recent news articles were available for sentiment or evidence checking.")

    return {
        "summary_points": summary_points,
        "positives": positives,
        "concerns": concerns,
        "missing_info": missing_info,
    }


def compute_normalized_comparison(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    period_key: str,
    starting_investment: float | None = None,
) -> dict:
    """Aligns two price histories on overlapping dates and computes normalized (base 100) performance."""
    sliced_a = filter_history_by_period(df_a, period_key)
    sliced_b = filter_history_by_period(df_b, period_key)
    if sliced_a.empty or sliced_b.empty:
        return {"available": False, "reason": "Insufficient overlapping price history for one or both stocks."}

    close_a = pd.to_numeric(sliced_a["Close"], errors="coerce").dropna()
    close_b = pd.to_numeric(sliced_b["Close"], errors="coerce").dropna()

    common_idx = close_a.index.intersection(close_b.index)
    if len(common_idx) < 2:
        # Try aligning by calendar date (in case exchanges have slightly different timestamps)
        s_a = close_a.copy()
        s_b = close_b.copy()
        s_a.index = s_a.index.normalize()
        s_b.index = s_b.index.normalize()
        s_a = s_a[~s_a.index.duplicated(keep="last")]
        s_b = s_b[~s_b.index.duplicated(keep="last")]
        merged = pd.concat([s_a.rename("A"), s_b.rename("B")], axis=1).dropna()
    else:
        merged = pd.concat([close_a.loc[common_idx].rename("A"), close_b.loc[common_idx].rename("B")], axis=1).dropna()

    if len(merged) < 2 or merged["A"].iloc[0] <= 0 or merged["B"].iloc[0] <= 0:
        return {"available": False, "reason": "Fewer than 2 comparable overlapping trading days in this period."}

    norm_df = pd.DataFrame(index=merged.index)
    norm_df["A"] = (merged["A"] / merged["A"].iloc[0]) * 100.0
    norm_df["B"] = (merged["B"] / merged["B"].iloc[0]) * 100.0

    ret_a = round(((merged["A"].iloc[-1] - merged["A"].iloc[0]) / merged["A"].iloc[0]) * 100.0, 2)
    ret_b = round(((merged["B"].iloc[-1] - merged["B"].iloc[0]) / merged["B"].iloc[0]) * 100.0, 2)

    risk_a = calculate_basic_risk(pd.DataFrame({"Close": merged["A"]}))
    risk_b = calculate_basic_risk(pd.DataFrame({"Close": merged["B"]}))

    hypothetical = None
    if starting_investment and starting_investment > 0:
        hypothetical = {
            "start": float(starting_investment),
            "end_a": round(float(starting_investment) * (1.0 + ret_a / 100.0), 2),
            "end_b": round(float(starting_investment) * (1.0 + ret_b / 100.0), 2),
        }

    return {
        "available": True,
        "start_date": merged.index[0].strftime("%Y-%m-%d"),
        "end_date": merged.index[-1].strftime("%Y-%m-%d"),
        "overlapping_days": len(merged),
        "norm_df": norm_df,
        "return_a": ret_a,
        "return_b": ret_b,
        "risk_a": risk_a,
        "risk_b": risk_b,
        "hypothetical": hypothetical,
    }


PEER_KPI_DEFINITIONS = {
    "Revenue Growth (%)": "Percentage change in annual sales compared with the previous fiscal year.",
    "Net Profit Margin (%)": "Share of each 100 currency units of sales kept as final profit after all costs and taxes (Net Income ÷ Revenue × 100).",
    "Operating Profit Margin (%)": "Share of sales left after core operating expenses, before interest and taxes (Operating Income ÷ Revenue × 100).",
    "Debt-to-Assets Ratio (%)": "Proportion of a company's total assets financed by debt (Total Debt ÷ Total Assets × 100). Lower generally indicates less debt reliance.",
    "Free Cash Flow": "Actual cash generated by the business after funding day-to-day operations and capital expenditures (Operating Cash Flow − CapEx).",
    "Free Cash Flow Margin (%)": "Share of sales turned into spendable cash after capital spending (Free Cash Flow ÷ Revenue × 100).",
    "Peer-Group Median": "The middle value across selected companies with available data; less distorted by extreme outliers than a simple average.",
    "Gap vs. Peer Median": "Company KPI minus Peer-Group Median. Positive means above the middle peer (note: for Debt-to-Assets, higher means more debt reliance).",
}


def compute_multi_normalized_comparison(
    dfs_by_symbol: dict[str, pd.DataFrame],
    period_key: str,
    starting_investment: float | None = None,
) -> dict:
    """Aligns 2 to 5 stock histories on common overlapping trading dates first, then slices and indexes to 100."""
    aligned_series: dict[str, pd.Series] = {}
    raw_counts: dict[str, int] = {}
    for sym, df in dfs_by_symbol.items():
        if df is None or df.empty or "Close" not in df.columns:
            continue
        close = pd.to_numeric(df["Close"], errors="coerce").dropna()
        if close.empty:
            continue
        s = close.copy()
        s.index = s.index.normalize()
        s = s[~s.index.duplicated(keep="last")]
        aligned_series[sym] = s
        raw_counts[sym] = len(s)

    if len(aligned_series) < 2:
        return {
            "available": False,
            "reason": "Insufficient overlapping price history for at least two selected companies.",
        }

    # Align on overlapping trading dates BEFORE slicing so all peers share identical start/end dates
    full_merged = pd.concat(aligned_series, axis=1).dropna()
    if full_merged.empty:
        return {
            "available": False,
            "reason": "No common overlapping trading dates across all selected companies.",
        }

    merged = filter_history_by_period(full_merged, period_key)
    if len(merged) < 2 or (merged.iloc[0] <= 0).any():
        return {
            "available": False,
            "reason": "Fewer than 2 comparable overlapping trading days across all selected companies in this period.",
        }

    # Count unmatched holiday/calendar days within the selected window
    w_start, w_end = merged.index[0], merged.index[-1]
    window_union = pd.concat(
        {sym: s.loc[(s.index >= w_start) & (s.index <= w_end)] for sym, s in aligned_series.items()},
        axis=1,
    )
    dropped_days = int(len(window_union) - len(merged))

    norm_df = pd.DataFrame(index=merged.index)
    returns: dict[str, float] = {}
    risks: dict[str, dict] = {}
    hypothetical_end: dict[str, float] = {}

    for sym in merged.columns:
        start_px = float(merged[sym].iloc[0])
        end_px = float(merged[sym].iloc[-1])
        norm_df[sym] = (merged[sym] / start_px) * 100.0
        ret = round(((end_px - start_px) / start_px) * 100.0, 2)
        returns[sym] = ret
        risks[sym] = calculate_basic_risk(pd.DataFrame({"Close": merged[sym]}))
        if starting_investment and starting_investment > 0:
            hypothetical_end[sym] = round(float(starting_investment) * (1.0 + ret / 100.0), 2)

    return {
        "available": True,
        "symbols": list(merged.columns),
        "start_date": w_start.strftime("%Y-%m-%d"),
        "end_date": w_end.strftime("%Y-%m-%d"),
        "overlapping_days": len(merged),
        "dropped_unmatched_days": dropped_days,
        "return_basis": "Total Return (dividend- and split-adjusted)",
        "norm_df": norm_df,
        "returns": returns,
        "risks": risks,
        "hypothetical": (
            {"start": float(starting_investment), "end_values": hypothetical_end}
            if starting_investment and starting_investment > 0
            else None
        ),
    }


def _to_valid_float(val) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
        if pd.isna(num) or np.isinf(num):
            return None
        return num
    except (TypeError, ValueError):
        return None


def build_peer_benchmark(peers: list[dict]) -> dict:
    """Builds a peer-group financial benchmark table with medians, gaps, disclosures, and insights.

    Never substitutes zero for missing data. Suppresses cross-currency monetary FCF medians.
    """
    ratio_kpis = [
        ("Revenue Growth (%)", "Revenue Growth (%)", "pct", True),
        ("Net Profit Margin (%)", "Profit Margin (%)", "pct", True),
        ("Operating Profit Margin (%)", "Operating Margin (%)", "pct", True),
        ("Debt-to-Assets Ratio (%)", "Debt-to-Assets (%)", "pct", False),
        ("Free Cash Flow Margin (%)", "Free Cash Flow Margin (%)", "pct", True),
    ]

    fin_currencies = {
        p.get("fin_currency") for p in peers if p.get("fin_currency")
    }
    same_fin_currency = len(fin_currencies) == 1
    shared_fcf_currency = next(iter(fin_currencies)) if same_fin_currency else None

    industries = {p.get("industry") or "Unknown" for p in peers}
    sectors = {p.get("sector") or "Unknown" for p in peers}
    period_ends = {}

    rows = []
    for p in peers:
        sym = p["symbol"]
        latest = p.get("annual_fin", {}).get("latest") or {}
        period_ends[sym] = latest.get("Period Ending")
        rows.append(
            {
                "symbol": sym,
                "name": p.get("name") or sym,
                "fin_currency": p.get("fin_currency"),
                "Period Ending": latest.get("Period Ending"),
                "Revenue": _to_valid_float(latest.get("Revenue")),
                "Net Profit / Loss": _to_valid_float(latest.get("Net Profit / Loss")),
                "Total Debt": _to_valid_float(latest.get("Total Debt")),
                "Total Assets": _to_valid_float(latest.get("Total Assets")),
                "Revenue Growth (%)": _to_valid_float(latest.get("Revenue Growth (%)")),
                "Net Profit Margin (%)": _to_valid_float(latest.get("Profit Margin (%)")),
                "Operating Profit Margin (%)": _to_valid_float(latest.get("Operating Margin (%)")),
                "Debt-to-Assets Ratio (%)": _to_valid_float(latest.get("Debt-to-Assets (%)")),
                "Free Cash Flow": _to_valid_float(latest.get("Free Cash Flow")),
                "Free Cash Flow Margin (%)": _to_valid_float(latest.get("Free Cash Flow Margin (%)")),
            }
        )

    kpi_df = pd.DataFrame(rows).set_index("symbol")

    medians: dict[str, float | None] = {}
    kpi_counts: dict[str, int] = {}
    for kpi_name, _, _, _ in ratio_kpis:
        series = pd.to_numeric(kpi_df[kpi_name], errors="coerce").dropna()
        kpi_counts[kpi_name] = int(len(series))
        medians[kpi_name] = round(float(series.median()), 2) if len(series) >= 2 else None

    fcf_series = pd.to_numeric(kpi_df["Free Cash Flow"], errors="coerce").dropna()
    kpi_counts["Free Cash Flow"] = int(len(fcf_series))
    if same_fin_currency and len(fcf_series) >= 2:
        medians["Free Cash Flow"] = round(float(fcf_series.median()), 2)
    else:
        medians["Free Cash Flow"] = None

    # Build display KPI table + gap table (percentage points for ratios; currency for FCF)
    kpi_table = []
    gap_table = []
    gap_chart_data: dict[str, list[float | None]] = {p["symbol"]: [] for p in peers}
    gap_chart_labels = [k for k, _, _, _ in ratio_kpis]

    for kpi_name, _, _, higher_is_better in ratio_kpis:
        med = medians[kpi_name]
        row_disp: dict[str, str] = {"KPI": kpi_name}
        row_gap: dict[str, str] = {"KPI": kpi_name}
        for p in peers:
            sym = p["symbol"]
            val = _to_valid_float(kpi_df.loc[sym, kpi_name])
            row_disp[sym] = f"{val:+.2f}%" if (val is not None and kpi_name == "Revenue Growth (%)") else (f"{val:.2f}%" if val is not None else "Unavailable")
            if val is not None and med is not None:
                gap = round(val - med, 2)
                row_gap[sym] = f"{gap:+.2f} pp"
                gap_chart_data[sym].append(gap)
            else:
                row_gap[sym] = "Unavailable"
                gap_chart_data[sym].append(None)
        row_disp["Peer Median"] = (
            f"{med:+.2f}%" if (med is not None and kpi_name == "Revenue Growth (%)") else (f"{med:.2f}%" if med is not None else "N/A (<2 peers)")
        )
        row_gap["Higher Better"] = "Yes" if higher_is_better else "Lower debt"
        kpi_table.append(row_disp)
        gap_table.append(row_gap)

    # Free Cash Flow row (monetary — respects currency homogeneity)
    fcf_med = medians["Free Cash Flow"]
    fcf_disp: dict[str, str] = {"KPI": "Free Cash Flow (annual)"}
    fcf_gap_row: dict[str, str] = {"KPI": "Free Cash Flow (annual)"}
    for p in peers:
        sym = p["symbol"]
        val = _to_valid_float(kpi_df.loc[sym, "Free Cash Flow"])
        fc = p.get("fin_currency")
        fcf_disp[sym] = format_large_number(val, fc) if val is not None else "Unavailable"
        if val is not None and fcf_med is not None and shared_fcf_currency:
            gap = val - fcf_med
            sign = "+" if gap > 0 else ("-" if gap < 0 else "")
            fcf_gap_row[sym] = f"{sign}{format_large_number(abs(gap), shared_fcf_currency)}"
        else:
            fcf_gap_row[sym] = "Mixed currency" if not same_fin_currency else "Unavailable"
    fcf_disp["Peer Median"] = (
        format_large_number(fcf_med, shared_fcf_currency)
        if fcf_med is not None
        else ("Mixed currencies" if not same_fin_currency else "N/A (<2 peers)")
    )
    fcf_gap_row["Higher Better"] = "Yes"
    kpi_table.append(fcf_disp)
    gap_table.append(fcf_gap_row)

    # Data quality & comparability disclosures
    disclosures: list[str] = []
    if len(industries) > 1:
        ind_list = ", ".join(f"{p['symbol']}: {p.get('industry') or 'Unknown'}" for p in peers)
        disclosures.append(
            f"Mixed Industries: Selected companies operate in different industries ({ind_list}). "
            "Benchmarks are most reliable when comparing businesses with similar models and cost structures."
        )
    if len(sectors) > 1 and len(industries) <= 1:
        disclosures.append("Selected companies span multiple sectors; interpret margin and debt differences with care.")
    if not same_fin_currency and len(fin_currencies) > 1:
        cur_list = ", ".join(f"{p['symbol']}: {p.get('fin_currency') or 'Unknown'}" for p in peers)
        disclosures.append(
            f"Mixed Reporting Currencies ({cur_list}): Monetary figures such as Revenue and Free Cash Flow are NOT converted across currencies. "
            "Focus on ratio/margin KPIs (%, pp) and peer-median gaps rather than raw currency totals."
        )
    valid_months = {str(v)[:7] for v in period_ends.values() if v}
    if len(valid_months) > 1:
        pe_list = ", ".join(f"{sym}: {pe or 'Unavailable'}" for sym, pe in period_ends.items())
        disclosures.append(
            f"Different Fiscal Year-Ends ({pe_list}): Annual statements cover slightly different 12-month windows."
        )

    missing_items = []
    for p in peers:
        sym = p["symbol"]
        absent = [
            col for col in ("Revenue Growth (%)", "Net Profit Margin (%)", "Operating Profit Margin (%)", "Debt-to-Assets Ratio (%)", "Free Cash Flow")
            if _to_valid_float(kpi_df.loc[sym, col]) is None
        ]
        if absent:
            missing_items.append(f"{sym} missing {', '.join(absent)}")
    if missing_items:
        disclosures.append(
            "Unavailable Data (kept blank, never replaced with 0): " + "; ".join(missing_items) + "."
        )

    # Rule-based Strengths, Weaknesses / Watchouts & Unusual Trends
    strengths: list[str] = []
    weaknesses: list[str] = []
    trends: list[str] = []
    insights: list[str] = []

    for kpi_name, _, _, higher_is_better in ratio_kpis:
        med = medians[kpi_name]
        if med is None:
            continue
        series = pd.to_numeric(kpi_df[kpi_name], errors="coerce").dropna()
        if len(series) < 2:
            continue
        best_sym = series.idxmax() if higher_is_better else series.idxmin()
        worst_sym = series.idxmin() if higher_is_better else series.idxmax()
        best_val = float(series.loc[best_sym])
        worst_val = float(series.loc[worst_sym])
        best_gap = best_val - med
        worst_gap = worst_val - med

        if abs(best_gap) >= 1.5:
            direction_word = "above" if best_gap > 0 else "below"
            strengths.append(
                f"{best_sym} leads on {kpi_name} at {best_val:.2f}% ({abs(best_gap):.2f} pp {direction_word} the peer median of {med:.2f}%)."
            )
        if abs(worst_gap) >= 1.5:
            direction_word = "below" if worst_gap < 0 else "above"
            label_word = "trails" if higher_is_better else "carries higher debt reliance on"
            weaknesses.append(
                f"{worst_sym} {label_word} {kpi_name} at {worst_val:.2f}% ({abs(worst_gap):.2f} pp {direction_word} the peer median of {med:.2f}%)."
            )

    # Cross-metric business insights & unusual historical trends
    for p in peers:
        sym = p["symbol"]
        name = p.get("name") or sym
        rg = _to_valid_float(kpi_df.loc[sym, "Revenue Growth (%)"])
        npm = _to_valid_float(kpi_df.loc[sym, "Net Profit Margin (%)"])
        opm = _to_valid_float(kpi_df.loc[sym, "Operating Profit Margin (%)"])
        net_val = _to_valid_float(kpi_df.loc[sym, "Net Profit / Loss"])
        fcf_val = _to_valid_float(kpi_df.loc[sym, "Free Cash Flow"])
        dta = _to_valid_float(kpi_df.loc[sym, "Debt-to-Assets Ratio (%)"])
        dta_med = medians.get("Debt-to-Assets Ratio (%)")

        # High revenue growth but weak/negative profitability
        if rg is not None and rg >= 10.0 and npm is not None and npm < 5.0:
            insights.append(
                f"Higher revenue does not always mean better profitability: {name} ({sym}) grew revenue by {rg:+.2f}%, "
                f"yet its net profit margin was only {npm:.2f}%. Fast sales growth can be offset by high costs, expansion spending, or thin pricing."
            )
        elif rg is not None and rg < 0 and npm is not None and npm >= 10.0:
            insights.append(
                f"{name} ({sym}) experienced a revenue dip ({rg:+.2f}%) but still maintained a healthy net profit margin of {npm:.2f}%, "
                "suggesting disciplined cost control or pricing power."
            )

        # Operating vs net margin gap (non-operating costs/taxes/interest impact)
        if opm is not None and npm is not None and (opm - npm) >= 8.0:
            trends.append(
                f"{sym}: Operating margin ({opm:.2f}%) is {(opm - npm):.2f} pp higher than net margin ({npm:.2f}%), "
                "indicating significant interest, tax, or non-operating expenses below the operating line."
            )

        # Accounting profit vs real cash flow
        if net_val is not None and fcf_val is not None:
            if net_val > 0 and fcf_val < 0:
                weaknesses.append(
                    f"{sym} reported a net profit ({format_large_number(net_val, p.get('fin_currency'))}) but negative Free Cash Flow "
                    f"({format_large_number(fcf_val, p.get('fin_currency'))})."
                )
                insights.append(
                    f"Why cash flow matters: {name} ({sym}) looks profitable on paper, but Free Cash Flow was negative. "
                    "Businesses rely on actual cash to fund equipment, repay debt, and weather downturns without raising extra money."
                )
            elif net_val > 0 and fcf_val > net_val * 1.15:
                strengths.append(
                    f"{sym} generated more Free Cash Flow ({format_large_number(fcf_val, p.get('fin_currency'))}) than accounting net profit, "
                    "showing strong cash conversion."
                )

        # Debt trend check from multi-year table
        tbl = p.get("annual_fin", {}).get("table")
        if isinstance(tbl, pd.DataFrame) and len(tbl) >= 2:
            curr_d = _to_valid_float(tbl["Total Debt"].iloc[-1]) if "Total Debt" in tbl.columns else None
            prev_d = _to_valid_float(tbl["Total Debt"].iloc[-2]) if "Total Debt" in tbl.columns else None
            if curr_d is not None and prev_d is not None and prev_d > 0:
                d_chg = ((curr_d - prev_d) / prev_d) * 100.0
                if d_chg >= 20.0:
                    trends.append(
                        f"{sym}: Total debt rose {d_chg:+.1f}% year-over-year (from {format_large_number(prev_d, p.get('fin_currency'))} "
                        f"to {format_large_number(curr_d, p.get('fin_currency'))})."
                    )
                    insights.append(
                        f"Why rising debt needs context: {name} ({sym}) increased total debt by {d_chg:+.1f}% YoY. "
                        "Debt can fund productive expansion, but higher borrowing also raises interest obligations—especially if cash flow slows."
                    )

            curr_m = _to_valid_float(tbl["Profit Margin (%)"].iloc[-1]) if "Profit Margin (%)" in tbl.columns else None
            prev_m = _to_valid_float(tbl["Profit Margin (%)"].iloc[-2]) if "Profit Margin (%)" in tbl.columns else None
            if curr_m is not None and prev_m is not None and abs(curr_m - prev_m) >= 5.0:
                verb = "expanded" if curr_m > prev_m else "contracted"
                trends.append(
                    f"{sym}: Net profit margin {verb} by {abs(curr_m - prev_m):.2f} pp YoY (from {prev_m:.2f}% to {curr_m:.2f}%)."
                )

        if dta is not None and dta_med is not None and (dta - dta_med) >= 15.0:
            insights.append(
                f"{name} ({sym}) finances {dta:.1f}% of its assets with debt, well above the peer median ({dta_med:.1f}%). "
                "Higher debt-to-assets does not automatically mean danger, though it makes earnings more sensitive to interest rates."
            )

    # Fallback general beginner guidance when no dramatic anomalies fire
    if not insights:
        insights.append(
            "Compare companies using margins and ratios rather than raw revenue alone: a smaller business with higher Operating Margin "
            "and positive Free Cash Flow Margin can be more financially resilient than a larger peer with thin margins."
        )
    insights.append(
        "Reminder: Financial ratios describe past reported performance across the latest fiscal year and are educational comparisons—not buy or sell recommendations."
    )

    return {
        "peer_count": len(peers),
        "same_industry": len(industries) == 1,
        "same_currency": same_fin_currency,
        "shared_fcf_currency": shared_fcf_currency,
        "kpi_table": kpi_table,
        "gap_table": gap_table,
        "gap_chart": {
            "labels": gap_chart_labels,
            "series": gap_chart_data,
        },
        "medians": medians,
        "kpi_counts": kpi_counts,
        "disclosures": disclosures,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "trends": trends,
        "insights": insights,
        "kpi_definitions": PEER_KPI_DEFINITIONS,
    }


RISK_BENCHMARK_DEFINITIONS = {
    "Cumulative Historical Return": "Total percentage change from the start of the selected period to the end: (End Price ÷ Start Price − 1) × 100.",
    "Benchmark Return": "Cumulative percentage return of the chosen market index (e.g., S&P 500 or NIFTY 50) over the exact same trading dates.",
    "Excess Return": "Stock Cumulative Return minus Benchmark Return (in percentage points). Positive means the stock beat the benchmark; negative means it lagged.",
    "Annualized Volatility": "Standard deviation of daily returns scaled to a 252-trading-day year. Higher volatility means larger typical price swings up and down.",
    "Maximum Drawdown": "Steepest percentage fall from a historical peak to a subsequent lowest point (trough) during the selected window.",
    "Recovery Duration": "How long it took for the stock price to climb back to its previous peak after hitting the maximum drawdown trough (marked unrecovered if still below peak).",
    "Rolling Historical Return": "A moving window return (such as 63 trading days ≈ 3 months or 252 days ≈ 1 year) showing how consistently a stock gained or lagged across shifting start dates.",
    "Outperformance / Underperformance": "Sub-periods (calendar years or quarters) where the stock returned more than, less than, or roughly the same as the market benchmark.",
}


BENCHMARK_CATALOG = [
    {"symbol": "^SP500TR", "name": "S&P 500 Total Return", "currency": "USD", "return_basis": "total_return"},
    {"symbol": "^XCMP", "name": "NASDAQ Composite Total Return", "currency": "USD", "return_basis": "total_return"},
    {"symbol": "^GSPC", "name": "S&P 500 (Price Only)", "currency": "USD", "return_basis": "price_return"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite (Price Only)", "currency": "USD", "return_basis": "price_return"},
    {"symbol": "^NSEI", "name": "NIFTY 50 (Price Only)", "currency": "INR", "return_basis": "price_return"},
    {"symbol": "^BSESN", "name": "SENSEX (Price Only)", "currency": "INR", "return_basis": "price_return"},
]

BENCHMARK_METADATA = {item["symbol"]: item for item in BENCHMARK_CATALOG}


def suggest_default_benchmark(symbol: str, exchange: str | None = None) -> tuple[str, str]:
    """Selects a regionally appropriate default market index.

    Uses true Total Return indices where freely available on Yahoo Finance (US)
    to match dividend-adjusted stock returns.
    """
    sym = (symbol or "").strip().upper()
    exch = (exchange or "").strip().upper()
    if sym.endswith(".NS") or exch in ("NSI", "NSE"):
        return ("NIFTY 50 (Price Only)", "^NSEI")
    if sym.endswith(".BO") or exch in ("BSE", "BOM"):
        return ("SENSEX (Price Only)", "^BSESN")
    return ("S&P 500 Total Return", "^SP500TR")


def _downsample_positions(
    n: int, max_points: int = 380, must_include: list[int] | None = None
) -> list[int]:
    """Evenly samples indices while preserving endpoints and key inflection indices."""
    if n <= max_points:
        return list(range(n))
    step = (n - 1) / (max_points - 1)
    idxs = {int(round(i * step)) for i in range(max_points)}
    idxs.add(0)
    idxs.add(n - 1)
    if must_include:
        for p in must_include:
            if 0 <= p < n:
                idxs.add(p)
    return sorted(idxs)


def analyze_stock_vs_benchmark(
    stock_df: pd.DataFrame,
    bench_df: pd.DataFrame,
    period_key: str = "1Y",
    bench_name: str = "S&P 500 Total Return",
    bench_symbol: str = "^SP500TR",
    stock_currency: str | None = None,
    stock_symbol: str = "Stock",
    start_date: str | None = None,
    end_date: str | None = None,
    return_basis: str = "total_return",
) -> dict:
    """Computes aligned market-relative returns, volatility, drawdown recovery, rolling returns, and beginner insights.

    Enforces apples-to-apples return definitions:
    - return_basis == 'total_return': stock uses dividend- and split-adjusted prices vs. Total Return index.
    - return_basis == 'price_return': stock uses split-adjusted price-only Close vs. Price Return index.
    Aligns on overlapping trading dates BEFORE slicing by period so both sides share exact start/end dates.
    """
    if stock_df is None or stock_df.empty or "Close" not in stock_df.columns:
        return {"available": False, "reason": f"Historical price data is unavailable for '{stock_symbol}'."}
    if bench_df is None or bench_df.empty or "Close" not in bench_df.columns:
        return {"available": False, "reason": f"Historical price data is unavailable for benchmark '{bench_name} ({bench_symbol})'."}

    s_close = pd.to_numeric(stock_df["Close"], errors="coerce").dropna().copy()
    b_close = pd.to_numeric(bench_df["Close"], errors="coerce").dropna().copy()
    s_close.index = s_close.index.normalize()
    b_close.index = b_close.index.normalize()
    s_close = s_close[~s_close.index.duplicated(keep="last")].sort_index()
    b_close = b_close[~b_close.index.duplicated(keep="last")].sort_index()

    # Inner-join FIRST on overlapping trading dates, THEN slice the requested period
    full_merged = pd.concat([s_close.rename("stock"), b_close.rename("bench")], axis=1).dropna()
    if full_merged.empty:
        return {
            "available": False,
            "reason": "No overlapping trading dates exist between the stock and selected benchmark.",
        }

    if period_key == "CUSTOM" and start_date and end_date:
        mask = (full_merged.index >= pd.Timestamp(start_date)) & (full_merged.index <= pd.Timestamp(end_date))
        merged = full_merged.loc[mask].copy()
    else:
        merged = filter_history_by_period(full_merged, period_key)

    if len(merged) < 2 or merged["stock"].iloc[0] <= 0 or merged["bench"].iloc[0] <= 0:
        return {
            "available": False,
            "reason": "Fewer than 2 overlapping trading dates between the stock and benchmark in this period.",
        }

    s = merged["stock"]
    b = merged["bench"]
    n_days = len(merged)
    start_dt = merged.index[0]
    end_dt = merged.index[-1]

    # Measure unmatched single-side trading days excluded due to exchange holidays/calendars
    s_win_cnt = int(((s_close.index >= start_dt) & (s_close.index <= end_dt)).sum())
    b_win_cnt = int(((b_close.index >= start_dt) & (b_close.index <= end_dt)).sum())
    dropped_stock_days = max(0, s_win_cnt - n_days)
    dropped_bench_days = max(0, b_win_cnt - n_days)

    # Cumulative & Excess returns
    stock_ret = float(((s.iloc[-1] / s.iloc[0]) - 1.0) * 100.0)
    bench_ret = float(((b.iloc[-1] / b.iloc[0]) - 1.0) * 100.0)
    excess_ret = stock_ret - bench_ret

    # Daily & Annualized Volatility (sample std, ddof=1, 252 trading days)
    s_daily = s.pct_change().dropna()
    b_daily = b.pct_change().dropna()
    s_ann_vol = float(s_daily.std() * np.sqrt(252) * 100.0) if len(s_daily) >= 2 else None
    b_ann_vol = float(b_daily.std() * np.sqrt(252) * 100.0) if len(b_daily) >= 2 else None

    # Normalized curves (Base = 100)
    norm_stock = (s / float(s.iloc[0])) * 100.0
    norm_bench = (b / float(b.iloc[0])) * 100.0

    # Maximum Drawdown + Peak, Trough & Recovery Duration
    s_peak = s.cummax()
    s_dd = ((s - s_peak) / s_peak) * 100.0
    b_peak = b.cummax()
    b_dd = ((b - b_peak) / b_peak) * 100.0

    trough_idx_ts = s_dd.idxmin()
    trough_pos = int(merged.index.get_loc(trough_idx_ts))
    max_dd = float(s_dd.loc[trough_idx_ts])
    peak_val_at_trough = float(s_peak.loc[trough_idx_ts])

    # Earliest date achieving that peak value before the trough
    prior_slice = s.iloc[: trough_pos + 1]
    peak_matches = prior_slice[prior_slice >= peak_val_at_trough - 1e-12]
    peak_idx_ts = peak_matches.index[0]
    peak_pos = int(merged.index.get_loc(peak_idx_ts))

    peak_to_trough_cal = int((trough_idx_ts - peak_idx_ts).days)
    peak_to_trough_trading = int(trough_pos - peak_pos)

    recovery_pos = None
    recovery_info: dict = {}
    if max_dd >= -1e-9:
        recovery_info = {
            "recovered": True,
            "has_drawdown": False,
            "recovery_date": None,
            "trough_to_recovery_days": 0,
            "peak_to_recovery_days": 0,
            "trough_to_recovery_trading_days": 0,
            "label": "No decline recorded in window",
        }
    else:
        after_trough = s.iloc[trough_pos + 1 :]
        rec_matches = after_trough[after_trough >= peak_val_at_trough - 1e-12]
        if not rec_matches.empty:
            rec_ts = rec_matches.index[0]
            recovery_pos = int(merged.index.get_loc(rec_ts))
            t_to_r_cal = int((rec_ts - trough_idx_ts).days)
            p_to_r_cal = int((rec_ts - peak_idx_ts).days)
            t_to_r_trading = int(recovery_pos - trough_pos)
            recovery_info = {
                "recovered": True,
                "has_drawdown": True,
                "recovery_date": rec_ts.strftime("%Y-%m-%d"),
                "trough_to_recovery_days": t_to_r_cal,
                "peak_to_recovery_days": p_to_r_cal,
                "trough_to_recovery_trading_days": t_to_r_trading,
                "label": f"{t_to_r_cal} cal. days after trough ({p_to_r_cal} total from peak)",
            }
        else:
            ongoing_peak_days = int((end_dt - peak_idx_ts).days)
            ongoing_trough_days = int((end_dt - trough_idx_ts).days)
            recovery_info = {
                "recovered": False,
                "has_drawdown": True,
                "recovery_date": None,
                "ongoing_days_since_peak": ongoing_peak_days,
                "ongoing_days_since_trough": ongoing_trough_days,
                "label": f"Not yet recovered ({ongoing_peak_days} days since peak)",
            }

    # Downsample chart series cleanly for lean Vercel payloads (preserve key points!)
    must_pts = [peak_pos, trough_pos]
    if recovery_pos is not None:
        must_pts.append(recovery_pos)
    sample_idx = _downsample_positions(n_days, max_points=380, must_include=must_pts)

    series_out = {
        "dates": [merged.index[i].strftime("%Y-%m-%d") for i in sample_idx],
        "norm_stock": [round(float(norm_stock.iloc[i]), 3) for i in sample_idx],
        "norm_bench": [round(float(norm_bench.iloc[i]), 3) for i in sample_idx],
        "drawdown_pct": [round(float(s_dd.iloc[i]), 2) for i in sample_idx],
        "bench_drawdown_pct": [round(float(b_dd.iloc[i]), 2) for i in sample_idx],
    }

    # Rolling historical returns (63d ≈ 3M, 252d ≈ 1Y)
    rolling_out: dict[str, dict] = {}
    for win_days, win_key, win_label in [
        (63, "63d", "3-Month Rolling (63 trading days)"),
        (252, "252d", "1-Year Rolling (252 trading days)"),
    ]:
        if n_days >= win_days + 5:
            rs = (s.pct_change(win_days) * 100.0).dropna()
            rb = (b.pct_change(win_days) * 100.0).dropna()
            rc = pd.concat([rs.rename("s"), rb.rename("b")], axis=1).dropna()
            if len(rc) >= 2:
                rex = rc["s"] - rc["b"]
                out_wins = int((rex > 0).sum())
                tot_wins = int(len(rex))
                r_idx = _downsample_positions(tot_wins, max_points=260)
                rolling_out[win_key] = {
                    "label": win_label,
                    "dates": [rc.index[i].strftime("%Y-%m-%d") for i in r_idx],
                    "stock": [round(float(rc["s"].iloc[i]), 2) for i in r_idx],
                    "benchmark": [round(float(rc["b"].iloc[i]), 2) for i in r_idx],
                    "excess": [round(float(rex.iloc[i]), 2) for i in r_idx],
                    "stats": {
                        "avg_stock": round(float(rc["s"].mean()), 2),
                        "avg_bench": round(float(rc["b"].mean()), 2),
                        "best_stock": round(float(rc["s"].max()), 2),
                        "worst_stock": round(float(rc["s"].min()), 2),
                        "outperform_windows": out_wins,
                        "total_windows": tot_wins,
                        "outperform_pct": round((out_wins / tot_wins) * 100.0, 1),
                    },
                }

    # Sub-period outperformance / underperformance table (calendar years if >=2 yrs, else quarters)
    span_years = len(merged.index.year.unique())
    use_yearly = span_years >= 2
    period_rows = []
    out_cnt = under_cnt = match_cnt = 0

    if use_yearly:
        groups = sorted(merged.index.year.unique())
        current_year = datetime.now().year
        for idx_g, yr in enumerate(groups):
            curr_slice = merged[merged.index.year == yr]
            if len(curr_slice) < 2:
                continue
            prev_slice = merged[merged.index.year == (yr - 1)]
            if not prev_slice.empty:
                s_base, b_base = float(prev_slice["stock"].iloc[-1]), float(prev_slice["bench"].iloc[-1])
            else:
                s_base, b_base = float(curr_slice["stock"].iloc[0]), float(curr_slice["bench"].iloc[0])
            s_end, b_end = float(curr_slice["stock"].iloc[-1]), float(curr_slice["bench"].iloc[-1])
            if s_base <= 0 or b_base <= 0:
                continue
            sr = round(((s_end / s_base) - 1.0) * 100.0, 2)
            br = round(((b_end / b_base) - 1.0) * 100.0, 2)
            ex = round(sr - br, 2)
            if ex > 0.25:
                status = "Outperformed"
                out_cnt += 1
            elif ex < -0.25:
                status = "Underperformed"
                under_cnt += 1
            else:
                status = "Matched"
                match_cnt += 1
            p_label = f"{yr} (YTD)" if yr == current_year else (f"{yr} (partial)" if idx_g == 0 and prev_slice.empty else str(yr))
            period_rows.append(
                {
                    "Period": p_label,
                    "Stock Return (%)": sr,
                    "Benchmark Return (%)": br,
                    "Excess Return (pp)": ex,
                    "Status": status,
                }
            )
    else:
        q_periods = merged.index.to_period("Q")
        for q_idx, q in enumerate(sorted(q_periods.unique())):
            curr_slice = merged[q_periods == q]
            if len(curr_slice) < 2:
                continue
            prev_slice = merged[q_periods < q]
            if not prev_slice.empty:
                s_base, b_base = float(prev_slice["stock"].iloc[-1]), float(prev_slice["bench"].iloc[-1])
            else:
                s_base, b_base = float(curr_slice["stock"].iloc[0]), float(curr_slice["bench"].iloc[0])
            s_end, b_end = float(curr_slice["stock"].iloc[-1]), float(curr_slice["bench"].iloc[-1])
            if s_base <= 0 or b_base <= 0:
                continue
            sr = round(((s_end / s_base) - 1.0) * 100.0, 2)
            br = round(((b_end / b_base) - 1.0) * 100.0, 2)
            ex = round(sr - br, 2)
            if ex > 0.25:
                status = "Outperformed"
                out_cnt += 1
            elif ex < -0.25:
                status = "Underperformed"
                under_cnt += 1
            else:
                status = "Matched"
                match_cnt += 1
            period_rows.append(
                {
                    "Period": f"{q} (partial)" if q_idx == 0 and prev_slice.empty else str(q),
                    "Stock Return (%)": sr,
                    "Benchmark Return (%)": br,
                    "Excess Return (pp)": ex,
                    "Status": status,
                }
            )

    # Disclosures: return basis, dividends, corporate actions, overlapping dates, currency
    bench_meta = BENCHMARK_METADATA.get(bench_symbol)
    bench_currency = bench_meta["currency"] if bench_meta else None
    is_total_return = return_basis == "total_return"

    basis_label = (
        "Total Return (dividend- and split-adjusted)"
        if is_total_return
        else "Price Return (split-adjusted, excluding dividends)"
    )
    disclosures: list[str] = []
    if is_total_return:
        disclosures.append(
            f"Return Basis: {basis_label}. Both {stock_symbol} (auto_adjust=True) and {bench_name} include reinvested dividends and corporate split adjustments for an apples-to-apples comparison."
        )
    else:
        tr_hint = (
            " For a dividend-inclusive Total Return comparison, select S&P 500 Total Return (^SP500TR) or NASDAQ Composite Total Return (^XCMP)."
            if bench_symbol in ("^GSPC", "^IXIC")
            else " Yahoo Finance does not provide a free Total Return Index for this benchmark."
        )
        disclosures.append(
            f"Return Basis: {basis_label}. Because {bench_name} ({bench_symbol}) is a price-only index, {stock_symbol} is intentionally switched to split-adjusted price-only returns (auto_adjust=False) so dividends are excluded on both sides.{tr_hint} Total shareholder return including dividends would be higher for dividend-paying stocks and indices."
        )

    date_note = (
        f"Trading Dates: Aligned across {n_days} common overlapping trading days ({start_dt.strftime('%Y-%m-%d')} to {end_dt.strftime('%Y-%m-%d')})."
    )
    if dropped_stock_days > 0 or dropped_bench_days > 0:
        date_note += (
            f" Excluded {dropped_stock_days} unmatched stock session(s) and {dropped_bench_days} unmatched benchmark session(s) due to exchange holiday/calendar differences."
        )
    disclosures.append(date_note)

    if not stock_currency:
        disclosures.append(
            f"Currency Notice: Trading currency for {stock_symbol} could not be confirmed from Yahoo Finance (benchmark: {bench_currency or 'Unknown'}). Returns compare local-currency percentage changes without FX conversion."
        )
    elif not bench_currency:
        disclosures.append(
            f"Currency Notice: Benchmark currency for {bench_symbol} could not be confirmed ({stock_symbol}: {stock_currency.upper()}). Verify currencies before cross-market interpretation."
        )
    elif stock_currency.upper() != bench_currency:
        disclosures.append(
            f"Currency Difference: {stock_symbol} trades in {stock_currency.upper()}, while {bench_name} is quoted in {bench_currency}. "
            "Returns compare percentage changes in each asset's local currency without FX conversion."
        )

    # Beginner-friendly evidence-based insights
    insights: list[str] = []
    if stock_ret > 0 and excess_ret < 0:
        insights.append(
            f"A positive return does not always mean beating the market: {stock_symbol} gained {stock_ret:+.2f}%, "
            f"but {bench_name} rose {bench_ret:+.2f}% over the same dates—so {stock_symbol} lagged the market by {abs(excess_ret):.2f} percentage points."
        )
    elif stock_ret < 0 and excess_ret > 0:
        insights.append(
            f"Relative resilience: Although {stock_symbol} fell {stock_ret:.2f}%, it declined less than {bench_name} ({bench_ret:.2f}%), "
            f"resulting in a positive excess return of {excess_ret:+.2f} pp."
        )
    elif excess_ret > 0:
        insights.append(
            f"{stock_symbol} returned {stock_ret:+.2f}% compared with {bench_ret:+.2f}% for {bench_name}, "
            f"outperforming the benchmark by {excess_ret:+.2f} percentage points over this exact window."
        )
    else:
        insights.append(
            f"{stock_symbol} returned {stock_ret:+.2f}% compared with {bench_ret:+.2f}% for {bench_name} "
            f"(excess return: {excess_ret:+.2f} pp). Comparing against an index helps separate company performance from broad market moves."
        )

    if s_ann_vol is not None and b_ann_vol is not None:
        ratio = (s_ann_vol / b_ann_vol) if b_ann_vol > 0 else None
        if ratio is not None and ratio > 1.25:
            insights.append(
                f"Why volatility matters: {stock_symbol}'s annualized volatility ({s_ann_vol:.2f}%) was about {ratio:.1f}× higher than {bench_name} ({b_ann_vol:.2f}%). "
                "Larger swings create sharper temporary drops and require greater comfort with uncertainty."
            )
        elif ratio is not None and ratio < 0.85:
            insights.append(
                f"Lower swing range: {stock_symbol}'s annualized volatility ({s_ann_vol:.2f}%) was calmer than {bench_name} ({b_ann_vol:.2f}%), "
                "indicating steadier day-to-day historical movements."
            )
        else:
            insights.append(
                f"Annualized volatility of {stock_symbol} ({s_ann_vol:.2f}%) was broadly similar to {bench_name} ({b_ann_vol:.2f}%)."
            )

    if max_dd < -0.1:
        hypo_left = 100.0 * (1.0 + max_dd / 100.0)
        insights.append(
            f"What the maximum drawdown means: From its peak on {peak_idx_ts.strftime('%Y-%m-%d')} to its trough on {trough_idx_ts.strftime('%Y-%m-%d')}, "
            f"{stock_symbol} fell {abs(max_dd):.2f}%—meaning 100 units invested at that peak temporarily dropped to about {hypo_left:.2f} units."
        )
        if recovery_info["recovered"]:
            insights.append(
                f"Recovery duration: After hitting the bottom, {stock_symbol} took {recovery_info['trough_to_recovery_days']} calendar days "
                f"({recovery_info['peak_to_recovery_days']} days total from the peak) to reclaim its previous high on {recovery_info['recovery_date']}."
            )
        else:
            insights.append(
                f"Unrecovered drawdown: As of {end_dt.strftime('%Y-%m-%d')}, {stock_symbol} has NOT yet returned to its {peak_idx_ts.strftime('%Y-%m-%d')} peak "
                f"({recovery_info['ongoing_days_since_peak']} calendar days since peak). Steep losses can take much longer to recover than beginners expect."
            )

    if rolling_out.get("252d"):
        r252 = rolling_out["252d"]["stats"]
        insights.append(
            f"Consistency check: Across {r252['total_windows']} shifting 1-year holding windows in this period, "
            f"{stock_symbol} outperformed {bench_name} {r252['outperform_pct']:.1f}% of the time (average 1-year return: {r252['avg_stock']:+.2f}%)."
        )
    elif rolling_out.get("63d"):
        r63 = rolling_out["63d"]["stats"]
        insights.append(
            f"Consistency check: Across {r63['total_windows']} shifting 3-month windows in this period, "
            f"{stock_symbol} outperformed {bench_name} {r63['outperform_pct']:.1f}% of the time."
        )

    insights.append(
        "Important reminder: Historical returns, volatility, and drawdowns describe past market behavior only—they do not predict or guarantee future performance."
    )

    return {
        "available": True,
        "stock_symbol": stock_symbol,
        "benchmark_symbol": bench_symbol,
        "benchmark_name": bench_name,
        "return_basis": return_basis,
        "return_basis_label": basis_label,
        "stock_currency": stock_currency,
        "benchmark_currency": bench_currency,
        "period": period_key,
        "start_date": start_dt.strftime("%Y-%m-%d"),
        "end_date": end_dt.strftime("%Y-%m-%d"),
        "overlapping_days": n_days,
        "dropped_stock_days": dropped_stock_days,
        "dropped_bench_days": dropped_bench_days,
        "kpis": {
            "stock_return_pct": round(stock_ret, 2),
            "benchmark_return_pct": round(bench_ret, 2),
            "excess_return_pct": round(excess_ret, 2),
            "stock_ann_vol_pct": round(s_ann_vol, 2) if s_ann_vol is not None else None,
            "benchmark_ann_vol_pct": round(b_ann_vol, 2) if b_ann_vol is not None else None,
            "max_drawdown_pct": round(max_dd, 2),
            "bench_max_drawdown_pct": round(float(b_dd.min()), 2),
            "peak_date": peak_idx_ts.strftime("%Y-%m-%d"),
            "trough_date": trough_idx_ts.strftime("%Y-%m-%d"),
            "peak_to_trough_days": peak_to_trough_cal,
            "peak_to_trough_trading_days": peak_to_trough_trading,
            "recovery": recovery_info,
        },
        "series": series_out,
        "rolling": rolling_out,
        "period_comparison": {
            "granularity": "Calendar Year" if use_yearly else "Calendar Quarter",
            "rows": period_rows,
            "outperformed_count": out_cnt,
            "underperformed_count": under_cnt,
            "matched_count": match_cnt,
        },
        "disclosures": disclosures,
        "insights": insights,
        "definitions": RISK_BENCHMARK_DEFINITIONS,
    }
