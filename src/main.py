"""MorningDashboardBot main entry point.

Provides CLI interface for running the scheduled daemon, running on-demand jobs,
dry-run previewing formatted reports, and validating Telegram credentials.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import signal
import sys
from typing import Optional

# Ensure project root is in sys.path for direct script execution
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.config import get_settings, setup_logging
from src.scheduler import DashboardScheduler, execute_dashboard_job
from src.telegram_service import TelegramService

logger = logging.getLogger(__name__)


def parse_arguments(args: Optional[list[str]] = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="MorningDashboardBot",
        description="Daily Morning Dashboard Telegram Bot for Norwood MA weather and global financial markets.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--now",
        "--run-once",
        dest="run_now",
        action="store_true",
        help="Execute dashboard job immediately, dispatch to Telegram, and exit (useful for cron/Task Scheduler).",
    )
    group.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Fetch live data, format message, and print to console without sending to Telegram.",
    )
    group.add_argument(
        "--test-telegram",
        dest="test_telegram",
        action="store_true",
        help="Test connection and credentials for configured Telegram bot.",
    )
    return parser.parse_args(args)


def run_bot(cli_args: Optional[list[str]] = None) -> int:
    """Main execution orchestrator."""
    args = parse_arguments(cli_args)
    settings = get_settings()

    # Initialize logging
    app_logger = setup_logging(
        log_file=settings.log_file,
        log_level=settings.log_level,
    )

    app_logger.info("Bot startup: MorningDashboardBot initializing...")
    hour = int(settings.schedule_hour) if isinstance(settings.schedule_hour, (int, float, str)) else 6
    minute = int(settings.schedule_minute) if isinstance(settings.schedule_minute, (int, float, str)) else 30
    app_logger.info(
        f"Configuration: Schedule={hour:02d}:{minute:02d} "
        f"{settings.schedule_timezone}, Location='{settings.weather_location}', "
        f"LogFile='{settings.log_file}'"
    )

    # 1. Test Telegram Connection
    if args.test_telegram:
        app_logger.info("Testing Telegram connection...")
        try:
            settings.validate_telegram()
            telegram_svc = TelegramService(settings=settings)
            ok, msg = telegram_svc.test_connection()
            print(msg)
            return 0 if ok else 1
        except Exception as err:
            app_logger.error(f"Telegram test aborted: {err}")
            print(f"Error: {err}", file=sys.stderr)
            return 1

    # 2. Dry-Run Mode
    if args.dry_run:
        app_logger.info("Executing dry-run mode (no Telegram dispatch)...")
        _, message_text, _ = execute_dashboard_job(
            settings=settings,
            send_to_telegram=False,
        )
        print("\n" + "=" * 40)
        print("SAMPLE TELEGRAM OUTPUT (DRY RUN)")
        print("=" * 40)
        print(message_text)
        print("=" * 40 + "\n")
        app_logger.info("Dry-run preview completed successfully.")
        return 0

    # 3. Run-Once / Immediate Dispatch Mode
    if args.run_now:
        app_logger.info("Executing on-demand run (--now)...")
        try:
            settings.validate_telegram()
        except ValueError as err:
            app_logger.error(f"Cannot dispatch dashboard: {err}")
            print(f"Error: {err}", file=sys.stderr)
            return 1

        _, message_text, success = execute_dashboard_job(
            settings=settings,
            send_to_telegram=True,
        )
        if success:
            app_logger.info("On-demand execution succeeded.")
            print("Dashboard message sent successfully to Telegram!")
            return 0
        else:
            app_logger.error("On-demand execution failed to deliver to Telegram.")
            print("Failed to deliver dashboard message to Telegram. Check logs for details.", file=sys.stderr)
            return 1

    # 4. Default: Scheduled Daemon Mode
    try:
        settings.validate_telegram()
    except ValueError as err:
        app_logger.warning(
            f"Telegram credentials not configured: {err}. "
            "Bot will start scheduler, but Telegram dispatches may fail unless .env is populated."
        )

    scheduler = DashboardScheduler(settings=settings, blocking=True)

    # Register OS signals for clean exit
    def handle_signal(signum, frame):
        app_logger.info(f"Received shutdown signal ({signum}). Terminating bot gracefully...")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    next_run = scheduler.get_next_run_time()
    app_logger.info(f"Scheduler daemon active. Next run scheduled at: {next_run}")
    print(f"MorningDashboardBot is running! Next execution scheduled at: {next_run}")
    print("Press Ctrl+C to stop.")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        app_logger.info("Bot execution terminated by user.")
    finally:
        app_logger.info("Bot shutdown complete.")

    return 0


if __name__ == "__main__":
    sys.exit(run_bot())
