"""Tests for src/main.py."""

from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from src.config import Settings
from src.main import parse_arguments, run_bot


def test_parse_arguments():
    """Test CLI argument combinations."""
    assert parse_arguments([]).run_now is False
    assert parse_arguments([]).dry_run is False
    assert parse_arguments([]).test_telegram is False

    assert parse_arguments(["--dry-run"]).dry_run is True
    assert parse_arguments(["--now"]).run_now is True
    assert parse_arguments(["--run-once"]).run_now is True
    assert parse_arguments(["--test-telegram"]).test_telegram is True


def test_run_bot_dry_run(capsys):
    """Test running in dry-run mode prints the formatted output."""
    with patch("src.main.execute_dashboard_job") as mock_exec:
        mock_exec.return_value = (
            MagicMock(),
            "☀️ Morning Dashboard\n\n📍 Norwood, MA\n\n🌤 Weather\nTemperature: 58°F",
            False,
        )
        exit_code = run_bot(["--dry-run"])
        assert exit_code == 0
        captured = capsys.readouterr()
        assert "SAMPLE TELEGRAM OUTPUT (DRY RUN)" in captured.out
        assert "Morning Dashboard" in captured.out


def test_run_bot_test_telegram_missing_creds(capsys, tmp_path):
    """Test --test-telegram when credentials are missing."""
    cfg = Settings(
        telegram_bot_token="",
        telegram_chat_id="",
        log_file=tmp_path / "test.log",
    )
    with patch("src.main.get_settings", return_value=cfg):
        exit_code = run_bot(["--test-telegram"])
        assert exit_code == 1
        captured = capsys.readouterr()
        assert "Missing required Telegram environment variable" in captured.err


def test_run_bot_test_telegram_success(capsys, tmp_path):
    """Test --test-telegram when connection succeeds."""
    cfg = Settings(
        telegram_bot_token="fake:token",
        telegram_chat_id="12345",
        log_file=tmp_path / "test.log",
    )
    with patch("src.main.get_settings", return_value=cfg), \
         patch("src.main.TelegramService") as mock_tg_cls:
        tg_inst = MagicMock()
        tg_inst.test_connection.return_value = (True, "Connected successfully! @TestBot")
        mock_tg_cls.return_value = tg_inst

        exit_code = run_bot(["--test-telegram"])
        assert exit_code == 0
        captured = capsys.readouterr()
        assert "Connected successfully! @TestBot" in captured.out


def test_run_bot_now_success(tmp_path):
    """Test --now executes and succeeds."""
    cfg = Settings(
        telegram_bot_token="fake:token",
        telegram_chat_id="12345",
        log_file=tmp_path / "test.log",
    )
    with patch("src.main.get_settings", return_value=cfg), \
         patch("src.main.execute_dashboard_job") as mock_exec:
        mock_exec.return_value = (MagicMock(), "Sample text", True)

        exit_code = run_bot(["--now"])
        assert exit_code == 0


def test_parse_arguments_env_options():
    """Test environment-related CLI arguments."""
    args = parse_arguments(["--env-file", ".env.dev"])
    assert args.env_file == ".env.dev"

    args = parse_arguments(["-e", ".env.prod"])
    assert args.env_file == ".env.prod"

    args = parse_arguments(["--env", "dev"])
    assert args.env_name == "dev"

    args = parse_arguments(["--choose-env"])
    assert args.choose_env is True

    args = parse_arguments(["--select-env"])
    assert args.choose_env is True


def test_prompt_choose_env_single_file(tmp_path):
    """Test prompt_choose_env auto-selects when only one file is present."""
    from src.main import prompt_choose_env

    single = tmp_path / ".env"
    single.write_text("FOO=1\n")

    chosen = prompt_choose_env(base_dir=tmp_path)
    assert chosen == single


def test_prompt_choose_env_user_selection(tmp_path, monkeypatch):
    """Test interactive selection choosing by number, enter (default), and name."""
    from src.main import prompt_choose_env

    prod = tmp_path / ".env"
    prod.write_text("FOO=prod\n")
    dev = tmp_path / ".env.dev"
    dev.write_text("FOO=dev\n")

    # Select item 2 (.env.dev)
    monkeypatch.setattr("builtins.input", lambda prompt="": "2")
    assert prompt_choose_env(base_dir=tmp_path) == dev

    # Empty input (Enter) defaults to .env
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    assert prompt_choose_env(base_dir=tmp_path) == prod

    # Type name directly e.g. 'dev'
    monkeypatch.setattr("builtins.input", lambda prompt="": "dev")
    assert prompt_choose_env(base_dir=tmp_path) == dev


def test_run_bot_invalid_env_file(capsys):
    """Test run_bot exits with error when an invalid env file is specified."""
    exit_code = run_bot(["--env-file", "nonexistent_file.env", "--dry-run"])
    assert exit_code == 1
    captured = capsys.readouterr()
    assert "Configuration Error" in captured.err or "not found" in captured.err


def test_run_bot_set_env(capsys, tmp_path, monkeypatch):
    """Test --set-env updates app_config.json successfully."""
    from src.config import load_app_config
    cfg_file = tmp_path / "app_config.json"
    monkeypatch.setattr("src.config.DEFAULT_APP_CONFIG_FILE", cfg_file)
    monkeypatch.setattr("src.main.set_active_env_in_config", lambda env: cfg_file.write_text(f'{{"active_env": "{env}"}}\n'))

    exit_code = run_bot(["--set-env", "dev"])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Updated active environment to 'dev'" in captured.out


