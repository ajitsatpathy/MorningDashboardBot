---
name: morning-dashboard-bot
description: Comprehensive operational and architectural skill for AI agents working on MorningDashboardBot.
tools: [pytest, python, bash]
---

# MorningDashboardBot — AI Agent Skill & Project Context

This file provides complete operational context, architectural invariants, code conventions, and task playbooks for any LLM working with this codebase.

---

## 1. Project Essence

* **What it is**: An automated daily briefing daemon written in Python 3.11.
* **What it does**: Gathers hyper-local weather (OpenWeatherMap with Open-Meteo fallback) and financial market metrics (Yahoo Finance with Indian MCX scrapers), formats them into Telegram Markdown, and dispatches them via Telegram Bot API on a daily cron schedule.
* **Core Tech Stack**:
  * **Runtime**: Python 3.11+
  * **Scheduling**: `APScheduler` (CronTrigger) with `pytz` timezone handling
  * **Data Validation**: `pydantic` v2 (`BaseModel`, `Settings`)
  * **Delivery**: `python-telegram-bot` (async API wrapper)
  * **Financial Data**: `yfinance` + `requests` regex scrapers (MCX)
  * **Weather**: `requests` (OpenWeatherMap API + Open-Meteo API)
  * **Testing**: `pytest`, `pytest-mock`

---

## 2. Non-Negotiable Architectural Invariants

When reading, modifying, or generating code in this repository, you must enforce:

1. **Error Isolation at Service Boundaries**:
   * External APIs (`yfinance`, OpenWeatherMap, Open-Meteo, MCX scrapers, Telegram) must be wrapped in `try/except` blocks inside their respective service files (`src/market_service.py`, `src/weather_service.py`).
   * Never allow network exceptions (e.g. `requests.RequestException`, `HTTPError`, `Timeout`) to bubble up to `src/scheduler.py` or crash the daemon.
   * On failure, return models marked with `is_available=False` or `error=True`. The formatter renders `"Data unavailable"` while the rest of the report succeeds.

2. **Zero-Network Test Isolation**:
   * Unit tests in `tests/` MUST NEVER execute live network requests.
   * Always mock HTTP and external libraries (`requests.get`, `yfinance.Ticker`, `telegram.Bot`) using `pytest-mock` (`mocker` fixture).

3. **Centralized Configuration via Pydantic**:
   * Never access `os.environ` directly in business logic.
   * All configuration settings must be declared on `Settings` in `src/config.py`.
   * Environment switching is coordinated via `app_config.json` (`active_env` pointing to `.env`, `.env.dev`, or `.env.prod`).

4. **Pure Function Formatting**:
   * `src/formatter.py` is a pure function: it accepts a typed `DashboardReport` and returns a formatted string. It does not perform I/O or access global state.
   * Avoid introducing unescaped punctuation that breaks Telegram Markdown parsing.

5. **Strict Type Annotations**:
   * All function signatures and model attributes must include complete Python type hints (`from __future__ import annotations`).

---

## 3. Codebase Map & Responsibilities

```text
MorningDashboardBot/
├── app_config.json           # Defines active environment profile (e.g., "dev", "prod")
├── tickers.json              # Market assets registry (Yahoo Finance & MCX definitions)
├── pyproject.toml            # Project metadata and pytest configuration
├── requirements.txt          # Production dependencies
├── deploy/                   # Systemd service and timer definitions
├── docs/                     # Detailed guides
│   ├── ARCHITECTURE.md       # Full architecture, sequence diagrams, DTO definitions
│   ├── DEVELOPMENT.md        # Contributor guide, test setup, recipes
│   └── RASPBERRY_PI_INSTALLATION_GUIDE.md # Production Pi 4 deployment
├── src/
│   ├── main.py               # CLI entrypoint, argument parsing, signals, logger setup
│   ├── config.py             # Pydantic Settings, dynamic .env file resolution
│   ├── models.py             # Pydantic data models (WeatherData, MarketItem, DashboardReport)
│   ├── scheduler.py          # APScheduler integration, cron loop, job error boundaries
│   ├── weather_service.py    # OpenWeatherMap fetcher with zero-auth Open-Meteo fallback
│   ├── market_service.py     # yfinance fetcher with regex scrapers for MCX Gold/Silver
│   ├── formatter.py          # Formats DashboardReport into Telegram Markdown text
│   └── telegram_service.py   # Asynchronous message delivery and credential verification
└── tests/                    # Pytest test suite (100% mocked)
```

---

## 4. Developer & AI Playbooks

### Playbook: Adding a New Financial Market Ticker
1. Open `tickers.json`.
2. Add a new object following the `MarketDefinition` schema:
   ```json
   {
     "name": "S&P 500",
     "symbol": "^GSPC",
     "flag": "🇺🇸",
     "exchange": "NYSE",
     "currency": "USD",
     "unit": "",
     "decimals": 2,
     "prefix": ""
   }
   ```
3. If using standard Yahoo Finance, no code changes are required in `market_service.py`.
4. If integrating an asset that requires custom scraping or an external API, update `src/market_service.py` with proper error handling.
5. Add or update tests in `tests/test_market_service.py`.

### Playbook: Modifying the Telegram Message Layout
1. Open `src/formatter.py`.
2. Modify `format_dashboard_message()`, `format_weather_section()`, or `format_market_item()`.
3. Test formatting with:
   ```bash
   pytest tests/test_formatter.py
   ```
4. Update or add assertions in `tests/test_formatter.py` to lock in the new visual structure.

### Playbook: Adding a New Configuration Variable
1. Open `src/config.py`.
2. Add the attribute to the `Settings` class with a default value and description.
3. Update `.env.example` and `.env.dev.example` with the new variable name and instructions.
4. Update `tests/test_config.py` to validate parsing.

---

## 5. Verification Commands

Always validate changes with:
```bash
# 1. Run all unit and integration tests
pytest

# 2. Dry run the pipeline locally (fetches real APIs, prints output to stdout, skips Telegram)
python src/main.py --dry-run

# 3. Test Telegram credentials (if token and chat ID are configured in .env)
python src/main.py --test-telegram
```

---

## 6. Known Gotchas & Fragility Points

* **MCX Regex Scraper**: Indian commodity prices on MCX are scraped from Economic Times and Goodreturns HTML. If those sites alter their DOM or class names, the scrapers will fail gracefully and return `"Data unavailable"`. Check `src/market_service.py` regexes when MCX prices stop updating.
* **Yahoo Finance Fast Quotes**: `yfinance` fast info dictionary keys can vary between asset classes (equities vs. indices vs. futures). `src/market_service.py` includes defensive `.get()` lookups and fallback checks.
