"""Tests for src/scheduler.py."""

from datetime import datetime
from unittest.mock import MagicMock, patch
import pytz
import pytest

from src.config import Settings
from src.models import MarketItem, WeatherData
from src.scheduler import DashboardScheduler, execute_dashboard_job


@pytest.fixture
def dummy_settings():
    return Settings(
        schedule_hour=6,
        schedule_minute=30,
        schedule_timezone="America/New_York",
        telegram_bot_token="fake_token",
        telegram_chat_id="fake_chat",
    )


def test_execute_dashboard_job_success(dummy_settings):
    """Test full execution workflow with mock services."""
    mock_weather_svc = MagicMock()
    mock_weather_svc.fetch_weather.return_value = WeatherData(
        location="Norwood, MA",
        temperature=58.0,
        high=63.0,
        low=49.0,
        condition="Partly Cloudy",
    )

    mock_market_svc = MagicMock()
    mock_market_svc.fetch_all_markets.return_value = [
        MarketItem(
            name="Nifty 50",
            symbol="^NSEI",
            flag="🇮🇳",
            current=24850.0,
            percent_change=0.45,
            show_raw_int=True,
        )
    ]

    mock_telegram_svc = MagicMock()
    mock_telegram_svc.send_message.return_value = True

    report, text, success = execute_dashboard_job(
        settings=dummy_settings,
        weather_svc=mock_weather_svc,
        market_svc=mock_market_svc,
        telegram_svc=mock_telegram_svc,
        send_to_telegram=True,
    )

    assert success is True
    assert "☀️ Morning Dashboard" in text
    assert "Norwood, MA" in text
    assert "24,850 (+0.45%)" in text
    mock_telegram_svc.send_message.assert_called_once()


def test_execute_dashboard_job_partial_weather_failure(dummy_settings):
    """Test that when weather fails, the job continues and sends available market data."""
    mock_weather_svc = MagicMock()
    mock_weather_svc.fetch_weather.return_value = None

    mock_market_svc = MagicMock()
    mock_market_svc.fetch_all_markets.return_value = [
        MarketItem(
            name="Nasdaq",
            symbol="^IXIC",
            flag="🇺🇸",
            current=22320.0,
            percent_change=-0.22,
            show_raw_int=True,
        )
    ]

    mock_telegram_svc = MagicMock()
    mock_telegram_svc.send_message.return_value = True

    report, text, success = execute_dashboard_job(
        settings=dummy_settings,
        weather_svc=mock_weather_svc,
        market_svc=mock_market_svc,
        telegram_svc=mock_telegram_svc,
        send_to_telegram=True,
    )

    assert success is True
    assert "Weather\nData unavailable" in text
    assert "22,320 (-0.22%)" in text


def test_execute_dashboard_job_dry_run(dummy_settings):
    """Test execution when send_to_telegram is False."""
    mock_weather_svc = MagicMock()
    mock_weather_svc.fetch_weather.return_value = None
    mock_market_svc = MagicMock()
    mock_market_svc.fetch_all_markets.return_value = []
    mock_telegram_svc = MagicMock()

    report, text, success = execute_dashboard_job(
        settings=dummy_settings,
        weather_svc=mock_weather_svc,
        market_svc=mock_market_svc,
        telegram_svc=mock_telegram_svc,
        send_to_telegram=False,
    )

    assert success is False
    mock_telegram_svc.send_message.assert_not_called()


def test_dashboard_scheduler_configuration(dummy_settings):
    """Test scheduler initialization and next run time computation."""
    scheduler = DashboardScheduler(settings=dummy_settings, blocking=False)
    next_run = scheduler.get_next_run_time()

    assert next_run is not None
    assert next_run.hour == 6
    assert next_run.minute == 30
    assert "New_York" in str(next_run.tzinfo)

    scheduler.shutdown(wait=False)
