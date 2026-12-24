"""Tests for src/market_service.py."""

from unittest.mock import MagicMock, patch
import json
from pathlib import Path
import pandas as pd
import pytest

from src.config import Settings
from src.market_service import (
    FALLBACK_MARKET_DEFINITIONS,
    MarketService,
    load_market_definitions,
)
from src.models import MarketDefinition, MarketItem


@pytest.fixture
def dummy_settings():
    return Settings(
        max_retries=2,
        retry_backoff_sec=0.01,
    )


def test_query_ticker_with_history(dummy_settings):
    """Test price calculation when history has at least 2 days."""
    service = MarketService(settings=dummy_settings)

    dates = pd.date_range("2026-01-01", periods=3)
    df = pd.DataFrame({"Close": [100.0, 105.0, 110.25]}, index=dates)

    with patch("yfinance.Ticker") as mock_ticker_cls:
        mock_instance = MagicMock()
        mock_instance.history.return_value = df
        mock_ticker_cls.return_value = mock_instance

        curr, prev, chg, pct = service._query_ticker("TEST")
        assert curr == 110.25
        assert prev == 105.0
        assert chg == 5.25
        assert round(pct, 2) == 5.00


def test_query_ticker_fallback_to_fast_info(dummy_settings):
    """Test fallback to fast_info when history is empty."""
    service = MarketService(settings=dummy_settings)

    empty_df = pd.DataFrame(columns=["Close"])

    with patch("yfinance.Ticker") as mock_ticker_cls:
        mock_instance = MagicMock()
        mock_instance.history.return_value = empty_df
        fast_info = MagicMock()
        fast_info.last_price = 200.0
        fast_info.previous_close = 190.0
        mock_instance.fast_info = fast_info
        mock_ticker_cls.return_value = mock_instance

        curr, prev, chg, pct = service._query_ticker("TEST")
        assert curr == 200.0
        assert prev == 190.0
        assert chg == 10.0
        assert round(pct, 2) == 5.26


def test_fetch_single_market_success(dummy_settings):
    """Test single market fetch success path."""
    service = MarketService(settings=dummy_settings)

    item_def = {
        "name": "Nifty 50",
        "symbol": "^NSEI",
        "flag": "🇮🇳",
        "decimals": 0,
        "show_raw_int": True,
    }

    with patch.object(service, "_query_ticker", return_value=(25000.0, 24800.0, 200.0, 0.806)):
        item = service.fetch_single_market(item_def)
        assert item.name == "Nifty 50"
        assert item.is_available is True
        assert item.current == 25000.0
        assert item.change == 200.0
        assert item.percent_change == 0.806
        assert item.error is None


def test_fetch_single_market_retry_and_failure(dummy_settings):
    """Test that failure across retries produces an unavailable MarketItem rather than crashing."""
    service = MarketService(settings=dummy_settings)

    item_def = {
        "name": "Broken Ticker",
        "symbol": "BROKEN",
        "flag": "❌",
    }

    with patch.object(service, "_query_ticker", side_effect=Exception("API connection timeout")):
        item = service.fetch_single_market(item_def)
        assert item.name == "Broken Ticker"
        assert item.is_available is False
        assert item.current is None
        assert item.error is not None
        assert "API connection timeout" in item.error


def test_fetch_all_markets_partial_failure(dummy_settings):
    """Test that one failing asset does not prevent other assets from loading."""
    definitions = [
        {"name": "Good Asset", "symbol": "GOOD", "flag": "✅"},
        {"name": "Bad Asset", "symbol": "BAD", "flag": "❌"},
    ]
    service = MarketService(settings=dummy_settings, market_definitions=definitions)

    def fake_query(symbol):
        if symbol == "GOOD":
            return 100.0, 95.0, 5.0, 5.26
        raise RuntimeError("Network down for BAD")

    with patch.object(service, "_query_ticker", side_effect=fake_query):
        results = service.fetch_all_markets()
        assert len(results) == 2
        assert results[0].is_available is True
        assert results[0].current == 100.0
        assert results[1].is_available is False
        assert results[1].error is not None


def test_live_market_fetch_integration(dummy_settings):
    """Live integration test against Yahoo Finance for sample ticker (USD/INR)."""
    service = MarketService(
        settings=dummy_settings,
        market_definitions=[{"name": "USD/INR", "symbol": "INR=X", "flag": "💵", "decimals": 2}],
    )
    results = service.fetch_all_markets()
    assert len(results) == 1
    item = results[0]
    assert item.is_available is True
    assert item.current is not None and item.current > 0
    assert item.percent_change is not None


def test_load_market_definitions_default_file():
    """Verify that default definitions are loaded from tickers.json including Nifty and Sensex."""
    definitions = load_market_definitions()
    assert isinstance(definitions, list)
    assert len(definitions) >= 8

    names = [d["name"] for d in definitions]
    assert "Nifty 50" in names
    assert "Sensex" in names
    assert "Nasdaq" in names
    assert "USD/INR" in names
    assert "Gold" in names
    assert "Silver" in names

    # Verify Silver is positioned after Gold
    assert names.index("Silver") == names.index("Gold") + 1

    # Verify Nifty 50 and Sensex configuration details
    nifty = next(d for d in definitions if d["name"] == "Nifty 50")
    assert nifty["symbol"] == "^NSEI"
    assert nifty["flag"] == "🇮🇳"
    assert nifty["decimals"] == 0
    assert nifty["show_raw_int"] is True

    sensex = next(d for d in definitions if d["name"] == "Sensex")
    assert sensex["symbol"] == "^BSESN"
    assert sensex["flag"] == "🇮🇳"

    silver = next(d for d in definitions if d["name"] == "Silver")
    assert silver["symbol"] == "SI=F"
    assert silver["flag"] == "🥈"
    assert silver["decimals"] == 2
    assert silver["show_raw_int"] is False
    assert silver["prefix"] == "$"
    assert silver["unit"] == "/oz"

    gold_india = next(d for d in definitions if d["name"] == "Gold India")
    assert gold_india["symbol"] == "GOLD"
    assert gold_india["flag"] == "🇮🇳"
    assert gold_india["unit"] == "10g"

    silver_india = next(d for d in definitions if d["name"] == "Silver India")
    assert silver_india["symbol"] == "SILVER"
    assert silver_india["flag"] == "🇮🇳"
    assert silver_india["unit"] == "1kg"


def test_load_market_definitions_custom_file(tmp_path):
    """Test loading ticker definitions from a custom valid JSON file."""
    custom_tickers = [
        {"name": "Custom Index", "symbol": "CUST", "flag": "🌐", "decimals": 1, "show_raw_int": False, "prefix": "", "unit": ""},
        {"name": "Test Crypto", "symbol": "BTC-USD", "flag": "🪙", "decimals": 2, "show_raw_int": False, "prefix": "$", "unit": ""},
    ]
    file_path = tmp_path / "custom_tickers.json"
    file_path.write_text(json.dumps(custom_tickers), encoding="utf-8")

    definitions = load_market_definitions(file_path)
    assert len(definitions) == 2
    assert definitions[0]["name"] == "Custom Index"
    assert definitions[1]["symbol"] == "BTC-USD"


def test_load_market_definitions_missing_file_fallback(tmp_path):
    """Test that a missing file falls back gracefully to FALLBACK_MARKET_DEFINITIONS."""
    non_existent = tmp_path / "does_not_exist.json"
    definitions = load_market_definitions(non_existent)
    assert len(definitions) == len(FALLBACK_MARKET_DEFINITIONS)
    names = [d["name"] for d in definitions]
    assert "Nifty 50" in names
    assert "Sensex" in names


def test_load_market_definitions_invalid_json_fallback(tmp_path):
    """Test fallback when JSON syntax is corrupted or not a list."""
    corrupted_file = tmp_path / "corrupt.json"
    corrupted_file.write_text("{not valid json}", encoding="utf-8")

    definitions = load_market_definitions(corrupted_file)
    assert len(definitions) == len(FALLBACK_MARKET_DEFINITIONS)

    not_a_list = tmp_path / "not_list.json"
    not_a_list.write_text(json.dumps({"key": "value"}), encoding="utf-8")
    definitions2 = load_market_definitions(not_a_list)
    assert len(definitions2) == len(FALLBACK_MARKET_DEFINITIONS)


def test_load_market_definitions_skips_invalid_item(tmp_path):
    """Test that invalid entries in the JSON list are skipped while valid ones are preserved."""
    mixed_content = [
        {"name": "Valid Ticker", "symbol": "VALID", "flag": "✅"},
        "not a dict entry",
        {"missing_symbol": "Oops"},  # Missing required symbol
        {"name": "Another Valid", "symbol": "VALID2"},
    ]
    file_path = tmp_path / "mixed.json"
    file_path.write_text(json.dumps(mixed_content), encoding="utf-8")

    definitions = load_market_definitions(file_path)
    assert len(definitions) == 2
    assert definitions[0]["name"] == "Valid Ticker"
    assert definitions[1]["name"] == "Another Valid"


def test_market_service_init_with_tickers_file(tmp_path, dummy_settings):
    """Test MarketService initialization with a specific tickers_file."""
    custom_tickers = [
        {"name": "Custom Ticker", "symbol": "CTK", "flag": "📊"},
    ]
    file_path = tmp_path / "custom.json"
    file_path.write_text(json.dumps(custom_tickers), encoding="utf-8")

    service = MarketService(settings=dummy_settings, tickers_file=file_path)
    assert len(service.market_definitions) == 1
    assert service.market_definitions[0]["name"] == "Custom Ticker"
    assert service.market_definitions[0]["symbol"] == "CTK"


def test_market_service_fetch_with_market_definition_model(dummy_settings):
    """Test fetch_single_market when passed a MarketDefinition instance directly."""
    service = MarketService(settings=dummy_settings)
    market_def = MarketDefinition(
        name="Sensex",
        symbol="^BSESN",
        flag="🇮🇳",
        decimals=0,
        show_raw_int=True,
    )

    with patch.object(service, "_query_ticker", return_value=(81000.0, 80000.0, 1000.0, 1.25)):
        item = service.fetch_single_market(market_def)
        assert item.name == "Sensex"
        assert item.is_available is True
        assert item.current == 81000.0
        assert item.change == 1000.0


def test_fetch_single_market_mcx_exchange(dummy_settings):
    """Test fetch_single_market with exchange='MCX' calls _query_mcx_commodity and sets INR prefix."""
    service = MarketService(settings=dummy_settings)
    item_def = {
        "name": "Gold India",
        "symbol": "GOLD",
        "flag": "🇮🇳",
        "exchange": "MCX",
        "currency": "INR",
        "unit": "10g",
    }

    with patch.object(service, "_query_mcx_commodity", return_value=(125755.0, 127073.0, -1318.0, -1.04)):
        item = service.fetch_single_market(item_def)
        assert item.name == "Gold India"
        assert item.symbol == "GOLD"
        assert item.exchange == "MCX"
        assert item.currency == "INR"
        assert item.prefix == "₹"
        assert item.is_available is True
        assert item.current == 125755.0
        assert item.change == -1318.0
        assert item.percent_change == -1.04


def test_query_mcx_commodity_html_parsing(dummy_settings):
    """Test _query_mcx_commodity parses commodityPrice, previousClosePrice, and perChng correctly."""
    service = MarketService(settings=dummy_settings)
    mock_html = (
        '<html><body>'
        '<span class="commodityPrice">125,755.0</span>'
        '<span class="data previousClosePrice">127,073.00</span>'
        '<span class="data perChng">-1318.00 (-1.04%)</span>'
        '</body></html>'
    )

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = mock_html

    with patch("requests.get", return_value=mock_resp):
        curr, prev, chg, pct = service._query_mcx_commodity("GOLD")
        assert curr == 125755.0
        assert prev == 127073.0
        assert chg == -1318.0
        assert pct == -1.04


def test_query_mcx_commodity_failure_raises(dummy_settings):
    """Test _query_mcx_commodity raises ValueError when all sources fail."""
    service = MarketService(settings=dummy_settings)
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    mock_resp.text = "Not Found"

    with patch("requests.get", return_value=mock_resp):
        with pytest.raises(ValueError, match="No valid price data found for MCX commodity"):
            service._query_mcx_commodity("UNKNOWN")


def test_query_ticker_drops_trailing_nan_premarket_row(dummy_settings):
    """Test that trailing NaN Close rows (common pre-market in yfinance) are dropped."""
    service = MarketService(settings=dummy_settings)

    dates = pd.date_range("2026-12-21", periods=3)
    df = pd.DataFrame({"Close": [6000.0, 6060.0, float("nan")]}, index=dates)

    with patch("yfinance.Ticker") as mock_ticker_cls:
        mock_instance = MagicMock()
        mock_instance.history.return_value = df
        mock_ticker_cls.return_value = mock_instance

        curr, prev, chg, pct = service._query_ticker("^GSPC")
        assert curr == 6060.0
        assert prev == 6000.0
        assert chg == 60.0
        assert round(pct, 2) == 1.00


def test_query_ticker_all_nan_history_falls_back_to_fast_info(dummy_settings):
    """Test fallback to fast_info when all Close values in history are NaN."""
    service = MarketService(settings=dummy_settings)

    dates = pd.date_range("2026-12-22", periods=2)
    df = pd.DataFrame({"Close": [float("nan"), float("nan")]}, index=dates)

    with patch("yfinance.Ticker") as mock_ticker_cls:
        mock_instance = MagicMock()
        mock_instance.history.return_value = df
        fast_info = MagicMock()
        fast_info.last_price = 43500.0
        fast_info.previous_close = 43000.0
        mock_instance.fast_info = fast_info
        mock_ticker_cls.return_value = mock_instance

        curr, prev, chg, pct = service._query_ticker("^DJI")
        assert curr == 43500.0
        assert prev == 43000.0
        assert chg == 500.0
        assert round(pct, 2) == 1.16


def test_query_ticker_all_nan_raises_when_fast_info_also_nan(dummy_settings):
    """Test ValueError is raised when both history and fast_info only provide NaN."""
    service = MarketService(settings=dummy_settings)

    dates = pd.date_range("2026-12-22", periods=2)
    df = pd.DataFrame({"Close": [float("nan"), float("nan")]}, index=dates)

    with patch("yfinance.Ticker") as mock_ticker_cls:
        mock_instance = MagicMock()
        mock_instance.history.return_value = df
        fast_info = MagicMock()
        fast_info.last_price = float("nan")
        fast_info.previous_close = float("nan")
        mock_instance.fast_info = fast_info
        mock_ticker_cls.return_value = mock_instance

        with pytest.raises(ValueError, match="No valid price data returned by yfinance"):
            service._query_ticker("^IXIC")


def test_fetch_single_market_rejects_nan_tuple(dummy_settings):
    """Test fetch_single_market treats non-finite query output as a failed fetch."""
    service = MarketService(settings=dummy_settings)
    item_def = {
        "name": "S&P 500",
        "symbol": "^GSPC",
        "flag": "🇺🇸",
        "show_raw_int": True,
    }

    with patch.object(
        service,
        "_query_ticker",
        return_value=(float("nan"), 6000.0, float("nan"), float("nan")),
    ):
        item = service.fetch_single_market(item_def)
        assert item.is_available is False
        assert item.current is None
        assert item.error is not None
        assert "Non-finite price data" in item.error


