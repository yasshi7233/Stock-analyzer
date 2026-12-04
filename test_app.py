from datetime import date, datetime, timedelta
from unittest.mock import patch
import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from fetch import ProviderRateLimitError, ProviderTimeoutError
from validation import (
    check_analysis_readiness,
    clean_search_query,
    clean_ticker_input,
    validate_date_range,
    validate_ohlcv_dataframe,
    validate_ticker_format,
)


@pytest.fixture(autouse=True)
def clear_streamlit_cache():
    """Ensures Streamlit caches do not leak between test runs."""
    st.cache_data.clear()
    yield
    st.cache_data.clear()


class TestValidationLogic:
    """Unit tests for the centralized validation module."""

    def test_clean_ticker_input_valid(self):
        assert clean_ticker_input("  aapl  ") == "AAPL"
        assert clean_ticker_input("msft") == "MSFT"
        assert clean_ticker_input("  reliance.ns  ") == "RELIANCE.NS"
        assert clean_ticker_input("m&m.ns") == "M&M.NS"
        assert clean_ticker_input("brk.a") == "BRK.A"

    def test_clean_ticker_input_invalid_and_empty(self):
        assert clean_ticker_input("") == ""
        assert clean_ticker_input("   ") == ""
        assert clean_ticker_input(None) == ""
        assert clean_ticker_input(123) == ""
        assert clean_ticker_input(["AAPL"]) == ""
        assert clean_ticker_input({}) == ""

    def test_clean_search_query(self):
        assert clean_search_query("  Tata   Motors  ") == "Tata Motors"
        assert clean_search_query("apple") == "apple"
        assert clean_search_query("   ") == ""
        assert clean_search_query(None) == ""
        assert clean_search_query(42) == ""

    def test_validate_ticker_format(self):
        assert validate_ticker_format("AAPL") == (True, "")
        assert validate_ticker_format("RELIANCE.NS") == (True, "")
        assert validate_ticker_format("7203.T") == (True, "")
        assert validate_ticker_format("M&M.NS") == (True, "")
        assert validate_ticker_format("BRK-B") == (True, "")

        valid, _ = validate_ticker_format("")
        assert valid is False
        valid, _ = validate_ticker_format("BAD TICKER")
        assert valid is False
        valid, _ = validate_ticker_format("...")
        assert valid is False
        valid, _ = validate_ticker_format("A" * 30)
        assert valid is False
        valid, _ = validate_ticker_format("AAPL$$")
        assert valid is False

    def test_validate_date_range_valid_date_objects(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        valid, msg = validate_date_range(yesterday, today)
        assert valid is True
        assert msg == ""

    def test_validate_date_range_valid_iso_strings(self):
        valid, msg = validate_date_range("2023-01-01", "2023-12-31")
        assert valid is True
        assert msg == ""

    def test_validate_date_range_datetime_objects(self):
        dt_start = datetime(2023, 1, 1, 10, 0)
        dt_end = datetime(2023, 1, 2, 10, 0)
        valid, msg = validate_date_range(dt_start, dt_end)
        assert valid is True
        assert msg == ""

    def test_validate_date_range_same_dates(self):
        today = date.today()
        valid, msg = validate_date_range(today, today)
        assert valid is False
        assert "Start date must be before end date." in msg

    def test_validate_date_range_inverted_dates(self):
        today = date.today()
        tomorrow = today + timedelta(days=1)
        valid, msg = validate_date_range(tomorrow, today)
        assert valid is False
        assert "Start date must be before end date." in msg

    def test_validate_date_range_empty_or_none(self):
        valid, msg = validate_date_range(None, date.today())
        assert valid is False
        assert "Start date and end date must not be empty." in msg

        valid, msg = validate_date_range(date.today(), None)
        assert valid is False
        assert "Start date and end date must not be empty." in msg

    def test_validate_date_range_malformed_string(self):
        valid, msg = validate_date_range("not-a-date", "2023-12-31")
        assert valid is False
        assert "Invalid start date format" in msg

        valid, msg = validate_date_range("2023-01-01", "invalid-end")
        assert valid is False
        assert "Invalid end date format" in msg

    def test_validate_date_range_invalid_types(self):
        valid, msg = validate_date_range(12345, 67890)
        assert valid is False
        assert "Start date and end date must be valid date objects." in msg

    def test_validate_ohlcv_dataframe(self):
        valid, _ = validate_ohlcv_dataframe(pd.DataFrame())
        assert valid is False

        missing_col_df = pd.DataFrame({"Open": [1], "Close": [2]})
        valid, msg = validate_ohlcv_dataframe(missing_col_df)
        assert valid is False
        assert "missing required columns" in msg

        nan_close_df = pd.DataFrame(
            {"Open": [1], "High": [1], "Low": [1], "Close": [np.nan], "Volume": [10]}
        )
        valid, _ = validate_ohlcv_dataframe(nan_close_df)
        assert valid is False

        ok_df = pd.DataFrame(
            {"Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.5], "Volume": [100]}
        )
        assert validate_ohlcv_dataframe(ok_df) == (True, "")

    def test_check_analysis_readiness(self):
        assert check_analysis_readiness(pd.DataFrame())["total_rows"] == 0

        df_25 = pd.DataFrame({"Close": [100.0 + i for i in range(25)]})
        r25 = check_analysis_readiness(df_25)
        assert r25["price_chart"] is True
        assert r25["sma_20"] is True
        assert r25["rsi_14"] is True
        assert r25["macd"] is False
        assert r25["sma_50"] is False
        assert r25["backtest"] is False

        df_60 = pd.DataFrame({"Close": [100.0 + i for i in range(60)]})
        r60 = check_analysis_readiness(df_60)
        assert all(v is True for k, v in r60.items() if k != "total_rows")


@pytest.fixture
def sample_market_data():
    dates = pd.date_range("2023-01-01", periods=120, freq="D")
    df = pd.DataFrame(
        {
            "Open": 100.0,
            "High": 105.0,
            "Low": 95.0,
            "Close": 100.0 + np.arange(120) * 0.5,
            "Volume": 1000000,
        },
        index=dates,
    )
    meta = {"currency": "USD", "symbol": "AAPL", "shortName": "Apple Inc.", "exchange": "NASDAQ"}
    return df, meta


def _search_btn(at: AppTest):
    return next(b for b in at.sidebar.button if b.label == "Search")


def _run_btn(at: AppTest):
    return next(b for b in at.sidebar.button if b.label == "Run Analysis")


class TestStreamlitAppUI:
    """Integration tests for search workflow, global tickers, partial data, and persistence."""

    def test_app_initial_state_disables_analyze_until_selection(self):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        assert len(at.exception) == 0
        assert len(at.info) >= 1
        assert at.session_state["analysis_data"] is None
        assert _run_btn(at).disabled is True

    def test_empty_search_shows_warning_without_api_call(self):
        with patch("fetch.search_stocks") as mock_search:
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            at.sidebar.text_input[0].input("   ")
            _search_btn(at).click().run()
            mock_search.assert_not_called()
            assert any("enter a company name or ticker" in w.value.lower() for w in at.sidebar.warning)
            assert _run_btn(at).disabled is True

    def test_ambiguous_company_search_requires_explicit_selection_and_persists(self, sample_market_data):
        df, _ = sample_market_data
        infy_results = [
            {"symbol": "INFY", "name": "Infosys Limited", "exchange": "NYSE", "exchange_code": "NYQ", "quote_type": "EQUITY"},
            {"symbol": "INFY.NS", "name": "Infosys Limited", "exchange": "NSE", "exchange_code": "NSI", "quote_type": "EQUITY"},
            {"symbol": "INFY.BO", "name": "Infosys Limited", "exchange": "Bombay", "exchange_code": "BSE", "quote_type": "EQUITY"},
        ]
        inr_meta = {"currency": "INR", "symbol": "INFY.NS", "shortName": "Infosys Limited", "exchange": "NSE"}

        with patch("fetch.search_stocks", return_value=infy_results) as mock_search, patch(
            "fetch.fetch_stock_data", return_value=(df, inr_meta)
        ) as mock_fetch, patch("sentiment.get_sentiment", return_value=pd.DataFrame()) as mock_sent:
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()

            # Search for Infosys -> multiple results -> must NOT auto-select
            at.sidebar.text_input[0].input("Infosys")
            _search_btn(at).click().run()
            mock_search.assert_called_once_with("Infosys")
            assert at.session_state["selected_company"] is None
            assert _run_btn(at).disabled is True

            # User selects NSE listing (index 1 -> INFY.NS)
            at.sidebar.selectbox[0].select_index(1).run()
            assert at.session_state["selected_company"]["symbol"] == "INFY.NS"
            assert _run_btn(at).disabled is False

            # Run analysis -> passes exact INFY.NS symbol to fetch and sentiment
            _run_btn(at).click().run()
            assert len(at.exception) == 0
            assert mock_fetch.call_args[0][0] == "INFY.NS"
            assert mock_sent.call_args[0][0] == "INFY.NS"
            assert at.session_state["analysis_data"]["symbol"] == "INFY.NS"
            assert at.session_state["analysis_data"]["currency"] == "INR"

            # Toggling RSI / SMA preserves selected company and analysis results
            rsi_checkbox = next(c for c in at.sidebar.checkbox if "RSI" in c.label)
            rsi_checkbox.uncheck().run()
            assert len(at.exception) == 0
            assert at.session_state["selected_company"]["symbol"] == "INFY.NS"
            assert at.session_state["analysis_data"]["symbol"] == "INFY.NS"
            assert any("INFY.NS" in s.value for s in at.subheader)

    def test_bse_selection_and_international_ticker_without_currency(self, sample_market_data):
        df, _ = sample_market_data
        bse_results = [
            {"symbol": "TCS.BO", "name": "Tata Consultancy Services", "exchange": "Bombay", "exchange_code": "BSE", "quote_type": "EQUITY"},
        ]
        meta_no_curr = {"currency": None, "symbol": "TCS.BO", "shortName": "TCS", "exchange": "BSE"}

        with patch("fetch.search_stocks", return_value=bse_results), patch(
            "fetch.fetch_stock_data", return_value=(df, meta_no_curr)
        ), patch("sentiment.get_sentiment", return_value=pd.DataFrame()):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            at.sidebar.text_input[0].input("TCS.BO")
            _search_btn(at).click().run()
            # Exact single ticker match auto-selects safely
            assert at.session_state["selected_company"]["symbol"] == "TCS.BO"
            _run_btn(at).click().run()
            assert len(at.exception) == 0
            assert at.session_state["analysis_data"]["currency"] is None
            assert any("Currency: unavailable" in c.value for c in at.caption)

    def test_no_matching_companies_message(self):
        with patch("fetch.search_stocks", return_value=[]):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            at.sidebar.text_input[0].input("NoSuchCompanyXYZ")
            _search_btn(at).click().run()
            assert any("No matching equities found" in i.value for i in at.sidebar.info)
            assert _run_btn(at).disabled is True

    def test_search_rate_limit_not_cached_and_manual_fallback_works(self, sample_market_data):
        df, meta = sample_market_data
        with patch(
            "fetch.search_stocks",
            side_effect=[ProviderRateLimitError("Rate limit reached."), [{"symbol": "7203.T", "name": "Toyota Motor Corp", "exchange": "Tokyo Stock Exchange", "exchange_code": "JPX", "quote_type": "EQUITY"}]],
        ) as mock_search, patch("fetch.fetch_stock_data", return_value=(df, {"currency": "JPY", "symbol": "7203.T", "shortName": "Toyota", "exchange": "JPX"})), patch(
            "sentiment.get_sentiment", return_value=pd.DataFrame()
        ):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            at.sidebar.text_input[0].input("7203.T")
            _search_btn(at).click().run()
            assert any("Rate limit reached" in e.value for e in at.sidebar.error)

            # Retry same search -> because error was NOT cached, second call succeeds
            _search_btn(at).click().run()
            assert mock_search.call_count == 2
            assert at.session_state["selected_company"]["symbol"] == "7203.T"

            # Also verify manual ticker fallback works independently
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("7203.T").run()
            assert _run_btn(at).disabled is False
            _run_btn(at).click().run()
            assert at.session_state["analysis_data"]["symbol"] == "7203.T"
            assert at.session_state["analysis_data"]["currency"] == "JPY"

    def test_switching_selected_company_prevents_stale_results(self, sample_market_data):
        df, meta = sample_market_data
        results = [
            {"symbol": "AAPL", "name": "Apple Inc.", "exchange": "NASDAQ", "exchange_code": "NMS", "quote_type": "EQUITY"},
            {"symbol": "MSFT", "name": "Microsoft Corporation", "exchange": "NASDAQ", "exchange_code": "NMS", "quote_type": "EQUITY"},
        ]
        with patch("fetch.search_stocks", return_value=results), patch(
            "fetch.fetch_stock_data", return_value=(df, meta)
        ), patch("sentiment.get_sentiment", return_value=pd.DataFrame()):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            at.sidebar.text_input[0].input("Tech")
            _search_btn(at).click().run()
            at.sidebar.selectbox[0].select_index(0).run()  # Select AAPL
            _run_btn(at).click().run()
            assert any("AAPL" in s.value for s in at.subheader)

            # Switch dropdown selection to MSFT without clicking Run Analysis
            at.sidebar.selectbox[0].select_index(1).run()
            assert len(at.warning) >= 1
            assert any("MSFT" in w.value for w in at.warning)
            assert not any("Apple Inc. (AAPL)" in s.value for s in at.subheader)

    def test_insufficient_historical_data_runs_supported_sections_independently(self):
        # Newly listed stock with 25 days: Price, SMA-20, RSI-14 work; SMA-50, MACD, Backtest explain limitation
        short_dates = pd.date_range("2023-01-01", periods=25, freq="D")
        short_df = pd.DataFrame(
            {
                "Open": 100.0,
                "High": 105.0,
                "Low": 95.0,
                "Close": 100.0 + np.arange(25),
                "Volume": 1000,
            },
            index=short_dates,
        )
        meta = {"currency": "USD", "symbol": "NEWCO", "shortName": "NewCo Inc.", "exchange": "NASDAQ"}
        sentiment_df = pd.DataFrame(
            {
                "Headline": ["Great strong debut for NewCo"],
                "polarity": [0.6],
                "subjectivity": [0.5],
                "Sentiment": ["Positive"],
            }
        )
        with patch("fetch.fetch_stock_data", return_value=(short_df, meta)), patch(
            "sentiment.get_sentiment", return_value=sentiment_df
        ):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("NEWCO").run()
            _run_btn(at).click().run()

            assert len(at.exception) == 0
            assert at.session_state["analysis_data"] is not None
            # Analysis tab runs and explains SMA-50 / MACD shortage
            assert any("SMA (50) requires at least 50 trading days" in i.value for i in at.info)
            # Backtest tab explains 51-day requirement without blocking Analysis or Sentiment
            assert any("at least 51 trading days" in w.value for w in at.warning)
            # Sentiment tab still runs independently!
            assert any("Overall Sentiment" in s.value for s in at.success)

    def test_news_provider_failure_does_not_block_dashboard(self, sample_market_data):
        df, meta = sample_market_data
        with patch("fetch.fetch_stock_data", return_value=(df, meta)), patch(
            "sentiment.get_sentiment", side_effect=ProviderTimeoutError("News request timed out.")
        ):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("AAPL").run()
            _run_btn(at).click().run()

            assert len(at.exception) == 0
            assert any("AAPL" in s.value for s in at.subheader)
            assert any("News sentiment unavailable" in w.value for w in at.warning)

    def test_failed_market_fetch_and_empty_data_clear_state(self):
        with patch("fetch.fetch_stock_data", side_effect=ProviderTimeoutError("Timed out")):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("AAPL").run()
            _run_btn(at).click().run()
            assert any("Timed out" in e.value for e in at.error)
            assert at.session_state["analysis_data"] is None

        with patch("fetch.fetch_stock_data", return_value=(pd.DataFrame(), {})):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("INVALID999").run()
            _run_btn(at).click().run()
            assert any("No usable price data found" in e.value for e in at.error)
            assert at.session_state["analysis_data"] is None

    def test_app_invalid_date_stops_analysis(self):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
        manual_cb.check().run()
        manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
        manual_input.input("AAPL").run()

        today = date.today()
        yesterday = today - timedelta(days=1)
        at.sidebar.date_input[1].set_value(today)
        at.sidebar.date_input[0].set_value(yesterday)
        _run_btn(at).click().run()
        assert any("invalid date range" in e.value for e in at.error)
        assert at.session_state["analysis_data"] is None

    def test_app_initial_capital_recalculation(self, sample_market_data):
        df, meta = sample_market_data
        with patch("fetch.fetch_stock_data", return_value=(df, meta)), patch(
            "sentiment.get_sentiment", return_value=pd.DataFrame()
        ):
            at = AppTest.from_file("app.py", default_timeout=15)
            at.run()
            manual_cb = next(c for c in at.sidebar.checkbox if "manual" in c.label.lower())
            manual_cb.check().run()
            manual_input = next(t for t in at.sidebar.text_input if "Manual" in t.label)
            manual_input.input("AAPL").run()
            _run_btn(at).click().run()
            assert at.session_state["analysis_data"]["initial_capital"] == 100000.0

            at.sidebar.number_input[0].set_value(50000.0).run()
            assert len(at.exception) == 0
            assert at.session_state["analysis_data"]["initial_capital"] == 50000.0
            assert at.session_state["analysis_data"]["metrics"]["initial_capital"] == 50000.0
