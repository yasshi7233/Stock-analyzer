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

    records = []
    prev_rev = None
    prev_net = None

    for col in sorted_cols:
        try:
            period_label = pd.Timestamp(col).strftime("%Y-%m-%d")
        except Exception:
            period_label = str(col)

        rev = float(rev_series[col]) if rev_series is not None and col in rev_series.index and pd.notna(rev_series[col]) else None
        net = float(net_series[col]) if net_series is not None and col in net_series.index and pd.notna(net_series[col]) else None

        debt = None
        assets = None
        if balance_df is not None and not balance_df.empty:
            if debt_series is not None and col in debt_series.index and pd.notna(debt_series[col]):
                debt = float(debt_series[col])
            if assets_series is not None and col in assets_series.index and pd.notna(assets_series[col]):
                assets = float(assets_series[col])

        margin = round((net / rev) * 100.0, 2) if (rev is not None and rev > 0 and net is not None) else None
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
                "Net Profit / Loss": net,
                "Total Debt": debt,
                "Total Assets": assets,
                "Profit Margin (%)": margin,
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
