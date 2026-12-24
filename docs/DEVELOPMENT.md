# MorningDashboardBot — Development & Contributing Guide

This guide contains everything you need to know to develop, test, debug, and extend **MorningDashboardBot**.

---

## 1. Local Development Setup

### Prerequisites
* **Python 3.11+**
* `git`
* Optional: A Telegram Bot Token and Chat ID for end-to-end integration testing.

### Setup Instructions
```bash
# 1. Clone the repository
git clone <repository-url>
cd MorningDashboardBot

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# 3. Install development and runtime dependencies
pip install -r requirements.txt

# 4. Create your local environment configuration
cp .env.dev.example .env.dev
```

---

## 2. Testing & Quality Assurance

The project uses `pytest` and `pytest-mock` to guarantee deterministic and isolated tests.

### Running Tests
```bash
# Run all unit and integration tests
pytest

# Run tests with verbose output
pytest -v

# Run a specific test module
pytest tests/test_formatter.py
pytest tests/test_market_service.py
```

### Testing Mandates & Guidelines
* **Zero Live Network Calls**: Unit tests must never make real HTTP calls to external services (Yahoo Finance, OpenWeatherMap, Open-Meteo, Telegram, or MCX websites).
* **Mocking**: Use `pytest-mock` (`mocker` fixture) to patch network boundaries (`requests.get`, `yfinance.Ticker`, etc.).
* **Fallback Verification**: Always test both the primary and fallback paths (e.g., OpenWeatherMap failure falling back to Open-Meteo, Economic Times failure falling back to Goodreturns).
* **Formatting Regression Tests**: When modifying `src/formatter.py`, update `tests/test_formatter.py` to prevent formatting regressions or unescaped Markdown bugs.

---

## 3. How-To Development Recipes

### A. Adding or Modifying Tracked Tickers
To add an equity, index, currency, or commodity, edit `tickers.json`:

```json
{
  "name": "Apple",
  "symbol": "AAPL",
  "flag": "🍎",
  "exchange": "NASDAQ",
  "currency": "USD",
  "unit": "",
  "decimals": 2,
  "prefix": "$"
}
```
* **Yahoo Finance assets**: Any standard Yahoo Finance symbol (e.g., `^GSPC` for S&P 500, `BTC-USD` for Bitcoin, `AAPL` for Apple).
* **MCX Commodities**: Specify `"exchange": "MCX"`. This routes the asset through the custom Indian scrapers in `src/market_service.py`.

### B. Modifying Report Output or Layout
* The layout is defined in `src/formatter.py` (`format_dashboard_message`, `format_market_item`, `format_weather_section`).
* **Important**: Telegram Markdown parsing requires strict escaping of special formatting characters. Ensure any new fields or prefixes do not introduce unescaped punctuation.
* Run `pytest tests/test_formatter.py` to validate your changes against existing fixtures.

### C. Adding Configuration Settings
* Do not hardcode constants. Add new fields to the `Settings` class in `src/config.py`:
  ```python
  new_setting: str = Field(default="default_value", description="...")
  ```
* Populate the corresponding key in `.env.example`, `.env.dev.example`, and `.env`.
* Add unit tests in `tests/test_config.py`.

---

## 4. Debugging & CLI Tools

MorningDashboardBot includes CLI flags for testing changes without waiting for scheduled cron triggers:

```bash
# Validate Telegram credentials and connectivity
python src/main.py --test-telegram

# Execute a one-time pipeline run and print to terminal (does not send to Telegram)
python src/main.py --dry-run

# Execute a one-time pipeline run and send immediately to Telegram
python src/main.py --now

# Force execution using a specific environment file
python src/main.py -e .env.dev --dry-run
```

Logs are written to standard out and appended to `logs/dashboard.log` (with automatic rotating file handler).

---

## 5. Known Quirks & Gotchas

1. **MCX Web Scrapers**:
   * Yahoo Finance does not reliably support Indian MCX Gold/Silver commodity spot prices.
   * `src/market_service.py` uses regex-based HTML scraping on Economic Times and Goodreturns.
   * If upstream websites change their HTML structure, scrapers will fail gracefully and display `"Data unavailable"`. Check `tests/test_market_service.py` fixtures if updating scraper logic.
2. **Yahoo Finance Rate Limiting**:
   * Repeated high-frequency requests during debugging can trigger Yahoo's IP-based rate limiter. Use `--dry-run` or mock responses when doing extensive local development.
3. **Pydantic Validation**:
   * All models in `src/models.py` inherit from Pydantic `BaseModel`. Avoid bypassing type validation with `Any` unless strictly necessary.
