"""Tests for src/telegram_service.py."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, InvalidToken, NetworkError, RetryAfter

from src.config import Settings
from src.telegram_service import TelegramService


@pytest.fixture
def dummy_settings():
    return Settings(
        telegram_bot_token="123456:FAKE_TOKEN",
        telegram_chat_id="987654321",
        max_retries=2,
        retry_backoff_sec=0.01,
    )


def test_send_message_async_success(dummy_settings):
    """Test successful message sending."""
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(return_value=True)

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("Test Dashboard Message"))

    assert success is True
    mock_bot.send_message.assert_awaited_once_with(
        chat_id="987654321",
        text="Test Dashboard Message",
        parse_mode=ParseMode.MARKDOWN,
    )


def test_send_message_async_bad_request_markdown_fallback(dummy_settings):
    """Test that Markdown parse error triggers automatic plain-text retry."""
    mock_bot = MagicMock()
    # First call raises BadRequest (formatting error), second call succeeds
    mock_bot.send_message = AsyncMock(
        side_effect=[BadRequest("Can't parse entities: can't find end of tag"), True]
    )

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("*Unclosed bold"))

    assert success is True
    assert mock_bot.send_message.await_count == 2
    # Second call should have parse_mode=None
    second_call_args = mock_bot.send_message.await_args_list[1]
    assert second_call_args.kwargs["parse_mode"] is None


def test_send_message_async_network_retry(dummy_settings):
    """Test retrying on transient network errors."""
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(
        side_effect=[NetworkError("Connection reset by peer"), True]
    )

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("Dashboard message"))

    assert success is True
    assert mock_bot.send_message.await_count == 2


def test_send_message_async_invalid_token(dummy_settings):
    """Test immediate failure on InvalidToken without unnecessary retries."""
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(side_effect=InvalidToken("Token is invalid"))

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("Dashboard message"))

    assert success is False
    assert mock_bot.send_message.await_count == 1


def test_send_message_async_forbidden(dummy_settings):
    """Test immediate failure when bot is blocked (Forbidden)."""
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(side_effect=Forbidden("Bot was blocked by the user"))

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("Dashboard message"))

    assert success is False
    assert mock_bot.send_message.await_count == 1


def test_send_message_synchronous_wrapper(dummy_settings):
    """Test the synchronous send_message method."""
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(return_value=True)

    service = TelegramService(settings=dummy_settings, bot=mock_bot)
    success = service.send_message("Sync test message")

    assert success is True


def test_send_message_missing_credentials():
    """Test failure when credentials are missing."""
    settings = Settings(telegram_bot_token="", telegram_chat_id="")
    service = TelegramService(settings=settings)
    success = service.send_message("Should fail gracefully")
    assert success is False


@pytest.mark.parametrize(
    "configured_chat_id, expected_chat_id",
    [
        ("@MorningAlerts", "@MorningAlerts"),
        ("MorningAlerts", "@MorningAlerts"),
        ("-1001234567890", "-1001234567890"),
        ("987654321", "987654321"),
    ],
)
def test_send_message_channel_id_normalization(configured_chat_id, expected_chat_id):
    """Test channel usernames are normalized with '@' while numeric/group IDs remain intact."""
    settings = Settings(
        telegram_bot_token="123456:FAKE_TOKEN",
        telegram_chat_id=configured_chat_id,
        max_retries=1,
    )
    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock(return_value=True)

    service = TelegramService(settings=settings, bot=mock_bot)
    success = asyncio.run(service.send_message_async("Hello channel"))

    assert success is True
    mock_bot.send_message.assert_awaited_once_with(
        chat_id=expected_chat_id,
        text="Hello channel",
        parse_mode=ParseMode.MARKDOWN,
    )

