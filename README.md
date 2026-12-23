# MorningDashboardBot

## 1. PROJECT OVERVIEW
**MorningDashboardBot** is a Python-based automated daily reporting daemon. It gathers hyper-local weather conditions (defaulting to Norwood, MA) and key global/domestic financial market indicators, formats them into an easily readable daily summary, and dispatches the report to a designated Telegram chat or channel. 

The application solves the problem of manually checking disjointed applications every morning by delivering a unified, glanceable dashboard directly to a messaging app. It is designed for individual users or groups who need a quick morning briefing. The codebase officially supports macOS (Intel & Apple Silicon), Windows, and Linux (specifically Raspberry Pi OS 64-bit on Raspberry Pi 4). It is actively developed and currently stable.

---

## 2. FUNCTIONAL REQUIREMENTS

*   **Weather Fetching:** Retrieves current temperature, high/low forecasts, sky conditions, and precipitation probability. 
    *   *Why:* To provide immediate local context for the day.
    *   *How:* Uses `src/weather_service.py`. Falls back to the free Open-Meteo API (requiring no authentication) if an OpenWeatherMap API key is missing. 
*   **Market Data Fetching:** Retrieves current values, absolute changes, and percentage changes for global indices, currencies, and commodities.
    *   *Why:* To track financial portfolio health and macroeconomic trends.
    *   *How:* Uses `src/market_service.py`. Integrates with Yahoo Finance (`yfinance`) for global equities/commodities, and uses an HTML scraping fallback for Indian MCX commodities. 
*   **Telegram Notification Delivery:** Pushes formatted MarkdownV2 messages to Telegram.
    *   *Why:* To deliver the report seamlessly to the user.
    *   *How:* Uses `src/telegram_service.py` via the `python-telegram-bot` wrapper.
*   **Automated Scheduling:** Runs the execution pipeline at a configured time every day.
    *   *Why:* To ensure the report is waiting for the user when they wake up.
    *   *How:* Uses `src/scheduler.py` leveraging `APScheduler` (CronTrigger).
*   **Dynamic Configuration Handling:** Supports multiple environments (dev/prod).
    *   *How:* `src/config.py` loads an `app_config.json` file which dictates the active `.env` file (e.g., `.env.dev` vs `.env.prod`).

---

## 3. PROJECT ARCHITECTURE

MorningDashboardBot operates as a scheduled background daemon. The entry point sets up the execution environment, parses CLI arguments, and hands control over to `APScheduler`. When the cron trigger fires, the job orchestrates fetching data from disparate services, piping the standardized Data Transfer Objects (Pydantic models) into a pure-function formatter, and dispatching the output string.

```mermaid
graph TD;
    Main[main.py CLI / Entrypoint] --> Config[config.py / app_config.json]
    Config -.-> Env[.env / .env.dev]
    Main --> Sched[scheduler.py / APScheduler]
    Sched --> Job[Dashboard Job Lifecycle]
    Job --> WS[WeatherService]
    Job --> MS[MarketService]
    WS --> OWM[OpenWeatherMap API]
    WS -. fallback .-> OM[Open-Meteo API]
    MS --> YF[Yahoo Finance API]
    MS --> MCX[MCX HTML Scrapers]
    Job --> FMT[formatter.py]
    Job --> TS[TelegramService]
    TS --> TG[Telegram API]
```

### Component Responsibilities:
*   **`config.py`**: Pydantic-based settings management and dynamic environment file resolution.
*   **`models.py`**: Strongly typed data structures guaranteeing validation before formatting.
*   **`scheduler.py`**: Background scheduling and error-boundary isolation (prevents one crashed job from killing the daemon).
*   **`market_service.py` / `weather_service.py`**: I/O boundaries. They catch their own network exceptions and return "Unavailable" states rather than raising errors.

---

## 4. PROJECT DIRECTORY STRUCTURE

```text
MorningDashboardBot/
├── .env.example              # Template for environment variables
├── app_config.json           # Defines the currently active environment (e.g., "dev" -> .env.dev)
├── pyproject.toml            # Project metadata and build requirements
├── requirements.txt          # Pinned Python dependencies
├── tickers.json              # Data file defining the markets to track
├── deploy/                   # Systemd/Launchd deployment scripts (if applicable)
├── src/                      # Core application code
│   ├── __init__.py
│   ├── config.py             # Configuration and environment management
│   ├── formatter.py          # Message formatting and MarkdownV2 escaping
│   ├── main.py               # CLI entrypoint
│   ├── market_service.py     # YFinance and MCX scraping logic
│   ├── models.py             # Pydantic data models (Data Transfer Objects)
│   ├── scheduler.py          # APScheduler integration
│   ├── telegram_service.py   # Telegram delivery
│   └── weather_service.py    # OpenWeatherMap & Open-Meteo integration
└── tests/                    # Pytest suite
    ├── test_config.py
    ├── test_formatter.py
    ├── test_main.py
    ├── test_market_service.py
    ├── test_scheduler.py
    ├── test_telegram_service.py
    └── test_weather_service.py
```

---

## 5. APPLICATION EXECUTION FLOW

```mermaid
sequenceDiagram
    participant OS as CLI / OS
    participant M as main.py
    participant C as Config
    participant S as Scheduler
    participant W as WeatherService
    participant MS as MarketService
    participant F as Formatter
    participant T as TelegramService
    
    OS->>M: Launch (python src/main.py)
    M->>C: Read app_config.json & .env
    M->>S: Init DashboardScheduler
    loop Every Day at SCHEDULE_HOUR:SCHEDULE_MINUTE
        S->>W: fetch_weather()
        W-->>S: WeatherData Model
        S->>MS: fetch_all_markets()
        MS-->>S: List[MarketItem] Models
        S->>F: format_dashboard_message(Report)
        F-->>S: Formatted MarkdownV2 String
        S->>T: send_message(String)
        T-->>S: Delivery Success
    end
```

---

## 6. CONFIGURATION REFERENCE

Configuration is managed via environment variables (loaded dynamically from `.env`, `.env.dev`, or `.env.prod`) and `tickers.json`.

| Environment Variable | Description | Default | Required |
| :--- | :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | Token provided by @BotFather | None | **Yes** |
| `TELEGRAM_CHAT_ID` | Numeric Chat ID or @ChannelName | None | **Yes** |
| `WEATHER_API_KEY` | OpenWeatherMap API Key | None | No (Falls back to Open-Meteo) |
| `WEATHER_LOCATION` | Display name for weather location | `Norwood, MA` | No |
| `WEATHER_LATITUDE` | Latitude for fallback Open-Meteo | `42.1945` | No |
| `WEATHER_LONGITUDE` | Longitude for fallback Open-Meteo | `-71.1995` | No |
| `SCHEDULE_HOUR` | 24-hour execution hour (0-23) | `6` | No |
| `SCHEDULE_MINUTE` | Execution minute (0-59) | `30` | No |
| `SCHEDULE_TIMEZONE` | tz database timezone name | `America/New_York` | No |
| `TICKERS_FILE` | Path to JSON defining markets | `tickers.json` | No |
| `LOG_LEVEL` | Python logging level | `INFO` | No |

### `tickers.json` Schema Reference
```json
[
  {
    "name": "Gold India",
    "symbol": "GOLD",
    "flag": "🇮🇳",
    "exchange": "MCX",
    "currency": "INR",
    "unit": "10g",
    "decimals": 0,
    "show_raw_int": true
  }
]
```
*   `exchange="MCX"` overrides Yahoo Finance and triggers the internal HTML scrapers.

---

## 7. EXTERNAL API INTEGRATIONS

1.  **Telegram Bot API**: Uses `python-telegram-bot`. Dispatches async HTTP calls. Requires `TELEGRAM_BOT_TOKEN`.
2.  **Yahoo Finance (yfinance)**: Connects to undocumented Yahoo APIs to fetch historical bars and fast quotes.
3.  **MCX Commodities Scrapers**: 
    *   **Primary**: Parses HTML from `economictimes.indiatimes.com`.
    *   **Fallback**: Parses HTML from `goodreturns.in`. 
    *   *Note: Subject to fragility if upstream HTML structure changes.*
4.  **OpenWeatherMap API**: Used via `api.openweathermap.org/data/2.5/weather` if an API key is provided.
5.  **Open-Meteo API (Fallback)**: Used via `api.open-meteo.com/v1/forecast` requiring only latitude/longitude without authentication.

---

## 8. DATA STRUCTURES

Key data structures are defined in `src/models.py`.

*   **`DashboardReport`**: Top-level model orchestrating the final output.
*   **`MarketDefinition`**: Schema representing a single configuration entry from `tickers.json`.
*   **`MarketItem`**: Runtime state of a market asset (includes `current`, `change`, `percent_change`, and `error` flags).
*   **`WeatherData`**: Runtime state of weather conditions.

---

## 9. INSTALLATION AND SETUP

### Prerequisites
*   Python 3.11 or higher.
*   Compatible with macOS (Intel/Apple Silicon), Windows, and Raspberry Pi OS 64-bit.

### Standard Setup
```bash
# 1. Clone repository and enter directory
git clone <repo_url>
cd MorningDashboardBot

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID

# 5. Run the bot (Daemon Mode)
python src/main.py
```

### CLI Overrides
```bash
python src/main.py --now              # Run once immediately and exit
python src/main.py --dry-run          # Print to console without sending to Telegram
python src/main.py --test-telegram    # Validate Telegram credentials
python src/main.py -e .env.prod       # Force running with production env file
```

---

## 10. SCHEDULING AND DEPLOYMENT

The bot implements its own scheduling loop using `APScheduler`. When run via `python src/main.py`, it blocks the main thread and runs endlessly. Timezones and DST changes are handled natively by the `pytz` library inside `APScheduler`.

### Raspberry Pi 4 / Linux Deployment (`systemd`)
For a comprehensive, step-by-step production deployment guide covering packaging on Mac, SCP transfer, virtual environments, systemd configuration, log rotation, and update workflows, see:
👉 **[Raspberry Pi 4 Installation & Deployment Guide](docs/RASPBERRY_PI_INSTALLATION_GUIDE.md)**

For quick background execution on a Raspberry Pi, use the provided unit file:

```bash
# Copy provided systemd unit to system directory
sudo cp deploy/morning-dashboard.service /etc/systemd/system/

# Enable and start the service
sudo systemctl daemon-reload
sudo systemctl enable morning-dashboard.service
sudo systemctl start morning-dashboard.service
sudo systemctl status morning-dashboard.service
```

---

## 11. LOGGING AND TROUBLESHOOTING

*   **Log Locations**: The application outputs to standard out (console) and to a rotating log file located at `logs/dashboard.log`.
*   **Format**: `%(asctime)s - %(name)s - %(levelname)s - %(message)s`
*   **Common Errors**:
    *   *Telegram `Unauthorized`*: Invalid `TELEGRAM_BOT_TOKEN`.
    *   *Telegram `Chat not found`*: Invalid `TELEGRAM_CHAT_ID` or the bot was not added to the target channel.
    *   *`ValueError: No valid price data found for MCX commodity`*: The upstream HTML structures on Economic Times or Goodreturns have changed, breaking the regex parsers in `src/market_service.py`.

---

## 12. TESTING

The project uses `pytest` for all unit and integration testing. Tests comprehensively mock external APIs.

*   **Execution**:
    ```bash
    pytest
    ```
*   **Test Locations**: Reside in the `/tests` directory.
*   **Coverage**: Asserts API fallbacks (Open-Meteo over OWM, Goodreturns over Economic Times), exact Markdown formatting strings, configuration file parsing, and scheduler trigger timing.

---

## 13. DEPENDENCIES

*(Derived from `pyproject.toml` and `requirements.txt`)*

*   **`APScheduler`**: In-app cron scheduling.
*   **`pydantic`**: Data validation and type safety for models and configuration.
*   **`python-dotenv`**: Environment variable management.
*   **`python-telegram-bot`**: Async Telegram API wrapper.
*   **`pytz`**: Timezone and DST calculations.
*   **`requests`**: Synchronous HTTP requests for weather and web scraping.
*   **`yfinance`**: Financial market data fetching.
*   **`pytest` / `pytest-mock`**: Testing framework.

---

## 14. SECURITY

*   **Secrets Management**: Secrets (`TELEGRAM_BOT_TOKEN`, `WEATHER_API_KEY`) are stored purely in `.env` files. These files are listed in `.gitignore` and never committed to source control.
*   **Logging**: The logging framework intentionally avoids echoing raw API keys or chat IDs to the `logs/dashboard.log` file.
*   **Configuration Security**: `app_config.json` only tracks string pointers (e.g., `{"active_env": "dev"}`) ensuring no secure data leaks via the file system tracker.

---

## 15. KNOWN ISSUES AND LIMITATIONS

1.  **MCX Scraping Fragility**: Yahoo Finance does not support Indian MCX commodities. The `market_service.py` utilizes regex-based HTML scraping on Economic Times and Goodreturns. If these websites change their DOM layouts, the scrapers will silently fail and report "Data unavailable".
2.  **Rate Limiting**: `yfinance` is subject to IP-based rate limiting by Yahoo Finance if queried too aggressively (though mitigated by the daily 1x execution schedule).
3.  **Synchronous HTTP**: Data fetching uses synchronous `requests` and `yfinance` calls, which block the scheduler thread. While acceptable for a lightweight daily script, it does not scale to thousands of users or sub-minute intervals.

---

## 16. FUTURE ENHANCEMENTS

*   *(Not Implemented)* Support for sending messages to multiple Telegram chats simultaneously.
*   *(Not Implemented)* Integration with official Indian broker APIs (e.g., Angel One, Shoonya) to replace fragile MCX HTML scraping.
*   *(Not Implemented)* Async I/O for `yfinance` and `requests` utilizing `aiohttp` or `httpx`.

---

## 17. AI ASSISTANT / LLM PROJECT CONTEXT

This section is dedicated to providing maximum operational context to AI coding assistants evaluating this repository.

### A. PROJECT SUMMARY
MorningDashboardBot is a scheduled Python 3.11 daemon that compiles weather and financial data into a daily Telegram briefing. It utilizes Pydantic for strict data models, APScheduler for cron-like execution, `yfinance` and HTML scraping for market metrics, and `python-telegram-bot` for delivery. It supports multiple environment profiles managed through `app_config.json`.

### B. IMPORTANT FILES
1.  `src/config.py`: Single source of truth for all global variables, env loading, and file paths.
2.  `src/models.py`: All data structures. Must be updated if the JSON schemas change.
3.  `src/market_service.py`: Contains the complex retry logic and the delicate regex scrapers for MCX commodities.
4.  `tickers.json`: The database of tracked financial assets.

### C. ARCHITECTURAL RULES
*   **Error Isolation**: If an external API fails, it must be caught inside its respective service (`weather_service.py` or `market_service.py`). The service must return a model with an "error" or "unavailable" state. The main scheduler loop should never crash due to a network timeout.
*   **Type Hinting**: All new methods must utilize strict Python type hinting.

### D. CONFIGURATION RULES
*   Never hardcode configuration. All new settings must be added as attributes to the `Settings` class in `src/config.py` using `pydantic.Field` and `os.getenv`.

### E. DATA FLOW
Cron fires $\rightarrow$ `WeatherService` fetches data $\rightarrow$ `MarketService` fetches indices (iteratively, with retries) $\rightarrow$ Data packaged into `DashboardReport` $\rightarrow$ `formatter.py` converts report to MarkdownV2 $\rightarrow$ `TelegramService` dispatches async message.

### F. CRITICAL BEHAVIOR
*   Telegram MarkdownV2 formatting is highly volatile and requires strict character escaping. `formatter.py` must retain its rigorous escaping functions.
*   The `apscheduler` must be initialized cleanly and gracefully handle OS interrupts (SIGINT/SIGTERM).

### G. DEVELOPMENT GUIDELINES
*   Write unit tests in `tests/` for all new functionality.
*   Use `pytest-mock` to mock external API HTTP calls; do not allow tests to make live internet requests.

### H. CHANGE IMPACT GUIDE
*   **Adding a Market Ticker**: Modify `tickers.json`. If it requires a new API/source, modify `src/market_service.py`.
*   **Modifying Telegram Output**: Modify `src/formatter.py` and strictly update `test_formatter.py`.
*   **Changing Schedule time**: Adjust `SCHEDULE_HOUR` and `SCHEDULE_MINUTE` in the active `.env` file.

### I. KNOWN LIMITATIONS
*   The MCX Gold/Silver scraper relies on fixed regular expressions parsing raw HTML strings from Economic Times. It is highly susceptible to upstream breakages.

### J. AI HANDOFF INSTRUCTIONS
When implementing a new feature:
1.  Inspect `src/models.py` to adapt the data structure.
2.  Implement the logical change in the respective service.
3.  Update the accompanying `tests/test_*.py` file to mock the new behavior.
4.  Run `pytest` to confirm backward compatibility. 
5.  Do not modify this `README.md` unless the configuration footprint, API integrations, or architectural flow fundamentally change.

---

## 18. DOCUMENTATION MAINTENANCE

This `README.md` MUST be updated when:
*   A new environment variable or configuration option is added to `config.py`.
*   A new external API integration is introduced (e.g., migrating off Yahoo Finance).
*   The deployment methodology changes (e.g., Dockerization is added).
*   A major feature is introduced that alters the `DashboardReport` data structure. 
*   A new operating system or Python version requirement is enforced.