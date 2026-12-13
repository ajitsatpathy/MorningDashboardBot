"""Tests for src/market_service.py."""

from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from src.config import Settings
from src.market_service import MarketService
from src.models import MarketItem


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
