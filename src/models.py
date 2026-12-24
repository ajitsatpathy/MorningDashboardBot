"""Data models for MorningDashboardBot."""

from __future__ import annotations

from datetime import datetime
import math
from typing import Optional
from pydantic import BaseModel, Field


class WeatherData(BaseModel):
    """Weather data for the dashboard."""

    location: str = Field(default="Norwood, MA", description="Location name")
    temperature: float = Field(..., description="Current temperature in Fahrenheit")
    high: float = Field(..., description="Forecasted high temperature in Fahrenheit")
    low: float = Field(..., description="Forecasted low temperature in Fahrenheit")
    condition: str = Field(..., description="Short weather condition description")
    rain_chance: Optional[int] = Field(
        default=None,
        description="Probability of precipitation percentage (0-100) if available",
    )


class MarketDefinition(BaseModel):
    """Configuration model for a tracked market ticker or asset."""

    name: str = Field(..., description="Display name, e.g. Nifty 50")
    symbol: str = Field(..., description="Yahoo Finance ticker symbol, e.g. ^NSEI")
    flag: str = Field(default="", description="Emoji icon or flag, e.g. 🇮🇳")
    decimals: int = Field(default=0, description="Decimal places for value display")
    show_raw_int: bool = Field(
        default=False, description="Whether to format as rounded integer with commas"
    )
    prefix: str = Field(default="", description="Currency or value prefix, e.g. $")
    unit: str = Field(default="", description="Unit suffix, e.g. /oz")
    exchange: str = Field(default="", description="Exchange code, e.g. MCX")
    currency: str = Field(default="", description="Currency code, e.g. INR")


class MarketItem(BaseModel):
    """Individual market or asset data item."""

    name: str = Field(..., description="Display name, e.g. Nifty 50")
    symbol: str = Field(..., description="Yahoo Finance ticker symbol")
    flag: str = Field(default="", description="Emoji icon or flag")
    current: Optional[float] = Field(
        default=None, description="Current or latest closing price"
    )
    change: Optional[float] = Field(
        default=None, description="Absolute daily change"
    )
    percent_change: Optional[float] = Field(
        default=None, description="Daily percentage change"
    )
    prefix: str = Field(default="", description="Currency prefix, e.g. $")
    unit: str = Field(default="", description="Unit suffix, e.g. /oz")
    decimals: int = Field(default=0, description="Decimal places for value")
    show_raw_int: bool = Field(
        default=False, description="Whether to format as rounded integer with commas"
    )
    exchange: str = Field(default="", description="Exchange code, e.g. MCX")
    currency: str = Field(default="", description="Currency code, e.g. INR")
    error: Optional[str] = Field(
        default=None, description="Error message if fetch failed"
    )

    @property
    def is_available(self) -> bool:
        """Check if market data was successfully retrieved."""
        return (
            self.current is not None
            and self.percent_change is not None
            and math.isfinite(self.current)
            and math.isfinite(self.percent_change)
        )


class DashboardReport(BaseModel):
    """Aggregated dashboard payload."""

    weather: Optional[WeatherData] = Field(
        default=None, description="Retrieved weather data"
    )
    weather_error: Optional[str] = Field(
        default=None, description="Weather fetch error message if unavailable"
    )
    markets: list[MarketItem] = Field(
        default_factory=list, description="List of market items"
    )
    timestamp: datetime = Field(
        default_factory=datetime.now, description="Report generation timestamp"
    )
    timezone_name: str = Field(
        default="America/New_York", description="Timezone name for display"
    )
