"""Tests for src/config.py."""

import os
from pathlib import Path
import pytest
from src.config import Settings, get_settings, setup_logging


def test_settings_defaults(monkeypatch):
    """Test default values of Settings."""
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.delenv("MAX_RETRIES", raising=False)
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


def test_validate_telegram_rejects_placeholders(monkeypatch):
    """Test validation fails when telegram vars contain unedited template placeholders."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "your_dev_bot_token_here")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "your_dev_chat_id_or_channel_here")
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

    monkeypatch.delenv("TICKERS_FILE", raising=False)
    default_settings = Settings()
    assert default_settings.tickers_file == DEFAULT_TICKERS_FILE

    custom_path = tmp_path / "custom_tickers.json"
    monkeypatch.setenv("TICKERS_FILE", str(custom_path))
    custom_settings = Settings()
    assert custom_settings.tickers_file == custom_path


def test_find_available_env_files(tmp_path):
    """Test finding valid .env files while excluding templates and backups."""
    from src.config import find_available_env_files

    (tmp_path / ".env").write_text("FOO=1")
    (tmp_path / ".env.dev").write_text("FOO=dev")
    (tmp_path / ".env.example").write_text("FOO=example")
    (tmp_path / ".env.dev.example").write_text("FOO=dev_example")
    (tmp_path / ".env.bak").write_text("FOO=bak")

    found = find_available_env_files(base_dir=tmp_path)
    names = [f.name for f in found]
    assert ".env" in names
    assert ".env.dev" in names
    assert ".env.example" not in names
    assert ".env.dev.example" not in names
    assert ".env.bak" not in names


def test_resolve_env_file_explicit_and_shorthand(tmp_path, monkeypatch):
    """Test resolving env file by explicit path and shorthand name."""
    from src.config import resolve_env_file

    dev_env = tmp_path / ".env.dev"
    dev_env.write_text("SCHEDULE_HOUR=8\n")
    prod_env = tmp_path / ".env"
    prod_env.write_text("SCHEDULE_HOUR=6\n")

    # Explicit path
    assert resolve_env_file(env_file=str(dev_env)) == dev_env.resolve()

    # Shorthand name
    assert resolve_env_file(env_name="dev", base_dir=tmp_path) == dev_env.resolve()
    assert resolve_env_file(env_name="prod", base_dir=tmp_path) == prod_env.resolve()

    # Missing file raises FileNotFoundError
    with pytest.raises(FileNotFoundError):
        resolve_env_file(env_file=tmp_path / ".env.missing")

    with pytest.raises(FileNotFoundError):
        resolve_env_file(env_name="staging", base_dir=tmp_path)


def test_resolve_env_file_from_env_vars(tmp_path, monkeypatch):
    """Test resolving env file via ENV_FILE and APP_ENV environment variables."""
    from src.config import resolve_env_file

    dev_env = tmp_path / ".env.dev"
    dev_env.write_text("FOO=dev\n")

    monkeypatch.setenv("ENV_FILE", str(dev_env))
    assert resolve_env_file(base_dir=tmp_path) == dev_env.resolve()

    monkeypatch.delenv("ENV_FILE", raising=False)
    monkeypatch.setenv("APP_ENV", "dev")
    assert resolve_env_file(base_dir=tmp_path) == dev_env.resolve()


def test_get_settings_with_custom_env_file(tmp_path):
    """Test get_settings properly loads values from a specified env file."""
    custom_env = tmp_path / ".env.custom"
    custom_env.write_text("WEATHER_LOCATION=Boston, MA\nSCHEDULE_HOUR=9\n")

    settings = get_settings(env_file=custom_env, reload=True)
    assert settings.weather_location == "Boston, MA"
    assert settings.schedule_hour == 9
    assert settings.loaded_env_file == custom_env.resolve()


def test_app_config_json_resolution(tmp_path, monkeypatch):
    """Test reading active_env from app_config.json."""
    import json
    from src.config import (
        load_app_config,
        resolve_env_file,
        save_app_config,
        set_active_env_in_config,
    )

    dev_env = tmp_path / ".env.dev"
    dev_env.write_text("FOO=dev\n")
    prod_env = tmp_path / ".env"
    prod_env.write_text("FOO=prod\n")

    cfg_file = tmp_path / "app_config.json"
    save_app_config({"active_env": "dev"}, config_path=cfg_file)
    assert load_app_config(cfg_file) == {"active_env": "dev"}

    # Resolve using app_config.json
    assert resolve_env_file(base_dir=tmp_path) == dev_env.resolve()

    # Update active_env in config to prod
    set_active_env_in_config("prod", config_path=cfg_file)
    assert load_app_config(cfg_file) == {"active_env": "prod"}
    assert resolve_env_file(base_dir=tmp_path) == prod_env.resolve()



