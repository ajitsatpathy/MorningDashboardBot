"""Telegram delivery service for MorningDashboardBot.

Sends formatted dashboard reports to Telegram using python-telegram-bot.
Includes exponential backoff retries, Telegram rate limit (Flood control / RetryAfter)
handling, and automatic plain-text fallback on formatting errors.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional
from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, InvalidToken, NetworkError, RetryAfter, TelegramError

from src.config import Settings, get_settings

logger = logging.getLogger(__name__)


class TelegramService:
    """Service responsible for dispatching messages to Telegram."""

    def __init__(self, settings: Optional[Settings] = None, bot: Optional[Bot] = None):
        self.settings = settings or get_settings()
        self._bot = bot

    def _get_bot(self) -> Bot:
        """Get or initialize the Telegram Bot instance."""
        if self._bot is None:
            self.settings.validate_telegram()
            self._bot = Bot(token=self.settings.telegram_bot_token)
        return self._bot

    def send_message(self, text: str, parse_mode: Optional[str] = ParseMode.MARKDOWN) -> bool:
        """Synchronous wrapper to deliver message via Telegram with retries.

        Returns True on successful delivery, False otherwise.
        """
        try:
            return asyncio.run(self.send_message_async(text, parse_mode=parse_mode))
        except RuntimeError:
            # Handle cases where an event loop is already active
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.send_message_async(text, parse_mode=parse_mode))

    async def send_message_async(
        self, text: str, parse_mode: Optional[str] = ParseMode.MARKDOWN
    ) -> bool:
        """Asynchronously send message to configured Telegram chat with resilience."""
        chat_id = self.settings.telegram_chat_id
        # Normalize channel username if missing '@' prefix (non-numeric and not starting with '@' or '-')
        if chat_id and not chat_id.startswith(("@", "-")) and not chat_id.lstrip("+").isdigit():
            chat_id = f"@{chat_id}"

        retries = self.settings.max_retries
        backoff = self.settings.retry_backoff_sec

        try:
            bot = self._get_bot()
        except ValueError as val_err:
            logger.error(f"Telegram dispatch failed: {val_err}")
            return False

        logger.info(f"Dispatching morning dashboard to Telegram chat_id={chat_id}...")

        current_parse_mode = parse_mode
        for attempt in range(1, retries + 1):
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode=current_parse_mode,
                )
                logger.info(
                    f"Telegram message successfully delivered to chat_id={chat_id} (attempt {attempt})."
                )
                return True

            except RetryAfter as rate_err:
                wait_time = rate_err.retry_after + 1
                logger.warning(
                    f"Telegram flood control rate limit encountered. Sleeping for {wait_time}s..."
                )
                await asyncio.sleep(wait_time)

            except BadRequest as bad_req:
                # If markdown parsing fails, fallback to plain text and retry immediately
                if current_parse_mode is not None:
                    logger.warning(
                        f"Telegram BadRequest ({bad_req}). Retrying with plain text (parse_mode=None)..."
                    )
                    current_parse_mode = None
                    continue
                logger.error(f"Telegram BadRequest unrecoverable: {bad_req}")
                break

            except InvalidToken:
                logger.error(
                    "Telegram delivery failed: Provided TELEGRAM_BOT_TOKEN is invalid."
                )
                return False

            except Forbidden as forb_err:
                logger.error(
                    f"Telegram delivery failed: Bot is blocked or lacks permission in chat {chat_id}: {forb_err}"
                )
                return False

            except (NetworkError, TelegramError, TimeoutError, OSError) as net_err:
                logger.warning(
                    f"Telegram network/API attempt {attempt}/{retries} failed: {net_err}"
                )
                if attempt < retries:
                    sleep_duration = backoff * (2 ** (attempt - 1))
                    logger.debug(f"Retrying Telegram send in {sleep_duration:.1f}s...")
                    await asyncio.sleep(sleep_duration)

            except Exception as err:
                logger.error(f"Unexpected error while sending Telegram message: {err}")
                break

        logger.error(
            f"Telegram delivery failed permanently after {retries} attempts."
        )
        return False

    def test_connection(self) -> tuple[bool, str]:
        """Test Telegram bot connection and token validity."""
        try:
            bot = self._get_bot()
            bot_info = asyncio.run(bot.get_me())
            msg = f"Connected successfully! Bot Username: @{bot_info.username} (ID: {bot_info.id})"
            logger.info(msg)
            return True, msg
        except Exception as err:
            msg = f"Telegram connection test failed: {err}"
            logger.error(msg)
            return False, msg
