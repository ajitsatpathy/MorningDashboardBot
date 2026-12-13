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
