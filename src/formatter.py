"""Telegram message formatter for MorningDashboardBot.

Formats weather and financial market data into an attractive, mobile-optimized
Telegram Markdown message matching the exact visual specification.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Optional
import pytz

from src.models import DashboardReport, MarketItem, WeatherData


def format_percentage(pct: float) -> str:
    """Format percentage with +/- sign and intelligent decimal trimming (e.g. +0.45%, +0.3%, -0.22%)."""
    if not math.isfinite(pct):
        pct = 0.0
    pct_str = f"{pct:+.2f}%"
    if pct_str.endswith("0%") and not pct_str.endswith(".00%"):
        pct_str = pct_str[:-2] + "%"
    return pct_str


def format_market_item(item: MarketItem) -> str:
    """Format a single market item line or unavailable state."""
    title = f"{item.flag} {item.name}".strip()
    if not item.is_available or item.current is None or not math.isfinite(item.current):
        return f"{title}\nData unavailable"

    # Format numeric value
    if item.show_raw_int:
        val_str = f"{int(round(item.current)):,}"
    else:
        val_str = f"{item.current:,.{item.decimals}f}"

    unit_str = item.unit
    if unit_str and not unit_str.startswith(("/", " ")):
        unit_str = f"/{unit_str}"

    value_str = f"{item.prefix}{val_str}{unit_str}"
    pct_str = format_percentage(item.percent_change or 0.0)

    return f"{title}\n{value_str} ({pct_str})"


def format_weather_section(weather: Optional[WeatherData], location_override: str = "Norwood, MA") -> str:
    """Format the weather section."""
    if weather is None or not all(
        math.isfinite(v) for v in (weather.temperature, weather.high, weather.low)
    ):
        return "🌤 Weather\nData unavailable"

    lines = [
        "🌤 Weather",
        f"Temperature: {int(round(weather.temperature))}°F",
        f"High: {int(round(weather.high))}°F",
        f"Low: {int(round(weather.low))}°F",
        f"Condition: {weather.condition}",
    ]
    if weather.rain_chance is not None:
        lines.append(f"Chance of Rain: {weather.rain_chance}%")

    return "\n".join(lines)


def format_dashboard_message(report: DashboardReport) -> str:
    """Format complete morning dashboard message for Telegram."""
    sections: list[str] = []

    # Header
    sections.append("☀️ Morning Dashboard")

    # Location
    location_name = report.weather.location if report.weather else "Norwood, MA"
    sections.append(f"📍 {location_name}")

    # Weather section
    sections.append(format_weather_section(report.weather, location_name))

    # Markets section
    market_lines: list[str] = ["📈 Markets", ""]
    for idx, item in enumerate(report.markets):
        market_lines.append(format_market_item(item))
        if idx < len(report.markets) - 1:
            market_lines.append("")  # Blank line separator between market items

    sections.append("\n".join(market_lines))

    # Timestamp
    tz = pytz.timezone(report.timezone_name)
    if report.timestamp.tzinfo is None:
        # Naive datetime, localize to given timezone
        localized_dt = tz.localize(report.timestamp)
    else:
        # Aware datetime, convert to target timezone
        localized_dt = report.timestamp.astimezone(tz)

    formatted_time = localized_dt.strftime("%Y-%m-%d %I:%M %p %Z")
    sections.append(f"🕒 Updated:\n{formatted_time}")

    return "\n\n".join(sections)
