"""Configuration and logging setup for MorningDashboardBot."""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Re-export models for convenience
from src.models import DashboardReport, MarketDefinition, MarketItem, WeatherData

# Root directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_FILE = BASE_DIR / "logs" / "dashboard.log"
DEFAULT_TICKERS_FILE = BASE_DIR / "tickers.json"
DEFAULT_APP_CONFIG_FILE = BASE_DIR / "app_config.json"

_active_env_file: Optional[Path] = None


def load_app_config(config_path: Optional[Path | str] = None) -> dict:
    """Load application configuration from JSON file (default: app_config.json)."""
    p = Path(config_path) if config_path else DEFAULT_APP_CONFIG_FILE
    if p.exists() and p.is_file():
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def save_app_config(config_data: dict, config_path: Optional[Path | str] = None) -> Path:
    """Save application configuration dictionary to JSON file."""
    p = Path(config_path) if config_path else DEFAULT_APP_CONFIG_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(config_data, f, indent=2)
        f.write("\n")
    return p


def set_active_env_in_config(env_name: str, config_path: Optional[Path | str] = None) -> Path:
    """Set the active_env field in app_config.json."""
    p = Path(config_path) if config_path else DEFAULT_APP_CONFIG_FILE
    current = load_app_config(p)
    current["active_env"] = env_name.strip()
    return save_app_config(current, p)


def get_active_env_file() -> Optional[Path]:
    """Return the Path of the currently active/loaded .env file."""
    global _active_env_file
    return _active_env_file


def find_available_env_files(base_dir: Optional[Path] = None) -> list[Path]:
    """Find all available .env configuration files in the project root."""
    target_dir = base_dir or BASE_DIR
    env_files: list[Path] = []
    if target_dir.exists():
        for p in sorted(target_dir.glob(".env*")):
            if p.is_file() and not p.name.endswith((".example", ".sample", ".bak", "~")):
                env_files.append(p)
    return env_files


def resolve_env_file(
    env_file: Optional[Path | str] = None,
    env_name: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> Optional[Path]:
    """Resolve the path to an environment file.

    Resolution order:
    1. Explicit path given by `env_file`.
    2. Shorthand name given by `env_name` (e.g. 'dev' -> .env.dev, 'prod' -> .env.prod or .env).
    3. ENV_FILE environment variable.
    4. APP_ENV environment variable (e.g. APP_ENV=dev -> .env.dev).
    5. 'active_env' from app_config.json (e.g. {"active_env": "dev"}).
    6. Default .env in project root (if it exists).
    """
    target_dir = base_dir or BASE_DIR

    # 1. Explicit file path
    if env_file:
        p = Path(env_file)
        if not p.is_absolute():
            if p.exists():
                return p.resolve()
            alt = target_dir / p
            if alt.exists():
                return alt.resolve()
        elif p.exists():
            return p.resolve()
        raise FileNotFoundError(f"Environment file not found: {env_file}")

    # 2. Shorthand name (e.g. 'dev', 'prod', 'staging')
    if env_name:
        name_clean = env_name.strip().lstrip(".")
        candidates = [
            target_dir / f".env.{name_clean}",
            target_dir / f".env.{name_clean}.local",
        ]
        if name_clean.lower() in ("prod", "production"):
            candidates.append(target_dir / ".env")

        for c in candidates:
            if c.exists():
                return c.resolve()
        raise FileNotFoundError(
            f"No environment file found for '{env_name}'. Checked: {[c.name for c in candidates]}"
        )

    # 3. ENV_FILE environment variable
    env_file_var = os.getenv("ENV_FILE")
    if env_file_var:
        return resolve_env_file(env_file=env_file_var, base_dir=target_dir)

    # 4. APP_ENV environment variable
    app_env_var = os.getenv("APP_ENV")
    if app_env_var:
        return resolve_env_file(env_name=app_env_var, base_dir=target_dir)

    # 5. Check app_config.json
    app_cfg = load_app_config(target_dir / "app_config.json")
    configured_env = str(app_cfg.get("active_env", "")).strip()
    if configured_env:
        if configured_env.endswith(".env") or configured_env.startswith("."):
            return resolve_env_file(env_file=configured_env, base_dir=target_dir)
        return resolve_env_file(env_name=configured_env, base_dir=target_dir)

    # 6. Default .env in project root
    default_env = target_dir / ".env"
    if default_env.exists():
        return default_env.resolve()

    return None


def load_environment(
    env_file: Optional[Path | str] = None,
    env_name: Optional[str] = None,
    override: bool = True,
) -> Optional[Path]:
    """Load specified environment file into os.environ.

    Returns the Path to the loaded file, or None if no file was loaded.
    """
    global _active_env_file
    path = resolve_env_file(env_file=env_file, env_name=env_name)
    if path and path.exists():
        # If loading an environment file other than default .env, ensure base .env is loaded first
        default_env = BASE_DIR / ".env"
        if default_env.exists() and path.resolve() != default_env.resolve():
            load_dotenv(dotenv_path=default_env, override=False)
        load_dotenv(dotenv_path=path, override=override)
        _active_env_file = path
    return path


# Initial load of default environment file
load_environment()


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    # Active environment file tracking
    loaded_env_file: Optional[Path] = Field(
        default_factory=get_active_env_file,
        description="Path of the .env file from which these settings were loaded",
    )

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
        """Validate that Telegram credentials are provided and not default placeholders."""
        missing = []
        if not self.telegram_bot_token or self.telegram_bot_token.lower().startswith("your_"):
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.telegram_chat_id or self.telegram_chat_id.lower().startswith("your_"):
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


def get_settings(
    env_file: Optional[Path | str] = None,
    env_name: Optional[str] = None,
    reload: bool = False,
) -> Settings:
    """Return the global Settings instance, reloading or loading a custom env file if requested."""
    global _settings
    should_reload = reload or env_file is not None or env_name is not None
    if _settings is None or should_reload:
        if should_reload:
            load_environment(env_file=env_file, env_name=env_name, override=True)
        _settings = Settings()
    return _settings

