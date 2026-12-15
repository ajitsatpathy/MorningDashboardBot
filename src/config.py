"""Configuration and logging setup for MorningDashboardBot."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Re-export models for convenience
from src.models import DashboardReport, MarketDefinition, MarketItem, WeatherData

# Load environment variables from .env file if present
load_dotenv()

# Root directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_FILE = BASE_DIR / "logs" / "dashboard.log"
DEFAULT_TICKERS_FILE = BASE_DIR / "tickers.json"


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    # Tickers configuration
    tickers_file: Path = Field(
        default_factory=lambda: Path(os.getenv("TICKERS_FILE", str(DEFAULT_TICKERS_FILE))),
        description="Path to tickers configuration JSON file",
    )

    # Telegram configuration
    telegram_bot_token: str = Field(
        default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        description="Telegram bot token obtained from @BotFather",
    )
    telegram_chat_id: str = Field(
        default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        description="Telegram destination chat ID or channel ID",
    )

    # Weather configuration
    weather_api_key: str = Field(
        default_factory=lambda: os.getenv("WEATHER_API_KEY", "").strip(),
        description="Optional OpenWeatherMap API key. If omitted, uses Open-Meteo fallback.",
    )
    weather_location: str = Field(
        default_factory=lambda: os.getenv("WEATHER_LOCATION", "Norwood, MA").strip(),
        description="Display name of target location",
    )
    weather_latitude: float = Field(
        default_factory=lambda: float(os.getenv("WEATHER_LATITUDE", "42.1945")),
        description="Latitude for weather lookup (Norwood, MA default: 42.1945)",
    )
    weather_longitude: float = Field(
        default_factory=lambda: float(os.getenv("WEATHER_LONGITUDE", "-71.1995")),
        description="Longitude for weather lookup (Norwood, MA default: -71.1995)",
    )

    # Scheduler configuration
    schedule_hour: int = Field(
        default_factory=lambda: int(os.getenv("SCHEDULE_HOUR", "6")),
        description="Hour of day to trigger (24-hour format)",
    )
    schedule_minute: int = Field(
        default_factory=lambda: int(os.getenv("SCHEDULE_MINUTE", "30")),
        description="Minute of hour to trigger",
    )
    schedule_timezone: str = Field(
        default_factory=lambda: os.getenv("SCHEDULE_TIMEZONE", "America/New_York").strip(),
        description="Timezone for scheduler (e.g. America/New_York for EST/EDT)",
    )

    # Operational settings
    log_level: str = Field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper().strip(),
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    log_file: Path = Field(
        default_factory=lambda: Path(os.getenv("LOG_FILE", str(DEFAULT_LOG_FILE))),
        description="Path to log file",
    )
    max_retries: int = Field(
        default_factory=lambda: int(os.getenv("MAX_RETRIES", "3")),
        description="Maximum retry attempts on network failures",
    )
    retry_backoff_sec: float = Field(
        default_factory=lambda: float(os.getenv("RETRY_BACKOFF_SEC", "2.0")),
        description="Exponential backoff base in seconds",
    )
    request_timeout_sec: float = Field(
        default_factory=lambda: float(os.getenv("REQUEST_TIMEOUT_SEC", "15.0")),
        description="Network request timeout in seconds",
    )

    def validate_telegram(self) -> None:
        """Validate that Telegram credentials are provided."""
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.telegram_chat_id:
            missing.append("TELEGRAM_CHAT_ID")
        if missing:
            raise ValueError(
                f"Missing required Telegram environment variable(s): {', '.join(missing)}. "
                "Please configure them in your .env file or environment."
            )


def setup_logging(
    log_file: Optional[Path | str] = None,
    log_level: str = "INFO",
) -> logging.Logger:
    """Configure application logging to both console and log file."""
    target_log_file = Path(log_file) if log_file else DEFAULT_LOG_FILE
    target_log_file.parent.mkdir(parents=True, exist_ok=True)

    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    # Define common formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Clear existing handlers to avoid duplicates on re-configuration
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    # Console Handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File Handler
    try:
        file_handler = logging.FileHandler(target_log_file, encoding="utf-8")
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError as err:
        sys.stderr.write(f"Warning: Failed to create file handler at {target_log_file}: {err}\n")

    # Suppress verbose third-party logging
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("yfinance").setLevel(logging.WARNING)
    logging.getLogger("peewee").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.INFO)

    logger = logging.getLogger("MorningDashboardBot")
    return logger


# Global settings singleton helper
_settings: Optional[Settings] = None


def get_settings(reload: bool = False) -> Settings:
    """Return the global Settings instance, reloading if requested."""
    global _settings
    if _settings is None or reload:
        if reload:
            load_dotenv(override=True)
        _settings = Settings()
    return _settings
