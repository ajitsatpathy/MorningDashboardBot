"""Tests for src/config.py."""

import os
from pathlib import Path
import pytest
from src.config import Settings, get_settings, setup_logging


def test_settings_defaults():
    """Test default values of Settings."""
    settings = Settings()
    assert settings.weather_location == "Norwood, MA"
    assert settings.schedule_hour == 6
    assert settings.schedule_minute == 30
    assert settings.schedule_timezone == "America/New_York"
    assert settings.log_level == "INFO"
    assert settings.max_retries == 3


def test_settings_from_env(monkeypatch):
    """Test environment variable overrides in Settings."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:ABC-DEF")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "987654321")
    monkeypatch.setenv("WEATHER_API_KEY", "test_weather_key")
    monkeypatch.setenv("WEATHER_LOCATION", "Norwood, Massachusetts")
    monkeypatch.setenv("SCHEDULE_HOUR", "7")
    monkeypatch.setenv("SCHEDULE_MINUTE", "15")

    settings = Settings()
    assert settings.telegram_bot_token == "123456:ABC-DEF"
    assert settings.telegram_chat_id == "987654321"
    assert settings.weather_api_key == "test_weather_key"
    assert settings.weather_location == "Norwood, Massachusetts"
    assert settings.schedule_hour == 7
    assert settings.schedule_minute == 15


def test_validate_telegram_success(monkeypatch):
    """Test validation succeeds when telegram vars are provided."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "dummy_token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "dummy_chat_id")
    settings = Settings()
    settings.validate_telegram()  # Should not raise


def test_validate_telegram_failure(monkeypatch):
    """Test validation fails when telegram vars are missing."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "")
    settings = Settings()
    with pytest.raises(ValueError, match="Missing required Telegram environment variable"):
        settings.validate_telegram()


def test_setup_logging(tmp_path):
    """Test logger creation and file logging."""
    log_file = tmp_path / "test.log"
    logger = setup_logging(log_file=log_file, log_level="DEBUG")
    logger.info("Hello logger")

    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "Hello logger" in content


def test_settings_tickers_file(monkeypatch, tmp_path):
    """Test default and custom tickers_file configuration."""
    from src.config import DEFAULT_TICKERS_FILE

    default_settings = Settings()
    assert default_settings.tickers_file == DEFAULT_TICKERS_FILE

    custom_path = tmp_path / "custom_tickers.json"
    monkeypatch.setenv("TICKERS_FILE", str(custom_path))
    custom_settings = Settings()
    assert custom_settings.tickers_file == custom_path

