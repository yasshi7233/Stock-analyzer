"""Centralized indigo-lavender-blue-teal fintech theme, typography, Plotly styling, and UI components."""

import html
import streamlit as st

COLOR_BG = "#F0F2FC"
COLOR_SIDEBAR = "#E7EAFB"
COLOR_SURFACE = "#FFFFFF"
COLOR_TEXT = "#1E1B4B"
COLOR_MUTED = "#475569"
COLOR_PRIMARY = "#4F46E5"
COLOR_SECONDARY = "#818CF8"
COLOR_TEAL = "#0D9488"
COLOR_BLUE = "#2563EB"
COLOR_POSITIVE = "#059669"
COLOR_NEGATIVE = "#DC2626"
COLOR_WARNING = "#D97706"
COLOR_BORDER = "#C7D2FE"

_SEARCH_SVG_DATA_URI = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' "
    "viewBox='0 0 24 24' fill='none' stroke='%234F46E5' stroke-width='2.2' stroke-linecap='round' "
    "stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' y1='21' "
    "x2='16.65' y2='16.65'/%3E%3C/svg%3E\")"
)

SEARCHBOX_STYLE_OVERRIDES = {
    "clear": {"color": "#4F46E5", "width": 16, "height": 16},
    "dropdown": {"color": "#4F46E5", "width": 16, "height": 16},
    "searchbox": {
        "control": {
            "backgroundColor": "#FFFFFF",
            "backgroundImage": _SEARCH_SVG_DATA_URI,
            "backgroundRepeat": "no-repeat",
            "backgroundPosition": "10px center",
            "backgroundSize": "15px 15px",
            "paddingLeft": "26px",
            "border": "1.5px solid #A5B4FC",
            "borderColor": "#A5B4FC",
            "borderRadius": "10px",
            "minHeight": "40px",
            "fontSize": "13.5px",
            "boxShadow": "0 1px 4px rgba(79, 70, 229, 0.08)",
        },
        "menu": {
            "backgroundColor": "#FFFFFF",
            "border": "1px solid #C7D2FE",
            "borderRadius": "10px",
            "boxShadow": "0 8px 20px rgba(30, 27, 75, 0.10)",
            "fontSize": "13px",
            "zIndex": 999,
        },
        "option": {
            "backgroundColor": "#FFFFFF",
            "color": "#1E1B4B",
            "highlightColor": "#EEF2FF",
        },
        "input": {"color": "#1E1B4B", "whiteSpace": "nowrap"},
        "placeholder": {
            "color": "#64748B",
            "whiteSpace": "nowrap",
            "overflow": "hidden",
            "textOverflow": "ellipsis",
        },
        "singleValue": {"color": "#1E1B4B", "whiteSpace": "nowrap"},
    },
}

GLOSSARY_TERMS = {
    "Market Capitalization": "Total market value of all outstanding shares (Share Price × Total Shares).",
    "Trading Volume": "Number of shares bought and sold during the period, indicating market activity.",
    "Revenue": "Total money generated from selling products or services before deducting expenses.",
    "Net Profit": "Earnings left after operating expenses, interest, and taxes.",
    "Debt (Total Debt)": "Total borrowed money owed by the company to lenders and bondholders.",
    "Profit Margin": "Share of revenue kept as net profit (Net Profit ÷ Revenue × 100).",
    "SMA (Simple Moving Average)": "Average closing price over N trading days (such as 20 or 50) to smooth daily noise.",
    "RSI (Relative Strength Index)": "Momentum scale from 0 to 100; values above 70 indicate sharp recent gains, below 30 sharp drops.",
    "MACD": "Momentum gauge comparing short-term and longer-term moving price averages.",
    "Historical Returns": "Percentage price change from the start of a timeframe to its end.",
    "Maximum Drawdown": "Largest historical peak-to-trough percentage decline in the selected window.",
    "Backtesting": "Simulating a rule on historical prices to observe past behavior; not a predictor of future returns.",
}

_SECTION_STYLES = {
    "Company Overview": ("#4F46E5", "#EEF2FF", "grid"),
    "Market Analysis": ("#0D9488", "#F0FDFA", "trend"),
    "Financial Health": ("#2563EB", "#EFF6FF", "bars"),
    "News": ("#7C3AED", "#F5F3FF", "news"),
    "Compare Companies": ("#0891B2", "#ECFEFF", "compare"),
    "Backtesting": ("#4338CA", "#EEF2FF", "clock"),
}

_SVG_ICONS = {
    "grid": "<rect x='3' y='3' width='7' height='7' rx='1.5'/><rect x='14' y='3' width='7' height='7' rx='1.5'/><rect x='3' y='14' width='7' height='7' rx='1.5'/><rect x='14' y='14' width='7' height='7' rx='1.5'/>",
    "trend": "<polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/>",
    "bars": "<line x1='18' y1='20' x2='18' y2='10'/><line x1='12' y1='20' x2='12' y2='4'/><line x1='6' y1='20' x2='6' y2='14'/>",
    "news": "<path d='M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2'/><line x1='10' y1='8' x2='18' y2='8'/><line x1='10' y1='12' x2='18' y2='12'/>",
    "compare": "<polyline points='16 3 21 3 21 8'/><line x1='4' y1='20' x2='21' y2='3'/><polyline points='21 16 21 21 16 21'/><line x1='15' y1='15' x2='21' y2='21'/><line x1='4' y1='4' x2='9' y2='9'/>",
    "clock": "<circle cx='12' cy='12' r='9'/><polyline points='12 7 12 12 15.5 14'/>",
}


def _svg_icon(name: str, color: str = "#4F46E5", size: int = 18) -> str:
    """Returns a small inline monochrome SVG icon."""
    body = _SVG_ICONS.get(name, _SVG_ICONS["grid"])
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


def inject_global_styles() -> None:
    """Applies cohesive indigo-lavender-blue-teal fintech styling across sidebar and main workspace."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: #1E1B4B;
            font-size: 14px;
            -webkit-font-smoothing: antialiased;
        }

        [data-testid="stAppViewContainer"] {
            background-color: #F0F2FC;
        }
        [data-testid="stHeader"] {
            background: rgba(240, 242, 252, 0.88);
            backdrop-filter: blur(8px);
        }
        .block-container {
            padding-top: 2.8rem !important;
            padding-bottom: 2.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 1280px;
        }

        /* --- Cohesive Lavender-Indigo Sidebar (#E7EAFB) --- */
        section[data-testid="stSidebar"] {
            background-color: #E7EAFB !important;
            border-right: 1px solid #C7D2FE !important;
        }
        section[data-testid="stSidebar"] > div:first-child {
            background-color: #E7EAFB !important;
        }
        @media (min-width: 769px) {
            section[data-testid="stSidebar"][aria-expanded="true"] {
                width: 274px !important;
                min-width: 256px !important;
                max-width: 288px !important;
            }
        }
        [data-testid="stSidebarUserContent"] {
            padding: 0.75rem 0.9rem 1.2rem 0.9rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0.44rem !important;
        }
        [data-testid="stSidebar"] hr {
            margin: 0.45rem 0 !important;
            border-color: #C7D2FE !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            border: 1px solid #C7D2FE !important;
            border-radius: 9px !important;
            color: #1E1B4B !important;
        }

        .sa-brand {
            display: flex;
            align-items: center;
            gap: 9px;
            padding: 4px 2px 8px 2px;
            border-bottom: 1px solid #C7D2FE;
            margin-bottom: 2px;
        }
        .sa-brand-badge {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 32px;
            height: 32px;
            border-radius: 9px;
            background: linear-gradient(135deg, #4F46E5 0%, #0D9488 100%);
            color: #FFFFFF;
            flex-shrink: 0;
            box-shadow: 0 2px 6px rgba(79, 70, 229, 0.28);
        }
        .sa-brand-name {
            font-size: 20px;
            font-weight: 700;
            color: #1E1B4B;
            letter-spacing: -0.02em;
            line-height: 1.15;
        }
        .sa-brand-sub {
            font-size: 11.5px;
            color: #4338CA;
            font-weight: 500;
        }

        /* Full-Row Highlighted Vertical Sidebar Navigation with Icons */
        [data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] {
            gap: 4px !important;
            display: flex;
            flex-direction: column;
            width: 100% !important;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label {
            width: 100% !important;
            box-sizing: border-box !important;
            padding: 8px 11px !important;
            margin: 0 !important;
            border-radius: 9px !important;
            border: 1px solid transparent !important;
            font-size: 13.5px !important;
            color: #1E1B4B !important;
            display: flex !important;
            align-items: center !important;
            gap: 9px !important;
            transition: all 0.15s ease;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label > div:first-child {
            display: none !important;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label::before {
            content: "";
            width: 15px;
            height: 15px;
            flex-shrink: 0;
            background-color: #4F46E5;
            -webkit-mask-repeat: no-repeat;
            -webkit-mask-position: center;
            -webkit-mask-size: contain;
            mask-repeat: no-repeat;
            mask-position: center;
            mask-size: contain;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(1)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Crect x='3' y='3' width='7' height='7' rx='1'/%3E%3Crect x='14' y='3' width='7' height='7' rx='1'/%3E%3Crect x='3' y='14' width='7' height='7' rx='1'/%3E%3Crect x='14' y='14' width='7' height='7' rx='1'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(2)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Cpolyline points='22 7 13.5 15.5 8.5 10.5 2 17'/%3E%3Cpolyline points='16 7 22 7 22 13'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(3)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Cline x1='18' y1='20' x2='18' y2='10'/%3E%3Cline x1='12' y1='20' x2='12' y2='4'/%3E%3Cline x1='6' y1='20' x2='6' y2='14'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(4)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Cpath d='M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Z'/%3E%3Cline x1='10' y1='8' x2='18' y2='8'/%3E%3Cline x1='10' y1='13' x2='18' y2='13'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(5)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Cpolyline points='16 3 21 3 21 8'/%3E%3Cline x1='4' y1='20' x2='21' y2='3'/%3E%3Cpolyline points='21 16 21 21 16 21'/%3E%3Cline x1='15' y1='15' x2='21' y2='21'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:nth-of-type(6)::before {
            -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Cpolyline points='12 7 12 12 15.5 14'/%3E%3C/svg%3E");
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:hover:not(:has(input:checked)) {
            background-color: #DCE1FA !important;
            border-color: #C7D2FE !important;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) {
            background: linear-gradient(90deg, #4F46E5 0%, #6366F1 100%) !important;
            border-color: #4F46E5 !important;
            box-shadow: 0 3px 10px rgba(79, 70, 229, 0.24) !important;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked)::before {
            background-color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) p {
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }

        .sa-selected-box {
            background: #FFFFFF;
            border: 1px solid #C7D2FE;
            border-left: 4px solid #4F46E5;
            border-radius: 9px;
            padding: 8px 10px;
            box-shadow: 0 2px 6px rgba(79, 70, 229, 0.06);
        }
        .sa-selected-name {
            font-size: 13px;
            font-weight: 600;
            color: #1E1B4B;
            line-height: 1.3;
        }
        .sa-selected-meta {
            font-size: 12px;
            color: #4338CA;
            margin-top: 2px;
        }

        .sa-glossary-box {
            background: #FFFFFF;
            border: 1px solid #C7D2FE;
            border-radius: 9px;
            padding: 9px 11px;
            font-size: 12.5px;
            line-height: 1.45;
            color: #1E1B4B;
        }

        /* --- Typography & Headings --- */
        .block-container h1 { font-size: 26px !important; font-weight: 700; color: #1E1B4B; margin-bottom: 0.35rem; }
        .block-container h2 { font-size: 20px !important; font-weight: 600; color: #1E1B4B; margin: 0.6rem 0 0.35rem 0; }
        .block-container h3 { font-size: 17.5px !important; font-weight: 600; color: #1E1B4B; margin: 0.55rem 0 0.3rem 0; }
        .block-container h4, .block-container h5 { font-size: 14.5px !important; font-weight: 600; color: #1E1B4B; }
        .block-container p, .block-container li { font-size: 14px; color: #1E1B4B; line-height: 1.5; }
        .stCaptionContainer, small { font-size: 12.5px !important; color: #475569 !important; }

        /* --- Pastel & White Fintech Metric Cards --- */
        div[data-testid="stMetric"] {
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFF 100%);
            border: 1px solid #C7D2FE;
            border-top: 3px solid #4F46E5;
            border-radius: 12px;
            padding: 12px 14px;
            min-height: 88px;
            box-shadow: 0 2px 8px rgba(79, 70, 229, 0.06);
        }
        div[data-testid="column"]:nth-of-type(2) div[data-testid="stMetric"] {
            border-top-color: #0D9488;
            background: linear-gradient(180deg, #FFFFFF 0%, #F0FDFA 100%);
        }
        div[data-testid="column"]:nth-of-type(3) div[data-testid="stMetric"] {
            border-top-color: #2563EB;
            background: linear-gradient(180deg, #FFFFFF 0%, #EFF6FF 100%);
        }
        div[data-testid="column"]:nth-of-type(4) div[data-testid="stMetric"] {
            border-top-color: #818CF8;
            background: linear-gradient(180deg, #FFFFFF 0%, #F5F3FF 100%);
        }
        div[data-testid="column"]:nth-of-type(5) div[data-testid="stMetric"] {
            border-top-color: #0891B2;
            background: linear-gradient(180deg, #FFFFFF 0%, #ECFEFF 100%);
        }
        div[data-testid="stMetricLabel"] {
            font-size: 12px !important;
            font-weight: 600 !important;
            color: #475569 !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: 22px !important;
            font-weight: 700 !important;
            color: #1E1B4B !important;
            font-variant-numeric: tabular-nums;
        }

        div[data-testid="stDataFrame"],
        .block-container [data-testid="stExpander"] {
            background: #FFFFFF;
            border: 1px solid #C7D2FE;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(79, 70, 229, 0.05);
            overflow: hidden;
        }

        /* --- Buttons --- */
        button[kind="primary"] {
            background: linear-gradient(135deg, #4F46E5 0%, #4338CA 100%) !important;
            border: 1px solid #4F46E5 !important;
            color: #FFFFFF !important;
            border-radius: 9px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            box-shadow: 0 3px 10px rgba(79, 70, 229, 0.25) !important;
        }
        button[kind="primary"]:hover:not(:disabled) {
            background: linear-gradient(135deg, #4338CA 0%, #3730A3 100%) !important;
        }
        button[kind="primary"]:disabled {
            background: #C7D2FE !important;
            border-color: #C7D2FE !important;
            color: #EEF2FF !important;
            box-shadow: none !important;
        }
        button[kind="secondary"] {
            background-color: #FFFFFF !important;
            border: 1px solid #C7D2FE !important;
            color: #1E1B4B !important;
            border-radius: 9px !important;
            font-weight: 600 !important;
            font-size: 13.5px !important;
        }
        button[kind="secondary"]:hover:not(:disabled) {
            border-color: #4F46E5 !important;
            color: #4F46E5 !important;
            background-color: #EEF2FF !important;
        }

        /* --- Landing Gradient Banner & Pastel Index Cards --- */
        .sa-welcome-banner {
            background: linear-gradient(135deg, #4338CA 0%, #4F46E5 55%, #0D9488 100%);
            border-radius: 14px;
            padding: 18px 24px;
            margin-bottom: 14px;
            color: #FFFFFF;
            box-shadow: 0 6px 18px rgba(79, 70, 229, 0.18);
        }
        .sa-welcome-title {
            font-size: 25px;
            font-weight: 700;
            color: #FFFFFF;
            letter-spacing: -0.02em;
            line-height: 1.2;
        }
        .sa-welcome-desc {
            font-size: 14px;
            color: #E0E7FF;
            margin-top: 5px;
            line-height: 1.45;
        }

        .sa-idx-card {
            border-radius: 12px;
            padding: 13px 15px;
            margin-bottom: 8px;
            box-shadow: 0 2px 8px rgba(79, 70, 229, 0.06);
        }
        .sa-idx-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
        }
        .sa-idx-name {
            font-size: 13px;
            font-weight: 600;
            color: #1E1B4B;
        }
        .sa-idx-sym {
            font-size: 11px;
            font-weight: 600;
            color: #4338CA;
            background: rgba(255, 255, 255, 0.78);
            padding: 1px 7px;
            border-radius: 999px;
            border: 1px solid rgba(129, 140, 248, 0.35);
        }
        .sa-idx-val {
            font-size: 22px;
            font-weight: 700;
            color: #1E1B4B;
            font-variant-numeric: tabular-nums;
            margin-top: 6px;
            line-height: 1.2;
        }
        .sa-idx-meta {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 6px;
            font-size: 12px;
        }

        .sa-section-hdr {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 14px;
            border-radius: 11px;
            border: 1px solid #C7D2FE;
            margin-bottom: 12px;
        }
        .sa-section-title {
            font-size: 18px;
            font-weight: 700;
            color: #1E1B4B;
            line-height: 1.25;
        }
        .sa-section-sub {
            font-size: 12.5px;
            color: #475569;
            margin-top: 1px;
        }

        /* --- Company Header --- */
        .sa-company-header {
            background: #FFFFFF;
            border: 1px solid #C7D2FE;
            border-top: 4px solid #4F46E5;
            border-radius: 12px;
            padding: 15px 20px;
            margin-bottom: 12px;
            box-shadow: 0 2px 10px rgba(79, 70, 229, 0.07);
        }
        .sa-header-top {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-start;
            gap: 12px;
        }
        .sa-company-name {
            font-size: 23px;
            font-weight: 700;
            color: #1E1B4B;
            letter-spacing: -0.02em;
            line-height: 1.22;
        }
        .sa-company-meta {
            font-size: 13px;
            color: #475569;
            margin-top: 5px;
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            align-items: center;
        }
        .sa-price-block { text-align: right; }
        .sa-price-main {
            font-size: 26px;
            font-weight: 700;
            color: #1E1B4B;
            font-variant-numeric: tabular-nums;
            line-height: 1.15;
        }
        .sa-price-change {
            font-size: 13.5px;
            font-weight: 600;
            margin-top: 3px;
        }
        .sa-timestamps {
            margin-top: 10px;
            padding: 7px 10px;
            border-radius: 8px;
            background: #EEF2FF;
            font-size: 12px;
            color: #3730A3;
            display: flex;
            flex-wrap: wrap;
            gap: 16px;
        }

        .sa-badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 7px;
            font-size: 12px;
            font-weight: 600;
            line-height: 1.45;
            white-space: nowrap;
        }
        .sa-badge-positive { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
        .sa-badge-negative { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
        .sa-badge-warning  { background: #FFFBEB; color: #D97706; border: 1px solid #FDE68A; }
        .sa-badge-info     { background: #EEF2FF; color: #4F46E5; border: 1px solid #C7D2FE; }
        .sa-badge-teal     { background: #F0FDFA; color: #0D9488; border: 1px solid #99F6E4; }
        .sa-badge-neutral  { background: #F8FAFC; color: #475569; border: 1px solid #CBD5E1; }

        .sa-obs-item {
            background: #FFFFFF;
            border: 1px solid #C7D2FE;
            border-radius: 9px;
            padding: 9px 12px;
            margin-bottom: 7px;
            font-size: 13.5px;
            line-height: 1.45;
            color: #1E1B4B;
        }
        .sa-obs-pos { border-left: 4px solid #059669; background: #F0FDF9; }
        .sa-obs-warn { border-left: 4px solid #D97706; background: #FFFDF5; }

        .sa-rsi-wrap {
            background: #EEF2FF;
            border: 1px solid #C7D2FE;
            border-radius: 9px;
            padding: 8px 10px;
            margin: 6px 0 8px 0;
        }
        .sa-rsi-labels {
            display: flex;
            justify-content: space-between;
            font-size: 11.5px;
            color: #3730A3;
            font-weight: 600;
            margin-bottom: 5px;
        }
        .sa-rsi-track {
            position: relative;
            height: 8px;
            border-radius: 999px;
            background: linear-gradient(90deg, #059669 0%, #059669 30%, #94A3B8 30%, #94A3B8 70%, #DC2626 70%, #DC2626 100%);
        }
        .sa-rsi-marker {
            position: absolute;
            top: -4px;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #1E1B4B;
            border: 2px solid #FFFFFF;
            transform: translateX(-50%);
        }

        @media (max-width: 768px) {
            .block-container { padding-left: 1rem !important; padding-right: 1rem !important; }
            .sa-price-block { text-align: left; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def badge_html(text: str, tone: str = "neutral") -> str:
    """Returns a compact inline badge span with safe HTML escaping."""
    safe_text = html.escape(str(text))
    tone_cls = {
        "positive": "sa-badge-positive",
        "negative": "sa-badge-negative",
        "warning": "sa-badge-warning",
        "info": "sa-badge-info",
        "primary": "sa-badge-info",
        "teal": "sa-badge-teal",
    }.get(tone, "sa-badge-neutral")
    return f'<span class="sa-badge {tone_cls}">{safe_text}</span>'


def render_market_welcome_banner() -> None:
    """Renders the compact indigo-teal gradient banner at the top of the landing market dashboard."""
    st.markdown(
        """
        <div class="sa-welcome-banner">
            <div class="sa-welcome-title">Explore. Analyze. Compare.</div>
            <div class="sa-welcome-desc">
                Track major market benchmarks, research global equities, verify financial news, and test historical strategies in one workspace.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_index_card(entry: dict, idx: int) -> None:
    """Renders a pastel-colored index snapshot card using real yfinance figures."""
    themes = [
        ("linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%)", "#A5B4FC"),
        ("linear-gradient(135deg, #F0FDFA 0%, #CCFBF1 100%)", "#5EEAD4"),
        ("linear-gradient(135deg, #EFF6FF 0%, #DBEAFE 100%)", "#93C5FD"),
        ("linear-gradient(135deg, #F5F3FF 0%, #EDE9FE 100%)", "#C4B5FD"),
    ]
    bg_grad, border_col = themes[idx % len(themes)]

    if entry.get("available") and entry.get("price") is not None:
        val_txt = f"{entry['price']:,.2f}"
        chg_pct = entry.get("change_pct")
        chg_abs = entry.get("change")
        if chg_pct is not None and chg_abs is not None:
            color = COLOR_POSITIVE if chg_pct >= 0 else COLOR_NEGATIVE
            sign = "+" if chg_pct >= 0 else ""
            arrow = "▲" if chg_pct > 0 else ("▼" if chg_pct < 0 else "■")
            delta_html = f'<span style="color:{color}; font-weight:600;">{arrow} {sign}{chg_abs:,.2f} ({sign}{chg_pct:.2f}%)</span>'
        else:
            delta_html = '<span style="color:#64748B;">Change unavailable</span>'
        date_html = f'<span style="color:#475569;">{html.escape(entry.get("as_of") or "")}</span>'
    else:
        val_txt = "Unavailable"
        delta_html = '<span style="color:#64748B;">Data unavailable</span>'
        date_html = ""

    st.markdown(
        f"""
        <div class="sa-idx-card" style="background:{bg_grad}; border:1px solid {border_col};">
            <div class="sa-idx-top">
                <span class="sa-idx-name">{html.escape(entry['name'])}</span>
                <span class="sa-idx-sym">{html.escape(entry['symbol'])}</span>
            </div>
            <div class="sa-idx-val">{html.escape(val_txt)}</div>
            <div class="sa-idx-meta">
                {delta_html}
                {date_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str) -> None:
    """Renders a compact, pastel-accented section header with a matching monochrome icon."""
    accent, bg_tint, icon_key = _SECTION_STYLES.get(title, (COLOR_PRIMARY, "#EEF2FF", "grid"))
    st.markdown(
        f"""
        <div class="sa-section-hdr" style="background: linear-gradient(90deg, {bg_tint} 0%, #FFFFFF 100%); border-left: 4px solid {accent};">
            <div style="display:flex; align-items:center;">{_svg_icon(icon_key, color=accent, size=20)}</div>
            <div>
                <div class="sa-section-title">{html.escape(title)}</div>
                <div class="sa-section-sub">{html.escape(subtitle)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_app_header(
    company_name: str,
    symbol: str,
    exchange: str,
    sector: str,
    price_text: str,
    change_pct: float | None,
    market_state_label: str,
    quote_timestamp: str,
    fetched_at: str,
) -> None:
    """Renders the compact top header displaying company identity, latest price, and separated timestamps."""
    sector_clean = sector if sector and sector != "Data unavailable" else "Sector unavailable"

    if change_pct is None:
        change_html = '<span style="color:#64748B;">Session change unavailable</span>'
    elif change_pct > 0:
        change_html = f'<span style="color:{COLOR_POSITIVE};">▲ +{change_pct:.2f}% vs previous close</span>'
    elif change_pct < 0:
        change_html = f'<span style="color:{COLOR_NEGATIVE};">▼ {change_pct:.2f}% vs previous close</span>'
    else:
        change_html = f'<span style="color:{COLOR_MUTED};">0.00% unchanged</span>'

    state_tone = (
        "positive"
        if "Open" in market_state_label
        else ("warning" if "Pre" in market_state_label or "After" in market_state_label else "neutral")
    )

    st.markdown(
        f"""
        <div class="sa-company-header">
            <div class="sa-header-top">
                <div>
                    <div class="sa-company-name">{html.escape(company_name)}</div>
                    <div class="sa-company-meta">
                        {badge_html(symbol, "info")}
                        {badge_html(exchange, "teal")}
                        {badge_html(market_state_label, state_tone)}
                        <span>{html.escape(sector_clean)}</span>
                    </div>
                </div>
                <div class="sa-price-block">
                    <div class="sa-price-main">{html.escape(price_text)}</div>
                    <div class="sa-price-change">{change_html}</div>
                </div>
            </div>
            <div class="sa-timestamps">
                <span><strong>Quote time:</strong> {html.escape(quote_timestamp or "Unavailable (delayed or historical)")}</span>
                <span><strong>Last refreshed:</strong> {html.escape(fetched_at)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_rsi_scale_bar(rsi_value: float | None) -> None:
    """Renders a slim 0-100 RSI gauge bar."""
    if rsi_value is None:
        return
    clamped = max(0.0, min(100.0, float(rsi_value)))
    zone = "Overbought" if clamped >= 70 else ("Oversold" if clamped <= 30 else "Neutral")
    st.markdown(
        f"""
        <div class="sa-rsi-wrap">
            <div class="sa-rsi-labels">
                <span>0 (Oversold)</span>
                <span>RSI {clamped:.1f} · {zone}</span>
                <span>(Overbought) 100</span>
            </div>
            <div class="sa-rsi-track">
                <div class="sa-rsi-marker" style="left: {clamped:.1f}%;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_glossary_control() -> None:
    """Renders a compact Financial Glossary dropdown directly in the sidebar."""
    options = ["Choose a term..."] + list(GLOSSARY_TERMS.keys())
    chosen = st.sidebar.selectbox(
        "Financial Glossary",
        options=options,
        key="glossary_term_select",
        help="Pick any financial term to read its plain-English meaning.",
    )
    if chosen in GLOSSARY_TERMS:
        st.sidebar.markdown(
            f'<div class="sa-glossary-box"><strong>{html.escape(chosen)}:</strong> '
            f'{html.escape(GLOSSARY_TERMS[chosen])}</div>',
            unsafe_allow_html=True,
        )


def style_plotly_figure(fig, title: str | None = None, height: int = 410):
    """Applies unified white chart canvas with soft indigo gridlines, readable labels, and compact legends."""
    layout_kwargs = {
        "template": "plotly_white",
        "paper_bgcolor": "#FFFFFF",
        "plot_bgcolor": "#FFFFFF",
        "font": {"family": "Inter, sans-serif", "color": "#1E1B4B", "size": 12},
        "hovermode": "x unified",
        "height": height,
        "margin": {"l": 44, "r": 24, "t": 44 if title else 24, "b": 36},
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "bgcolor": "rgba(255,255,255,0.88)",
        },
        "xaxis": {"gridcolor": "#EEF2FF", "linecolor": "#C7D2FE", "zeroline": False},
        "yaxis": {"gridcolor": "#EEF2FF", "linecolor": "#C7D2FE", "zeroline": False},
    }
    if title:
        layout_kwargs["title"] = {"text": title, "font": {"size": 15, "color": "#1E1B4B"}, "x": 0.01}
    fig.update_layout(**layout_kwargs)
    return fig
