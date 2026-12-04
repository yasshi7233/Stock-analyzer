from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from fetch import (
    ProviderConnectionError,
    ProviderRateLimitError,
    ProviderServiceError,
    ProviderTimeoutError,
    display_summary,
    fetch_stock_data,
    search_stocks,
)


@pytest.fixture
def sample_ohlcv_df():
    dates = pd.date_range("2023-01-01", periods=10, freq="D")
    return pd.DataFrame(
        {
            "Open": [100.0 + i for i in range(10)],
            "High": [105.0 + i for i in range(10)],
            "Low": [95.0 + i for i in range(10)],
            "Close": [102.0 + i for i in range(10)],
            "Volume": [1000000 + (i * 1000) for i in range(10)],
        },
        index=dates,
    )


class TestSearchStocks:
    def test_search_empty_query_returns_empty_without_api_call(self):
        with patch("fetch.yf.Search") as mock_search:
            assert search_stocks("") == []
            assert search_stocks("   ") == []
            assert search_stocks(None) == []
            mock_search.assert_not_called()

    @patch("fetch.yf.Search")
    def test_search_by_company_name_filters_equities(self, mock_search):
        mock_instance = MagicMock()
        mock_instance.quotes = [
            {
                "symbol": "AAPL",
                "shortname": "Apple Inc.",
                "longname": "Apple Inc.",
                "quoteType": "EQUITY",
                "exchange": "NMS",
                "exchDisp": "NASDAQ",
            },
            {
                "symbol": "SAAPL=F",
                "shortname": "Apple Single Stock Futures",
                "quoteType": "FUTURE",
                "exchange": "CME",
                "exchDisp": "Chicago Mercantile Exchange",
            },
            {
                "symbol": "APLE",
                "shortname": "Apple Hospitality REIT, Inc.",
                "longname": "Apple Hospitality REIT, Inc.",
                "quoteType": "EQUITY",
                "exchange": "NYQ",
                "exchDisp": "NYSE",
            },
        ]
        mock_search.return_value = mock_instance

        results = search_stocks("Apple")
        assert len(results) == 2
        assert results[0]["symbol"] == "AAPL"
        assert results[0]["name"] == "Apple Inc."
        assert results[0]["exchange"] == "NASDAQ"
        assert results[1]["symbol"] == "APLE"
        assert all(r["quote_type"] == "EQUITY" for r in results)
        mock_search.assert_called_once()
        assert mock_search.call_args.kwargs["enable_fuzzy_query"] is True

    @patch("fetch.yf.Search")
    def test_search_partial_name_and_multiple_similar_companies(self, mock_search):
        mock_instance = MagicMock()
        mock_instance.quotes = [
            {
                "symbol": "TCS.NS",
                "shortname": "TATA CONSULTANCY SERV LT",
                "longname": "Tata Consultancy Services Limited",
                "quoteType": "EQUITY",
                "exchange": "NSI",
                "exchDisp": "NSE",
            },
            {
                "symbol": "TATASTEEL.NS",
                "shortname": "TATA STEEL LIMITED",
                "longname": "Tata Steel Limited",
                "quoteType": "EQUITY",
                "exchange": "NSI",
                "exchDisp": "NSE",
            },
            {
                "symbol": "TATAPOWER.NS",
                "shortname": "TATA POWER CO LTD",
                "quoteType": "EQUITY",
                "exchange": "NSI",
                "exchDisp": "NSE",
            },
        ]
        mock_search.return_value = mock_instance

        results = search_stocks("  Tata  ")
        assert len(results) == 3
        assert [r["symbol"] for r in results] == ["TCS.NS", "TATASTEEL.NS", "TATAPOWER.NS"]
        assert results[2]["name"] == "TATA POWER CO LTD"

    @patch("fetch.yf.Search")
    def test_search_indian_nse_bse_and_international_tickers(self, mock_search):
        mock_instance = MagicMock()
        mock_instance.quotes = [
            {
                "symbol": "INFY.NS",
                "longname": "Infosys Limited",
                "quoteType": "EQUITY",
                "exchange": "NSI",
                "exchDisp": "NSE",
            },
            {
                "symbol": "INFY.BO",
                "longname": "Infosys Limited",
                "quoteType": "EQUITY",
                "exchange": "BSE",
                "exchDisp": "Bombay",
            },
            {
                "symbol": "7203.T",
                "longname": "Toyota Motor Corporation",
                "quoteType": "EQUITY",
                "exchange": "JPX",
                "exchDisp": "Tokyo Stock Exchange",
            },
        ]
        mock_search.return_value = mock_instance

        results = search_stocks("Infosys")
        assert results[0]["symbol"] == "INFY.NS"
        assert results[1]["symbol"] == "INFY.BO"
        assert results[2]["symbol"] == "7203.T"

    @patch("fetch.yf.Search")
    def test_search_deduplicates_and_handles_missing_metadata(self, mock_search):
        mock_instance = MagicMock()
        mock_instance.quotes = [
            {"symbol": "XYZ.NS", "quoteType": "EQUITY"},  # missing name & exchange
            {
                "symbol": "xyz.ns",  # duplicate differing only by case, has metadata
                "longname": "XYZ India Ltd",
                "exchDisp": "NSE",
                "exchange": "NSI",
                "quoteType": "EQUITY",
            },
            {"quoteType": "EQUITY"},  # missing symbol entirely -> skipped
            "malformed_entry",
        ]
        mock_search.return_value = mock_instance

        results = search_stocks("XYZ")
        assert len(results) == 1
        assert results[0]["symbol"] == "XYZ.NS"
        assert results[0]["name"] == "XYZ India Ltd"
        assert results[0]["exchange"] == "NSE"
        assert results[0]["exchange_code"] == "NSI"

    @patch("fetch.yf.Search")
    def test_search_no_matches_returns_empty_list(self, mock_search):
        mock_instance = MagicMock()
        mock_instance.quotes = []
        mock_search.return_value = mock_instance

        assert search_stocks("NonExistentCompany12345") == []

    @patch("fetch.yf.Search")
    def test_search_provider_errors_raise_typed_exceptions(self, mock_search):
        mock_search.side_effect = TimeoutError("Request timed out")
        with pytest.raises(ProviderTimeoutError):
            search_stocks("Apple")

        mock_search.side_effect = RuntimeError("HTTP 429 Too Many Requests")
        with pytest.raises(ProviderRateLimitError):
            search_stocks("Apple")

        mock_search.side_effect = ConnectionError("Network unreachable")
        with pytest.raises(ProviderConnectionError):
            search_stocks("Apple")

        mock_search.side_effect = ValueError("Malformed JSON from Yahoo")
        with pytest.raises(ProviderServiceError):
            search_stocks("Apple")


class TestFetchStockData:
    @patch("fetch.yf.Ticker")
    def test_fetch_stock_data_with_date_range(self, mock_ticker_cls, sample_ohlcv_df):
        mock_stock = MagicMock()
        mock_stock.history.return_value = sample_ohlcv_df.copy()
        mock_stock.fast_info.currency = "USD"
        mock_ticker_cls.return_value = mock_stock

        df, metadata = fetch_stock_data("  aapl  ", start="2023-01-01", end="2023-01-10")

        mock_ticker_cls.assert_called_once_with("AAPL")
        mock_stock.history.assert_called_once_with(start="2023-01-01", end="2023-01-10", auto_adjust=False)
        assert not df.empty
        assert len(df) == 10
        assert metadata["currency"] == "USD"
        assert metadata["symbol"] == "AAPL"

    @patch("fetch.yf.Ticker")
    def test_fetch_stock_data_with_period(self, mock_ticker_cls, sample_ohlcv_df):
        mock_stock = MagicMock()
        mock_stock.history.return_value = sample_ohlcv_df.copy()
        mock_stock.fast_info.currency = "INR"
        mock_ticker_cls.return_value = mock_stock

        df, metadata = fetch_stock_data("RELIANCE.NS", period="6mo")

        mock_stock.history.assert_called_once_with(period="6mo", auto_adjust=False)
        assert len(df) == 10
        assert metadata["currency"] == "INR"

    @patch("fetch.yf.Ticker")
    def test_fetch_missing_currency_does_not_fabricate_usd(self, mock_ticker_cls, sample_ohlcv_df):
        mock_stock = MagicMock()
        mock_stock.history.return_value = sample_ohlcv_df.copy()
        mock_stock.fast_info.currency = None
        mock_stock.fast_info.exchange = None
        mock_stock.info = {}
        mock_ticker_cls.return_value = mock_stock

        df, metadata = fetch_stock_data("7203.T")
        assert not df.empty
        assert metadata["currency"] is None

    @patch("fetch.yf.download")
    @patch("fetch.yf.Ticker")
    def test_fetch_fallback_to_download_when_history_empty(
        self, mock_ticker_cls, mock_download, sample_ohlcv_df
    ):
        mock_stock = MagicMock()
        mock_stock.history.return_value = pd.DataFrame()
        mock_ticker_cls.return_value = mock_stock
        mock_download.return_value = sample_ohlcv_df.copy()

        df, metadata = fetch_stock_data("MSFT", period="1y")

        mock_download.assert_called_once()
        assert not df.empty
        assert len(df) == 10

    @patch("fetch.yf.download")
    @patch("fetch.yf.Ticker")
    def test_fetch_returns_empty_when_all_fail(self, mock_ticker_cls, mock_download):
        mock_stock = MagicMock()
        mock_stock.history.return_value = pd.DataFrame()
        mock_ticker_cls.return_value = mock_stock
        mock_download.return_value = pd.DataFrame()

        df, metadata = fetch_stock_data("NONEXISTENT")

        assert df.empty
        assert metadata["symbol"] == "NONEXISTENT"

    @patch("fetch.yf.Ticker")
    def test_fetch_provider_timeout_and_rate_limit_raise(self, mock_ticker_cls):
        mock_stock = MagicMock()
        mock_stock.history.side_effect = TimeoutError("Read timed out")
        mock_ticker_cls.return_value = mock_stock

        with pytest.raises(ProviderTimeoutError):
            fetch_stock_data("AAPL")

        mock_stock.history.side_effect = RuntimeError("Too Many Requests (429)")
        with pytest.raises(ProviderRateLimitError):
            fetch_stock_data("AAPL")

    @patch("fetch.yf.Ticker")
    def test_fetch_missing_required_columns(self, mock_ticker_cls):
        mock_stock = MagicMock()
        # Missing 'Volume'
        mock_stock.history.return_value = pd.DataFrame(
            {"Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0]}
        )
        mock_ticker_cls.return_value = mock_stock

        df, metadata = fetch_stock_data("INCOMPLETE")
        assert df.empty

    @patch("fetch.yf.Ticker")
    def test_fetch_tz_localization(self, mock_ticker_cls):
        # Create timezone-aware index
        tz_dates = pd.date_range("2023-01-01", periods=5, freq="D", tz="America/New_York")
        tz_df = pd.DataFrame(
            {
                "Open": [100.0] * 5,
                "High": [105.0] * 5,
                "Low": [95.0] * 5,
                "Close": [102.0] * 5,
                "Volume": [1000] * 5,
            },
            index=tz_dates,
        )
        mock_stock = MagicMock()
        mock_stock.history.return_value = tz_df
        mock_ticker_cls.return_value = mock_stock

        df, _ = fetch_stock_data("TZTEST")
        assert df.index.tz is None

    @patch("fetch.yf.download")
    @patch("fetch.yf.Ticker")
    def test_fetch_multiindex_columns_flattening(
        self, mock_ticker_cls, mock_download, sample_ohlcv_df
    ):
        mock_stock = MagicMock()
        mock_stock.history.return_value = pd.DataFrame()
        mock_ticker_cls.return_value = mock_stock

        # Create multi-index columns like yf.download sometimes returns
        multi_cols = pd.MultiIndex.from_tuples(
            [(c, "AAPL") for c in ["Open", "High", "Low", "Close", "Volume"]]
        )
        multi_df = sample_ohlcv_df.copy()
        multi_df.columns = multi_cols
        mock_download.return_value = multi_df

        df, _ = fetch_stock_data("AAPL")
        assert not df.empty
        assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]

    @patch("fetch.yf.Ticker")
    def test_fetch_fallback_info_when_fast_info_missing(self, mock_ticker_cls, sample_ohlcv_df):
        mock_stock = MagicMock(spec=["history", "info"])
        mock_stock.history.return_value = sample_ohlcv_df.copy()
        mock_stock.info = {"currency": "EUR", "shortName": "Euro Stock", "fullExchangeName": "XETRA"}
        mock_ticker_cls.return_value = mock_stock

        df, metadata = fetch_stock_data("EURO")
        assert metadata["currency"] == "EUR"
        assert metadata["shortName"] == "Euro Stock"
        assert metadata["exchange"] == "XETRA"


class TestDisplaySummary:
    def test_display_summary_with_data(self, sample_ohlcv_df, capsys):
        display_summary(sample_ohlcv_df, "AAPL", "USD")
        captured = capsys.readouterr().out
        assert "Summary for AAPL" in captured
        assert "Total trading days: 10" in captured
        assert "USD" in captured

    def test_display_summary_without_currency(self, sample_ohlcv_df, capsys):
        display_summary(sample_ohlcv_df, "7203.T", None)
        captured = capsys.readouterr().out
        assert "Summary for 7203.T" in captured
        assert "None" not in captured

    def test_display_summary_empty(self, capsys):
        display_summary(pd.DataFrame(), "AAPL")
        captured = capsys.readouterr().out
        assert "No data available for AAPL" in captured
