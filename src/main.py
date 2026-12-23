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

from src.config import (
    find_available_env_files,
    get_settings,
    resolve_env_file,
    set_active_env_in_config,
    setup_logging,
)
from src.scheduler import DashboardScheduler, execute_dashboard_job
from src.telegram_service import TelegramService

logger = logging.getLogger(__name__)


def prompt_choose_env(base_dir: Optional[Path] = None) -> Path:
    """Interactively prompt user to choose from available .env files."""
    env_files = find_available_env_files(base_dir)
    if not env_files:
        raise FileNotFoundError(
            "No environment configuration files (.env, .env.dev, etc.) found in project root."
        )

    if len(env_files) == 1:
        print(f"Only one environment file found: {env_files[0].name}. Using it.")
        return env_files[0]

    print("\n" + "=" * 50)
    print("Available Environment Files:")
    print("=" * 50)
    default_idx = 1
    for idx, f in enumerate(env_files, start=1):
        label = f.name
        if f.name == ".env":
            label += " (Production / Default)"
            default_idx = idx
        elif f.name in (".env.dev", ".env.development"):
            label += " (Development)"
        elif f.name in (".env.prod", ".env.production"):
            label += " (Production)"
        elif f.name in (".env.local", ".env.dev.local"):
            label += " (Local Overrides)"
        print(f"  [{idx}] {label}")
    print("=" * 50)

    while True:
        try:
            prompt_str = f"Select an environment [1-{len(env_files)}] (default: {default_idx} [{env_files[default_idx - 1].name}]): "
            user_input = input(prompt_str).strip()
            if not user_input:
                chosen = env_files[default_idx - 1]
                print(f"Selected: {chosen.name}")
                return chosen

            if user_input.isdigit():
                idx = int(user_input)
                if 1 <= idx <= len(env_files):
                    chosen = env_files[idx - 1]
                    print(f"Selected: {chosen.name}")
                    return chosen

            # Allow selecting by name directly (e.g. 'dev', '.env.dev', 'prod')
            for f in env_files:
                clean_name = f.name.lstrip(".")
                shorthand = clean_name.replace("env.", "")
                if user_input.lower() in (f.name.lower(), clean_name.lower(), shorthand.lower()):
                    print(f"Selected: {f.name}")
                    return f

            print(f"Invalid choice '{user_input}'. Please enter a number between 1 and {len(env_files)}.")
        except (KeyboardInterrupt, EOFError):
            print("\nSelection cancelled. Falling back to default.")
            return env_files[default_idx - 1]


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

    # Environment file selection options
    env_group = parser.add_argument_group("Environment Options")
    env_group.add_argument(
        "-e",
        "--env-file",
        dest="env_file",
        type=str,
        default=None,
        help="Path to specific environment file (e.g. .env.dev, .env.prod, .env).",
    )
    env_group.add_argument(
        "--env",
        dest="env_name",
        type=str,
        default=None,
        help="Environment shorthand name (e.g. 'dev' for .env.dev, 'prod' for .env or .env.prod).",
    )
    env_group.add_argument(
        "--choose-env",
        "--select-env",
        dest="choose_env",
        action="store_true",
        help="Interactively select from available .env files found in project root.",
    )
    env_group.add_argument(
        "--set-env",
        dest="set_env",
        type=str,
        default=None,
        help="Update the active environment in app_config.json (e.g. --set-env dev or --set-env prod).",
    )

    return parser.parse_args(args)


def run_bot(cli_args: Optional[list[str]] = None) -> int:
    """Main execution orchestrator."""
    args = parse_arguments(cli_args)

    # 0. Handle setting active environment in app_config.json
    if args.set_env:
        try:
            resolved = resolve_env_file(env_name=args.set_env)
            set_active_env_in_config(args.set_env)
            target_name = resolved.name if resolved else ".env"
            print(f"Updated active environment to '{args.set_env}' in app_config.json (resolves to: {target_name}).")
            return 0
        except FileNotFoundError as err:
            print(f"Error: Cannot set active environment to '{args.set_env}': {err}", file=sys.stderr)
            return 1

    # Determine target environment file
    target_env_file: Optional[Path | str] = None
    if args.choose_env:
        try:
            target_env_file = prompt_choose_env()
        except FileNotFoundError as err:
            print(f"Error: {err}", file=sys.stderr)
            return 1
    elif args.env_file:
        target_env_file = args.env_file
    elif args.env_name:
        try:
            target_env_file = resolve_env_file(env_name=args.env_name)
        except FileNotFoundError as err:
            print(f"Error: {err}", file=sys.stderr)
            return 1

    try:
        settings = get_settings(env_file=target_env_file, reload=bool(target_env_file))
    except FileNotFoundError as err:
        print(f"Configuration Error: {err}", file=sys.stderr)
        return 1

    # Initialize logging
    app_logger = setup_logging(
        log_file=settings.log_file,
        log_level=settings.log_level,
    )

    env_display = settings.loaded_env_file.name if settings.loaded_env_file else "system environment"
    app_logger.info(f"Bot startup: MorningDashboardBot initializing (Environment: {env_display})...")
    hour = int(settings.schedule_hour) if isinstance(settings.schedule_hour, (int, float, str)) else 6
    minute = int(settings.schedule_minute) if isinstance(settings.schedule_minute, (int, float, str)) else 30
    app_logger.info(
        f"Configuration: Environment='{env_display}', Schedule={hour:02d}:{minute:02d} "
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
