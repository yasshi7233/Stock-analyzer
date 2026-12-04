"""Centralized visual styling, dark-navy sidebar & light-dashboard theme, and UI components."""

import html
import streamlit as st

COLOR_PRIMARY = "#2563EB"
COLOR_NAVY = "#101E35"
COLOR_NAVY_HEADER = "#173B68"
COLOR_NAVY_SURFACE = "#294567"
COLOR_POSITIVE = "#16A34A"
COLOR_NEGATIVE = "#DC2626"
COLOR_WARNING = "#D97706"
COLOR_MUTED = "#64748B"
COLOR_GRID = "#E2E8F0"

SECTION_ACCENTS = {
    "Company Overview": "#2563EB",
    "Market & Stock Analysis": "#0D9488",
    "Financial Health": "#7C3AED",
    "News & Verification": "#D97706",
    "Compare Companies": "#0891B2",
    "Backtesting": "#475569",
}


def inject_global_styles() -> None:
    """Injects typography, spacing fixes, dark navy sidebar, and clean card styling."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            -webkit-font-smoothing: antialiased;
        }

        /* Main canvas: crisp off-white/slate with safe top clearance below Streamlit toolbar */
        [data-testid="stAppViewContainer"] {
            background-color: #F1F5F9;
            color: #0F172A;
        }
        [data-testid="stHeader"] {
            background: rgba(241, 245, 249, 0.88);
            backdrop-filter: blur(6px);
        }
        .block-container {
            padding-top: 3.1rem !important;
            padding-bottom: 2.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 1320px;
        }

        /* Keep Streamlit sidebar collapse/expand control cleanly visible */
        [data-testid="stSidebarCollapsedControl"] button,
        [data-testid="stSidebarCollapseButton"] button {
            border-radius: 8px !important;
        }

        /* --- Dark Navy Sidebar (#101E35) with compact spacing --- */
        [data-testid="stSidebar"] {
            background-color: #101E35 !important;
            border-right: 1px solid #1E3557 !important;
            color: #E2E8F0 !important;
        }
        [data-testid="stSidebar"] > div:first-child {
            background-color: #101E35 !important;
        }
        [data-testid="stSidebarUserContent"] {
            padding-top: 1rem !important;
            padding-bottom: 1.25rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0.55rem !important;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] div[data-testid="stMarkdownContainer"] {
            color: #E2E8F0;
        }
        [data-testid="stSidebar"] .stCaptionContainer,
        [data-testid="stSidebar"] small {
            color: #94A3B8 !important;
        }
        [data-testid="stSidebar"] hr {
            margin: 0.55rem 0 !important;
            border-color: #233C5E !important;
        }

        /* Sidebar Inputs & Selectboxes */
        [data-testid="stSidebar"] [data-testid="stTextInput"] input,
        [data-testid="stSidebar"] [data-testid="stNumberInput"] input,
        [data-testid="stSidebar"] [data-testid="stDateInput"] input {
            background-color: #172B47 !important;
            color: #F8FAFC !important;
            border: 1px solid #2F4F78 !important;
            border-radius: 8px !important;
            font-size: 0.88rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stTextInput"] input::placeholder {
            color: #94A3B8 !important;
            opacity: 1 !important;
        }
        [data-testid="stSidebar"] [data-testid="stTextInput"] input:focus,
        [data-testid="stSidebar"] [data-testid="stNumberInput"] input:focus {
            border-color: #60A5FA !important;
            box-shadow: 0 0 0 1px #60A5FA !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            background-color: #172B47 !important;
            border: 1px solid #2F4F78 !important;
            border-radius: 8px !important;
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] span,
        [data-testid="stSidebar"] [data-baseweb="select"] svg {
            color: #E2E8F0 !important;
            fill: #E2E8F0 !important;
        }

        /* Sidebar Buttons */
        [data-testid="stSidebar"] button[kind="secondary"],
        [data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button {
            background-color: #294567 !important;
            color: #F8FAFC !important;
            border: 1px solid #3B5E8C !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.86rem !important;
            padding: 0.42rem 0.75rem !important;
        }
        [data-testid="stSidebar"] button[kind="secondary"]:hover,
        [data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button:hover {
            background-color: #345680 !important;
            border-color: #60A5FA !important;
        }
        [data-testid="stSidebar"] button[kind="primary"] {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid #3B82F6 !important;
            border-radius: 9px !important;
            font-weight: 600 !important;
            font-size: 0.94rem !important;
            padding: 0.58rem 1rem !important;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35) !important;
        }
        [data-testid="stSidebar"] button[kind="primary"]:hover:not(:disabled) {
            background: linear-gradient(135deg, #1D4ED8 0%, #1E40AF 100%) !important;
            border-color: #60A5FA !important;
        }
        [data-testid="stSidebar"] button:disabled {
            background: #1E324F !important;
            color: #64748B !important;
            border-color: #294567 !important;
            box-shadow: none !important;
            opacity: 0.78 !important;
        }

        /* Sidebar Expanders (#294567 active/header surface) */
        [data-testid="stSidebar"] [data-testid="stExpander"] {
            background-color: #162844 !important;
            border: 1px solid #294567 !important;
            border-radius: 10px !important;
            overflow: hidden;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] summary {
            background-color: #294567 !important;
            color: #F8FAFC !important;
            padding: 0.48rem 0.75rem !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
            background-color: #32537C !important;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] svg {
            color: #CBD5E1 !important;
            fill: #CBD5E1 !important;
        }

        /* Sidebar Alerts inside dark navy */
        [data-testid="stSidebar"] [data-testid="stAlert"] {
            background-color: #172B47 !important;
            border: 1px solid #2F4F78 !important;
            border-radius: 8px !important;
            padding: 0.5rem 0.7rem !important;
        }
        [data-testid="stSidebar"] [data-testid="stAlert"] p {
            color: #E2E8F0 !important;
            font-size: 0.82rem !important;
        }

        /* --- Main Typography --- */
        .block-container h1, .block-container h2, .block-container h3, .block-container h4 {
            color: #0F172A;
            letter-spacing: -0.015em;
            font-weight: 700;
        }
        .block-container h2 {
            font-size: 1.32rem;
            margin-top: 0.65rem;
            margin-bottom: 0.45rem;
        }
        .block-container h3 {
            font-size: 1.06rem;
            margin-top: 0.85rem;
            margin-bottom: 0.4rem;
        }

        /* --- Main Metric Cards --- */
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 13px 15px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.80rem !important;
            font-weight: 600 !important;
            color: #64748B !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.32rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            font-variant-numeric: tabular-nums;
        }

        /* --- Main Expanders & DataFrames --- */
        .block-container [data-testid="stExpander"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        div[data-testid="stDataFrame"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            overflow: hidden;
        }

        /* --- Main Primary/Secondary Buttons & Segmented Nav --- */
        .block-container button[kind="secondary"] {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            color: #0F172A;
            border-radius: 9px;
            font-weight: 600;
            transition: all 0.14s ease;
        }
        .block-container button[kind="secondary"]:hover {
            border-color: #2563EB;
            color: #1D4ED8;
            background-color: #EFF6FF;
        }
        .block-container button[kind="primary"] {
            background-color: #2563EB;
            border: 1px solid #2563EB;
            color: #FFFFFF;
            border-radius: 9px;
            font-weight: 600;
        }

        /* Radio-based clean section navigation bar in main area */
        div[data-testid="stRadio"] > div[role="radiogroup"] {
            gap: 0.4rem;
            flex-wrap: wrap;
            background: #FFFFFF;
            padding: 6px;
            border-radius: 12px;
            border: 1px solid #E2E8F0;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] label {
            background: transparent;
            border-radius: 8px;
            padding: 6px 12px !important;
            margin: 0 !important;
            border: 1px solid transparent;
            transition: all 0.14s ease;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) {
            background: #173B68 !important;
            border-color: #173B68 !important;
            color: #FFFFFF !important;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) p,
        div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) span {
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] label:hover:not(:has(input:checked)) {
            background: #F1F5F9;
            border-color: #CBD5E1;
        }
        /* Hide radio circle dot in horizontal nav pills */
        div[data-testid="stRadio"] > div[role="radiogroup"] label > div:first-child {
            display: none;
        }

        /* --- Reusable Branded Cards & Banners --- */
        .sa-brand-box {
            padding: 6px 2px 8px 2px;
            border-bottom: 1px solid #233C5E;
            margin-bottom: 4px;
        }
        .sa-brand-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #FFFFFF;
            letter-spacing: -0.01em;
            line-height: 1.25;
        }
        .sa-brand-sub {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-top: 2px;
        }

        .sa-selected-card {
            background: #294567;
            border: 1px solid #3B5E8C;
            border-left: 3px solid #60A5FA;
            border-radius: 9px;
            padding: 9px 11px;
            margin: 2px 0;
        }
        .sa-selected-card .label {
            font-size: 0.69rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #93C5FD;
            font-weight: 700;
        }
        .sa-selected-card .name {
            font-size: 0.91rem;
            font-weight: 700;
            color: #FFFFFF;
            margin-top: 2px;
            line-height: 1.25;
        }
        .sa-selected-card .meta {
            font-size: 0.78rem;
            color: #CBD5E1;
            margin-top: 2px;
        }

        .sa-welcome-banner {
            background: linear-gradient(135deg, #101E35 0%, #173B68 100%);
            border: 1px solid #294567;
            border-radius: 14px;
            padding: 20px 24px;
            margin-bottom: 14px;
            color: #FFFFFF;
            box-shadow: 0 6px 20px rgba(16, 30, 53, 0.14);
        }
        .sa-welcome-eyebrow {
            display: inline-block;
            background: rgba(96, 165, 250, 0.16);
            border: 1px solid rgba(147, 197, 253, 0.35);
            color: #BFDBFE;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 3px 10px;
            border-radius: 999px;
            margin-bottom: 8px;
        }
        .sa-welcome-title {
            font-size: 1.58rem;
            font-weight: 700;
            color: #FFFFFF;
            line-height: 1.22;
            letter-spacing: -0.02em;
            margin: 0;
        }
        .sa-welcome-desc {
            font-size: 0.94rem;
            color: #CBD5E1;
            margin-top: 6px;
            line-height: 1.48;
            max-width: 820px;
        }

        .sa-feature-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 14px 16px;
            min-height: 112px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            margin-bottom: 6px;
        }
        .sa-feature-title {
            font-size: 0.95rem;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 4px;
        }
        .sa-feature-desc {
            font-size: 0.83rem;
            color: #475569;
            line-height: 1.42;
        }

        .sa-step-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 11px 13px;
            height: 100%;
        }
        .sa-step-num {
            display: inline-block;
            background: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 1px 8px;
            margin-bottom: 5px;
        }
        .sa-step-title {
            font-size: 0.88rem;
            font-weight: 700;
            color: #0F172A;
        }
        .sa-step-desc {
            font-size: 0.80rem;
            color: #64748B;
            margin-top: 2px;
            line-height: 1.38;
        }

        .sa-company-header {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 4px solid #173B68;
            border-radius: 14px;
            padding: 16px 20px;
            margin-bottom: 12px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
        .sa-header-top {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
        }
        .sa-company-name {
            font-size: 1.42rem;
            font-weight: 700;
            color: #0F172A;
            letter-spacing: -0.02em;
            line-height: 1.22;
        }
        .sa-company-sub {
            font-size: 0.85rem;
            color: #64748B;
            margin-top: 5px;
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            align-items: center;
        }
        .sa-price-block {
            text-align: right;
        }
        .sa-price-main {
            font-size: 1.56rem;
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
            line-height: 1.15;
        }
        .sa-price-sub {
            font-size: 0.84rem;
            font-weight: 600;
            margin-top: 3px;
        }
        .sa-header-meta {
            margin-top: 10px;
            padding-top: 8px;
            border-top: 1px solid #F1F5F9;
            font-size: 0.78rem;
            color: #64748B;
            display: flex;
            flex-wrap: wrap;
            gap: 14px;
            align-items: center;
        }

        .sa-section-banner {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 12px 16px;
            margin-top: 6px;
            margin-bottom: 12px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        .sa-section-title {
            font-size: 1.18rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.25;
        }
        .sa-section-desc {
            font-size: 0.85rem;
            color: #64748B;
            margin-top: 2px;
        }

        .sa-callout {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 11px 14px;
            margin: 6px 0 10px 0;
        }
        .sa-callout-title {
            font-size: 0.84rem;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 3px;
        }
        .sa-callout-body {
            font-size: 0.85rem;
            color: #334155;
            line-height: 1.46;
        }

        .sa-badge {
            display: inline-block;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            line-height: 1.5;
            white-space: nowrap;
        }
        .sa-badge-positive { background: #DCFCE7; color: #166534; border: 1px solid #BBF7D0; }
        .sa-badge-negative { background: #FEE2E2; color: #991B1B; border: 1px solid #FECACA; }
        .sa-badge-warning  { background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; }
        .sa-badge-info     { background: #DBEAFE; color: #1E40AF; border: 1px solid #BFDBFE; }
        .sa-badge-neutral  { background: #F1F5F9; color: #334155; border: 1px solid #E2E8F0; }

        .sa-obs-item {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 10px 13px;
            margin-bottom: 8px;
            font-size: 0.87rem;
            line-height: 1.44;
            color: #0F172A;
        }
        .sa-obs-pos { border-left: 4px solid #16A34A; background: #F0FDF4; }
        .sa-obs-warn { border-left: 4px solid #D97706; background: #FFFBEB; }

        .sa-rsi-wrap {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 10px 14px;
            margin: 6px 0 10px 0;
        }
        .sa-rsi-labels {
            display: flex;
            justify-content: space-between;
            font-size: 0.75rem;
            color: #64748B;
            font-weight: 600;
            margin-bottom: 6px;
        }
        .sa-rsi-track {
            position: relative;
            height: 10px;
            border-radius: 999px;
            background: linear-gradient(90deg, #16A34A 0%, #16A34A 30%, #94A3B8 30%, #94A3B8 70%, #DC2626 70%, #DC2626 100%);
        }
        .sa-rsi-marker {
            position: absolute;
            top: -4px;
            width: 16px;
            height: 16px;
            border-radius: 50%;
            background: #0F172A;
            border: 2px solid #FFFFFF;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.35);
            transform: translateX(-50%);
        }

        @media (max-width: 768px) {
            .block-container {
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }
            .sa-price-block {
                text-align: left;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def badge_html(text: str, tone: str = "neutral") -> str:
    """Returns a compact inline HTML pill badge with safe escaping."""
    safe_text = html.escape(str(text))
    tone_cls = {
        "positive": "sa-badge-positive",
        "negative": "sa-badge-negative",
        "warning": "sa-badge-warning",
        "info": "sa-badge-info",
        "primary": "sa-badge-info",
    }.get(tone, "sa-badge-neutral")
    return f'<span class="sa-badge {tone_cls}">{safe_text}</span>'


def render_welcome_banner() -> None:
    """Renders the compact branded startup hero banner with zero clutter."""
    st.markdown(
        """
        <div class="sa-welcome-banner">
            <div class="sa-welcome-eyebrow">Beginner-Friendly Equity Research Platform</div>
            <div class="sa-welcome-title">Understand companies. Invest with understanding.</div>
            <div class="sa-welcome-desc">
                Search any listed company across global exchanges (NSE, BSE, NASDAQ, NYSE and more) to explore
                live prices, multi-year growth, financial statements, news credibility, side-by-side comparisons,
                and simple strategy backtests in plain English.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_feature_card(icon: str, title: str, description: str, accent_color: str) -> None:
    """Renders an individual capability card with a crisp colored top accent."""
    st.markdown(
        f"""
        <div class="sa-feature-card" style="border-top: 3px solid {accent_color};">
            <div class="sa-feature-title">{html.escape(icon)} {html.escape(title)}</div>
            <div class="sa-feature-desc">{html.escape(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_getting_started_guide() -> None:
    """Renders a compact 4-step Getting Started strip for first-time users."""
    steps = [
        ("1", "Search Company", "Enter a company name or ticker (e.g., Apple, Tata Steel, AAPL) in the left sidebar."),
        ("2", "Pick Exact Exchange", "Choose the exact listing (such as NSE, BSE, NASDAQ) so market data is unambiguous."),
        ("3", "Run Analysis", "Click Run Analysis at the bottom of the sidebar to load live price, financial, and news data."),
        ("4", "Explore Sections", "Read plain-English explanations across charts, financial health, news, comparisons, and backtests."),
    ]
    cols = st.columns(4)
    for col, (num, title, desc) in zip(cols, steps):
        with col:
            st.markdown(
                f"""
                <div class="sa-step-card">
                    <span class="sa-step-num">Step {num}</span>
                    <div class="sa-step-title">{html.escape(title)}</div>
                    <div class="sa-step-desc">{html.escape(desc)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_section_header(icon: str, title: str, subtitle: str, section_name: str | None = None) -> None:
    """Renders a compact section header bar styled with the section's subtle accent color."""
    accent = SECTION_ACCENTS.get(section_name or title, COLOR_PRIMARY)
    st.markdown(
        f"""
        <div class="sa-section-banner" style="border-left: 4px solid {accent};">
            <div class="sa-section-title">{html.escape(icon)} {html.escape(title)}</div>
            <div class="sa-section-desc">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_callout(title: str, body: str, accent_color: str = COLOR_PRIMARY) -> None:
    """Renders a clean left-accented explanation box ('What does this mean?' / interpretation)."""
    st.markdown(
        f"""
        <div class="sa-callout" style="border-left: 4px solid {accent_color};">
            <div class="sa-callout-title">{html.escape(title)}</div>
            <div class="sa-callout-body">{html.escape(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_app_header(
    company_name: str,
    symbol: str,
    exchange: str,
    sector: str,
    industry: str,
    price_text: str,
    change_pct: float | None,
    market_state_label: str,
    fetched_at: str,
    date_window_label: str,
) -> None:
    """Renders a clean institutional company header bar above main analysis sections."""
    sector_label = " / ".join([p for p in (sector, industry) if p and p != "Data unavailable"])
    if not sector_label:
        sector_label = "Sector unavailable"

    if change_pct is None:
        change_html = '<span style="color:#64748B;">Latest session change unavailable</span>'
    elif change_pct > 0:
        change_html = f'<span style="color:{COLOR_POSITIVE};">▲ +{change_pct:.2f}% vs previous close</span>'
    elif change_pct < 0:
        change_html = f'<span style="color:{COLOR_NEGATIVE};">▼ {change_pct:.2f}% vs previous close</span>'
    else:
        change_html = f'<span style="color:{COLOR_MUTED};">0.00% unchanged</span>'

    state_tone = "positive" if "Open" in market_state_label else ("warning" if "Pre" in market_state_label or "After" in market_state_label else "neutral")

    st.markdown(
        f"""
        <div class="sa-company-header">
            <div class="sa-header-top">
                <div>
                    <div class="sa-company-name">{html.escape(company_name)}</div>
                    <div class="sa-company-sub">
                        {badge_html(symbol, "info")}
                        {badge_html(exchange, "neutral")}
                        {badge_html(market_state_label, state_tone)}
                        <span>{html.escape(sector_label)}</span>
                    </div>
                </div>
                <div class="sa-price-block">
                    <div class="sa-price-main">{html.escape(price_text)}</div>
                    <div class="sa-price-sub">{change_html}</div>
                </div>
            </div>
            <div class="sa-header-meta">
                <span><strong>Selected Window:</strong> {html.escape(date_window_label)}</span>
                <span><strong>Updated:</strong> {html.escape(fetched_at)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_rsi_scale_bar(rsi_value: float | None) -> None:
    """Renders an intuitive 0-100 RSI visual gauge highlighting oversold/neutral/overbought zones."""
    if rsi_value is None:
        return
    clamped = max(0.0, min(100.0, float(rsi_value)))
    if clamped >= 70:
        zone = "Overbought Zone (≥70)"
    elif clamped <= 30:
        zone = "Oversold Zone (≤30)"
    else:
        zone = "Neutral Range (30–70)"
    st.markdown(
        f"""
        <div class="sa-rsi-wrap">
            <div class="sa-rsi-labels">
                <span>0 · Oversold (≤30)</span>
                <span>Current RSI: {clamped:.1f} · {zone}</span>
                <span>Overbought (≥70) · 100</span>
            </div>
            <div class="sa-rsi-track">
                <div class="sa-rsi-marker" style="left: {clamped:.1f}%;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_glossary_expander() -> None:
    """Renders a compact expandable financial glossary for beginners."""
    terms = [
        ("Market Cap", "Total stock-market value of all company shares combined (Share Price × Total Shares)."),
        ("Trading Volume", "How many shares changed hands during the period—shows how actively the stock is traded."),
        ("Revenue", "Total money earned from selling products or services before subtracting expenses."),
        ("Net Profit", "Money left over after paying operating costs, interest, and taxes (the bottom line)."),
        ("Debt (Total Debt)", "Total borrowed money the company owes to lenders and bondholders."),
        ("Profit Margin", "Percentage of revenue kept as profit (Net Profit ÷ Revenue × 100)."),
        ("SMA (Simple Moving Average)", "Average closing price over N days (e.g., 20-day or 50-day) to smooth daily noise."),
        ("RSI (Relative Strength Index)", "0–100 momentum gauge; above 70 often signals rapid recent gains, below 30 rapid drops."),
        ("MACD", "Momentum indicator tracking whether short-term price trend is pulling ahead of or behind the longer-term trend."),
        ("Historical Return", "Percentage gain or loss from the start price to the end price over a chosen timeframe."),
        ("Max Drawdown", "Worst peak-to-bottom percentage drop during a timeframe—shows historical downside pain."),
        ("Backtesting", "Simulating a simple rule (like SMA crossover) on past prices to see how it would have behaved—not a future guarantee."),
    ]
    with st.expander("📘 Financial Terms Explained (Beginner Glossary)", expanded=False):
        cols = st.columns(2)
        for idx, (term, definition) in enumerate(terms):
            with cols[idx % 2]:
                st.markdown(f"**{term}:** {definition}")


def style_plotly_figure(fig, title: str | None = None, height: int = 440):
    """Applies consistent light-surface typography, clean gridlines, and hover tooltips to Plotly figures."""
    layout_kwargs = {
        "template": "plotly_white",
        "paper_bgcolor": "#FFFFFF",
        "plot_bgcolor": "#FFFFFF",
        "font": {"family": "Inter, sans-serif", "color": "#0F172A", "size": 12},
        "hovermode": "x unified",
        "height": height,
        "margin": {"l": 44, "r": 24, "t": 50 if title else 28, "b": 40},
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "bgcolor": "rgba(255,255,255,0.85)",
        },
        "xaxis": {"gridcolor": "#F1F5F9", "linecolor": "#E2E8F0", "zeroline": False},
        "yaxis": {"gridcolor": "#F1F5F9", "linecolor": "#E2E8F0", "zeroline": False},
    }
    if title:
        layout_kwargs["title"] = {"text": title, "font": {"size": 15, "color": "#0F172A"}, "x": 0.01}
    fig.update_layout(**layout_kwargs)
    return fig
