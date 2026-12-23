"""Scheduler module for MorningDashboardBot.

Uses APScheduler to schedule and execute the daily morning dashboard delivery
at 6:30 AM EST (America/New_York) with comprehensive job logging and error isolation.
"""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Optional
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

from src.config import Settings, get_settings
from src.formatter import format_dashboard_message
from src.market_service import MarketService
from src.models import DashboardReport
from src.telegram_service import TelegramService
from src.weather_service import WeatherService

logger = logging.getLogger(__name__)


def execute_dashboard_job(
    settings: Optional[Settings] = None,
    weather_svc: Optional[WeatherService] = None,
    market_svc: Optional[MarketService] = None,
    telegram_svc: Optional[TelegramService] = None,
    send_to_telegram: bool = True,
) -> tuple[DashboardReport, str, bool]:
    """Execute complete workflow: fetch weather & markets, format message, and dispatch.

    Returns tuple of (DashboardReport, formatted_message, send_success_boolean).
    """
    cfg = settings or get_settings()
    w_service = weather_svc or WeatherService(settings=cfg)
    m_service = market_svc or MarketService(settings=cfg)
    t_service = telegram_svc or TelegramService(settings=cfg)

    tz = pytz.timezone(cfg.schedule_timezone)
    now_in_tz = datetime.now(tz)

    logger.info(
        f"Scheduler execution started at {now_in_tz.strftime('%Y-%m-%d %I:%M:%S %p %Z')}."
    )

    # 1. Fetch Weather
    weather_data = None
    weather_error = None
    try:
        weather_data = w_service.fetch_weather()
        if weather_data:
            logger.info(
                f"Weather fetch success for {weather_data.location}: "
                f"{weather_data.temperature}°F, {weather_data.condition}"
            )
        else:
            weather_error = "Weather data unavailable"
            logger.warning("Weather fetch returned no data (marked unavailable).")
    except Exception as w_err:
        weather_error = str(w_err)
        logger.error(f"Weather fetch failure: {w_err}")

    # 2. Fetch Market Indicators
    market_items = []
    try:
        market_items = m_service.fetch_all_markets()
        available_count = sum(1 for m in market_items if m.is_available)
        logger.info(
            f"Market data fetch completed: {available_count}/{len(market_items)} assets retrieved."
        )
    except Exception as m_err:
        logger.error(f"Market data fetch failure: {m_err}")

    # 3. Assemble Report & Format Message
    report = DashboardReport(
        weather=weather_data,
        weather_error=weather_error,
        markets=market_items,
        timestamp=now_in_tz,
        timezone_name=cfg.schedule_timezone,
    )
    message_text = format_dashboard_message(report)

    # 4. Dispatch Telegram Message
    send_success = False
    if send_to_telegram:
        try:
            send_success = t_service.send_message(message_text)
            if send_success:
                logger.info("Telegram send success.")
            else:
                logger.error("Telegram send failure.")
        except Exception as t_err:
            logger.error(f"Telegram dispatch encountered unexpected error: {t_err}")
    else:
        logger.info("send_to_telegram is False; skipped dispatch.")

    logger.info("Scheduler execution finished.")
    return report, message_text, send_success


class DashboardScheduler:
    """Manages APScheduler lifecycle for automated daily dashboard jobs."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        blocking: bool = True,
    ):
        self.settings = settings or get_settings()
        self.blocking = blocking
        self.timezone = pytz.timezone(self.settings.schedule_timezone)

        # Select scheduler variant
        if self.blocking:
            self.scheduler = BlockingScheduler(timezone=self.timezone)
        else:
            self.scheduler = BackgroundScheduler(timezone=self.timezone)

        self._configure_job()

    def _configure_job(self) -> None:
        """Register the daily morning dashboard trigger."""
        hour = self.settings.schedule_hour
        minute = self.settings.schedule_minute

        trigger = CronTrigger(
            hour=hour,
            minute=minute,
            timezone=self.timezone,
        )

        self.scheduler.add_job(
            func=self._job_wrapper,
            trigger=trigger,
            id="morning_dashboard_job",
            name="Daily Morning Dashboard",
            replace_existing=True,
            misfire_grace_time=3600,  # 1 hour tolerance if host was sleeping
        )

        logger.info(
            f"Configured daily dashboard trigger for {hour:02d}:{minute:02d} {self.settings.schedule_timezone}."
        )

    def _job_wrapper(self) -> None:
        """Wrapper to safely catch and log all job exceptions to keep scheduler running."""
        try:
            execute_dashboard_job(settings=self.settings, send_to_telegram=True)
        except Exception as err:
            logger.exception(f"Unhandled exception in scheduled dashboard job: {err}")

    def get_next_run_time(self) -> Optional[datetime]:
        """Return the next scheduled execution time."""
        job = self.scheduler.get_job("morning_dashboard_job")
        if not job:
            return None

        # When scheduler is running, next_run_time is populated
        try:
            val = getattr(job, "next_run_time", None)
            if val is not None:
                return val
        except (AttributeError, KeyError):
            pass

        # When scheduler is pending/not started, calculate via trigger
        if getattr(job, "trigger", None):
            now = datetime.now(self.timezone)
            return job.trigger.get_next_fire_time(None, now)

        return None

    def start(self) -> None:
        """Start the scheduler."""
        next_run = self.get_next_run_time()
        logger.info(f"Bot scheduler starting. Next scheduled execution: {next_run}")
        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler interrupted by user/system signal.")
            self.shutdown()

    def shutdown(self, wait: bool = False) -> None:
        """Shutdown the scheduler cleanly."""
        if self.scheduler.running:
            logger.info("Shutting down scheduler...")
            self.scheduler.shutdown(wait=wait)
            logger.info("Scheduler shut down successfully.")
