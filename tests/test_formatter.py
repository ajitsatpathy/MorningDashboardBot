"""Tests for src/formatter.py."""

from datetime import datetime
import pytz
import pytest

from src.formatter import (
    format_dashboard_message,
    format_market_item,
    format_percentage,
    format_weather_section,
)
from src.models import DashboardReport, MarketItem, WeatherData


def test_format_percentage():
    """Test percentage string formatting."""
    assert format_percentage(0.45) == "+0.45%"
    assert format_percentage(0.30) == "+0.3%"
    assert format_percentage(-0.22) == "-0.22%"
    assert format_percentage(0.0) == "+0.00%"


def test_format_market_item_available():
    """Test market item formatted string with raw integer formatting and units."""
    nifty = MarketItem(
        name="Nifty 50",
        symbol="^NSEI",
        flag="🇮🇳",
        current=24850.2,
        change=110.0,
        percent_change=0.45,
        show_raw_int=True,
    )
    gold = MarketItem(
        name="Gold",
        symbol="GC=F",
        flag="🥇",
        current=3450.0,
        change=10.0,
        percent_change=0.30,
        prefix="$",
        unit="/oz",
        show_raw_int=True,
    )
    usdinr = MarketItem(
        name="USD/INR",
        symbol="INR=X",
        flag="💵",
        current=86.25,
        change=0.04,
        percent_change=0.05,
        decimals=2,
    )

    gold_india = MarketItem(
        name="Gold India",
        symbol="GOLD",
        flag="🇮🇳",
        current=125755.0,
        change=-1318.0,
        percent_change=-1.04,
        prefix="₹",
        unit="10g",
        show_raw_int=True,
    )

    assert format_market_item(nifty) == "🇮🇳 Nifty 50\n24,850 (+0.45%)"
    assert format_market_item(gold) == "🥇 Gold\n$3,450/oz (+0.3%)"
    assert format_market_item(usdinr) == "💵 USD/INR\n86.25 (+0.05%)"
    assert format_market_item(gold_india) == "🇮🇳 Gold India\n₹125,755/10g (-1.04%)"


def test_format_market_item_unavailable():
    """Test market item when data retrieval failed."""
    broken = MarketItem(
        name="Sensex",
        symbol="^BSESN",
        flag="🇮🇳",
        current=None,
        error="Network timeout",
    )
    assert format_market_item(broken) == "🇮🇳 Sensex\nData unavailable"


def test_format_market_item_nan_values():
    """Test market item with NaN or infinite floats degrades gracefully instead of crashing."""
    sp500_nan = MarketItem(
        name="S&P 500",
        symbol="^GSPC",
        flag="🇺🇸",
        current=float("nan"),
        change=float("nan"),
        percent_change=float("nan"),
        show_raw_int=True,
    )
    assert sp500_nan.is_available is False
    assert format_market_item(sp500_nan) == "🇺🇸 S&P 500\nData unavailable"
    assert format_percentage(float("nan")) == "+0.00%"


def test_format_weather_nan_unavailable():
    """Test weather section gracefully handles NaN temperature values."""
    weather_nan = WeatherData(
        location="Norwood, MA",
        temperature=float("nan"),
        high=52.0,
        low=30.0,
        condition="Overcast",
    )
    assert format_weather_section(weather_nan) == "🌤 Weather\nData unavailable"


def test_format_weather_section():
    """Test weather section rendering."""
    weather = WeatherData(
        location="Norwood, MA",
        temperature=58.2,
        high=63.0,
        low=48.9,
        condition="Partly Cloudy",
        rain_chance=None,
    )
    expected = (
        "🌤 Weather\n"
        "Temperature: 58°F\n"
        "High: 63°F\n"
        "Low: 49°F\n"
        "Condition: Partly Cloudy"
    )
    assert format_weather_section(weather) == expected


def test_format_weather_with_rain_chance():
    """Test weather section with rain chance included."""
    weather = WeatherData(
        location="Norwood, MA",
        temperature=58.0,
        high=63.0,
        low=49.0,
        condition="Partly Cloudy",
        rain_chance=20,
    )
    section = format_weather_section(weather)
    assert "Chance of Rain: 20%" in section


def test_format_weather_unavailable():
    """Test weather section when weather is None."""
    assert format_weather_section(None) == "🌤 Weather\nData unavailable"


def test_format_full_dashboard_message_matches_specification():
    """Test full dashboard message against the sample specification from prompt."""
    tz = pytz.timezone("America/New_York")
    fixed_time = tz.localize(datetime(2026, 10, 27, 6, 30))

    weather = WeatherData(
        location="Norwood, MA",
        temperature=58.0,
        high=63.0,
        low=49.0,
        condition="Partly Cloudy",
        rain_chance=None,
    )

    markets = [
        MarketItem(
            name="Nifty 50",
            symbol="^NSEI",
            flag="🇮🇳",
            current=24850.0,
            percent_change=0.45,
            show_raw_int=True,
        ),
        MarketItem(
            name="Sensex",
            symbol="^BSESN",
            flag="🇮🇳",
            current=81120.0,
            percent_change=0.39,
            show_raw_int=True,
        ),
        MarketItem(
            name="Nasdaq",
            symbol="^IXIC",
            flag="🇺🇸",
            current=22320.0,
            percent_change=-0.22,
            show_raw_int=True,
        ),
        MarketItem(
            name="USD/INR",
            symbol="INR=X",
            flag="💵",
            current=86.25,
            percent_change=0.05,
            decimals=2,
        ),
        MarketItem(
            name="Gold",
            symbol="GC=F",
            flag="🥇",
            current=3450.0,
            percent_change=0.30,
            prefix="$",
            unit="/oz",
            show_raw_int=True,
        ),
    ]

    report = DashboardReport(
        weather=weather,
        markets=markets,
        timestamp=fixed_time,
        timezone_name="America/New_York",
    )

    result = format_dashboard_message(report)

    expected = (
        "☀️ Morning Dashboard\n\n"
        "📍 Norwood, MA\n\n"
        "🌤 Weather\n"
        "Temperature: 58°F\n"
        "High: 63°F\n"
        "Low: 49°F\n"
        "Condition: Partly Cloudy\n\n"
        "📈 Markets\n\n"
        "🇮🇳 Nifty 50\n"
        "24,850 (+0.45%)\n\n"
        "🇮🇳 Sensex\n"
        "81,120 (+0.39%)\n\n"
        "🇺🇸 Nasdaq\n"
        "22,320 (-0.22%)\n\n"
        "💵 USD/INR\n"
        "86.25 (+0.05%)\n\n"
        "🥇 Gold\n"
        "$3,450/oz (+0.3%)\n\n"
        "🕒 Updated:\n"
        "2026-10-27 06:30 AM EDT"
    )

    assert result == expected
