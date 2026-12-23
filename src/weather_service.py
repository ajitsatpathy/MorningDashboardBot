"""Weather service for Norwood, Massachusetts.

Fetches current temperature, forecasted high/low, condition, and chance of rain.
Supports OpenWeatherMap (when an API key is provided) and seamlessly falls back
to Open-Meteo (no API key required) to guarantee maximum reliability.
"""

from __future__ import annotations

import logging
import time
from typing import Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from src.config import Settings, get_settings
from src.models import WeatherData

logger = logging.getLogger(__name__)

# WMO Weather Interpretation Codes (used by Open-Meteo and National Meteorological Services)
WMO_CODE_MAP: dict[int, str] = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    56: "Light Freezing Drizzle",
    57: "Dense Freezing Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    66: "Light Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Slight Snow Fall",
    73: "Moderate Snow Fall",
    75: "Heavy Snow Fall",
    77: "Snow Grains",
    80: "Slight Rain Showers",
    81: "Moderate Rain Showers",
    82: "Violent Rain Showers",
    85: "Slight Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm with Slight Hail",
    99: "Thunderstorm with Heavy Hail",
}


def _create_retry_session(
    retries: int = 3,
    backoff_factor: float = 1.5,
    status_forcelist: tuple[int, ...] = (429, 500, 502, 503, 504),
) -> requests.Session:
    """Create a requests session with automatic retry on transient HTTP errors."""
    session = requests.Session()
    retry_strategy = Retry(
        total=retries,
        read=retries,
        connect=retries,
        backoff_factor=backoff_factor,
        status_forcelist=status_forcelist,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class WeatherService:
    """Service to fetch Norwood, MA weather with multi-provider redundancy."""

    def __init__(self, settings: Optional[Settings] = None, session: Optional[requests.Session] = None):
        self.settings = settings or get_settings()
        self.session = session or _create_retry_session(
            retries=self.settings.max_retries,
            backoff_factor=self.settings.retry_backoff_sec,
        )

    def fetch_weather(self) -> Optional[WeatherData]:
        """Fetch weather data for configured location.

        Tries OpenWeatherMap first if API key is provided, then Open-Meteo.
        Returns WeatherData on success, or None on failure.
        """
        location = self.settings.weather_location
        lat = self.settings.weather_latitude
        lon = self.settings.weather_longitude
        logger.info(f"Initiating weather fetch for {location} (lat: {lat}, lon: {lon})...")

        # 1. Try OpenWeatherMap if key is provided
        if self.settings.weather_api_key:
            try:
                data = self._fetch_openweathermap(lat, lon, location)
                if data:
                    logger.info(
                        f"Weather fetch success via OpenWeatherMap: {data.condition}, "
                        f"Temp: {data.temperature:.0f}°F, High: {data.high:.0f}°F, "
                        f"Low: {data.low:.0f}°F, Rain: {data.rain_chance}%"
                    )
                    return data
            except Exception as err:
                logger.warning(
                    f"OpenWeatherMap fetch failed ({err}). Falling back to Open-Meteo..."
                )

        # 2. Try Open-Meteo (zero-key fallback)
        try:
            data = self._fetch_open_meteo(lat, lon, location)
            if data:
                logger.info(
                    f"Weather fetch success via Open-Meteo: {data.condition}, "
                    f"Temp: {data.temperature:.0f}°F, High: {data.high:.0f}°F, "
                    f"Low: {data.low:.0f}°F, Rain: {data.rain_chance}%"
                )
                return data
        except Exception as err:
            logger.error(f"Open-Meteo fetch failed: {err}")

        logger.error(f"All weather sources failed for {location}.")
        return None

    def _fetch_openweathermap(
        self, lat: float, lon: float, location: str
    ) -> Optional[WeatherData]:
        """Fetch weather from OpenWeatherMap API."""
        api_key = self.settings.weather_api_key
        timeout = self.settings.request_timeout_sec

        # Fetch current weather
        current_url = "https://api.openweathermap.org/data/2.5/weather"
        params = {
            "lat": lat,
            "lon": lon,
            "appid": api_key,
            "units": "imperial",
        }
        resp = self.session.get(current_url, params=params, timeout=timeout)
        if resp.status_code != 200:
            logger.warning(
                f"OpenWeatherMap current weather returned status {resp.status_code}: {resp.text}"
            )
            return None

        current_json = resp.json()
        current_temp = float(current_json["main"]["temp"])
        current_high = float(current_json["main"].get("temp_max", current_temp))
        current_low = float(current_json["main"].get("temp_min", current_temp))
        weather_list = current_json.get("weather", [])
        condition = (
            weather_list[0].get("main")
            if weather_list
            else "Clear"
        )
        if condition == "Clouds":
            condition = "Partly Cloudy"

        rain_chance: Optional[int] = None

        # Fetch 5-day / 3-hour forecast to extract refined high/low and precipitation probability
        try:
            forecast_url = "https://api.openweathermap.org/data/2.5/forecast"
            f_resp = self.session.get(forecast_url, params=params, timeout=timeout)
            if f_resp.status_code == 200:
                f_json = f_resp.json()
                forecast_entries = f_json.get("list", [])[:8]  # Next 24 hours
                if forecast_entries:
                    highs = [item["main"]["temp_max"] for item in forecast_entries if "main" in item]
                    lows = [item["main"]["temp_min"] for item in forecast_entries if "main" in item]
                    pops = [item.get("pop", 0) for item in forecast_entries]

                    if highs:
                        current_high = max(highs)
                    if lows:
                        current_low = min(lows)
                    if pops:
                        rain_chance = int(round(max(pops) * 100))
        except Exception as f_err:
            logger.debug(f"OpenWeatherMap forecast details lookup failed: {f_err}")

        return WeatherData(
            location=location,
            temperature=round(current_temp, 1),
            high=round(current_high, 1),
            low=round(current_low, 1),
            condition=condition,
            rain_chance=rain_chance,
        )

    def _fetch_open_meteo(
        self, lat: float, lon: float, location: str
    ) -> Optional[WeatherData]:
        """Fetch weather from Open-Meteo API."""
        timeout = self.settings.request_timeout_sec
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "temperature_unit": "fahrenheit",
            "timezone": "America/New_York",
            "forecast_days": 1,
        }

        resp = self.session.get(url, params=params, timeout=timeout)
        if resp.status_code != 200:
            logger.warning(
                f"Open-Meteo returned status {resp.status_code}: {resp.text}"
            )
            return None

        data = resp.json()
        current = data.get("current", {})
        daily = data.get("daily", {})

        current_temp = float(current.get("temperature_2m", 0.0))
        weather_code = int(current.get("weather_code", 0))
        condition = WMO_CODE_MAP.get(weather_code, "Partly Cloudy")

        daily_highs = daily.get("temperature_2m_max", [])
        daily_lows = daily.get("temperature_2m_min", [])
        rain_probs = daily.get("precipitation_probability_max", [])

        high = float(daily_highs[0]) if daily_highs else current_temp
        low = float(daily_lows[0]) if daily_lows else current_temp
        rain_chance = int(rain_probs[0]) if rain_probs else None

        return WeatherData(
            location=location,
            temperature=round(current_temp, 1),
            high=round(high, 1),
            low=round(low, 1),
            condition=condition,
            rain_chance=rain_chance,
        )
