"""Tests for src/weather_service.py."""

from unittest.mock import MagicMock, patch
import pytest
import requests

from src.config import Settings
from src.models import WeatherData
from src.weather_service import WeatherService, WMO_CODE_MAP


@pytest.fixture
def dummy_settings():
    return Settings(
        weather_location="Norwood, MA",
        weather_latitude=42.1945,
        weather_longitude=-71.1995,
        weather_api_key="",
        max_retries=1,
        request_timeout_sec=5.0,
    )


def test_wmo_code_mapping():
    """Verify common weather codes map to readable strings."""
    assert WMO_CODE_MAP[0] == "Clear Sky"
    assert WMO_CODE_MAP[2] == "Partly Cloudy"
    assert WMO_CODE_MAP[61] == "Slight Rain"
    assert WMO_CODE_MAP[95] == "Thunderstorm"


def test_fetch_open_meteo_success(dummy_settings):
    """Test successful response parsing from Open-Meteo."""
    mock_session = MagicMock(spec=requests.Session)
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "current": {"temperature_2m": 58.4, "weather_code": 2},
        "daily": {
            "temperature_2m_max": [63.2],
            "temperature_2m_min": [49.1],
            "precipitation_probability_max": [20],
        },
    }
    mock_session.get.return_value = mock_response

    service = WeatherService(settings=dummy_settings, session=mock_session)
    weather = service.fetch_weather()

    assert weather is not None
    assert weather.location == "Norwood, MA"
    assert weather.temperature == 58.4
    assert weather.high == 63.2
    assert weather.low == 49.1
    assert weather.condition == "Partly Cloudy"
    assert weather.rain_chance == 20


def test_fetch_openweathermap_success(dummy_settings):
    """Test successful response parsing from OpenWeatherMap."""
    dummy_settings.weather_api_key = "valid_key"
    mock_session = MagicMock(spec=requests.Session)

    # Current weather response
    curr_resp = MagicMock()
    curr_resp.status_code = 200
    curr_resp.json.return_value = {
        "main": {"temp": 57.8, "temp_max": 62.0, "temp_min": 48.0},
        "weather": [{"main": "Clouds", "description": "scattered clouds"}],
    }

    # Forecast response
    fc_resp = MagicMock()
    fc_resp.status_code = 200
    fc_resp.json.return_value = {
        "list": [
            {"main": {"temp_max": 64.0, "temp_min": 47.0}, "pop": 0.25},
            {"main": {"temp_max": 61.0, "temp_min": 49.0}, "pop": 0.10},
        ]
    }

    mock_session.get.side_effect = [curr_resp, fc_resp]

    service = WeatherService(settings=dummy_settings, session=mock_session)
    weather = service.fetch_weather()

    assert weather is not None
    assert weather.temperature == 57.8
    assert weather.high == 64.0
    assert weather.low == 47.0
    assert weather.condition == "Partly Cloudy"
    assert weather.rain_chance == 25


def test_openweathermap_failure_falls_back_to_open_meteo(dummy_settings):
    """Test that when OpenWeatherMap fails, Open-Meteo fallback is invoked."""
    dummy_settings.weather_api_key = "bad_key"
    mock_session = MagicMock(spec=requests.Session)

    # OpenWeatherMap fails
    owm_resp = MagicMock()
    owm_resp.status_code = 401
    owm_resp.text = "Unauthorized"

    # Open-Meteo succeeds
    om_resp = MagicMock()
    om_resp.status_code = 200
    om_resp.json.return_value = {
        "current": {"temperature_2m": 52.0, "weather_code": 0},
        "daily": {
            "temperature_2m_max": [55.0],
            "temperature_2m_min": [40.0],
            "precipitation_probability_max": [0],
        },
    }

    mock_session.get.side_effect = [owm_resp, om_resp]

    service = WeatherService(settings=dummy_settings, session=mock_session)
    weather = service.fetch_weather()

    assert weather is not None
    assert weather.temperature == 52.0
    assert weather.condition == "Clear Sky"


def test_all_weather_providers_fail(dummy_settings):
    """Test that failure across all providers returns None gracefully."""
    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.side_effect = requests.RequestException("Connection error")

    service = WeatherService(settings=dummy_settings, session=mock_session)
    weather = service.fetch_weather()

    assert weather is None


def test_live_open_meteo_integration(dummy_settings):
    """Integration test with live Open-Meteo API."""
    service = WeatherService(settings=dummy_settings)
    weather = service.fetch_weather()
    assert weather is not None
    assert isinstance(weather.temperature, float)
    assert isinstance(weather.high, float)
    assert isinstance(weather.low, float)
    assert isinstance(weather.condition, str)
    assert len(weather.condition) > 0
