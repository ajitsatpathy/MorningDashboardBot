# MorningDashboardBot — Architecture & Technical Specifications

This document details the system design, component responsibilities, data flow, external integrations, and technical constraints of **MorningDashboardBot**.

---

## 1. System Architecture Overview

MorningDashboardBot operates as a scheduled background daemon. The entry point sets up the execution environment, parses CLI arguments, and hands control over to `APScheduler`. When the cron trigger fires, the job orchestrates fetching data from disparate services, piping the standardized Data Transfer Objects (Pydantic models) into a pure-function formatter, and dispatching the output message via Telegram.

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

---

## 2. Component Responsibilities

| Component | File Path | Core Responsibilities |
| :--- | :--- | :--- |
| **CLI / Entrypoint** | `src/main.py` | Argument parsing (`--now`, `--dry-run`, `--test-telegram`, `-e`), signal handling, logging initialization, orchestration. |
| **Configuration** | `src/config.py` | Pydantic-based settings management, dynamic environment profile resolution (`app_config.json` $\rightarrow$ `.env.dev` / `.env.prod`). |
| **Data Models (DTOs)** | `src/models.py` | Strongly typed data structures guaranteeing validation across service boundaries. |
| **Scheduler** | `src/scheduler.py` | In-app cron scheduling with `APScheduler`, timezone and DST calculations (`pytz`), error-boundary isolation. |
| **Weather Service** | `src/weather_service.py` | Fetches local weather via OpenWeatherMap; automatically falls back to Open-Meteo without authentication. |
| **Market Service** | `src/market_service.py` | Fetches equities, commodities, and FX via `yfinance`; handles fallback regex scrapers for Indian MCX commodities. |
| **Formatter** | `src/formatter.py` | Pure function converting `DashboardReport` into mobile-optimized, escaped Telegram Markdown text. |
| **Telegram Service** | `src/telegram_service.py` | Asynchronous Telegram API wrapper (`python-telegram-bot`) with credential validation and error reporting. |

---

## 3. Application Execution Flow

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
        F-->>S: Formatted Markdown String
        S->>T: send_message(String)
        T-->>S: Delivery Success
    end
```

### Execution Lifecycle
1. **Startup & Bootstrap**: `main.py` configures logging, reads active environment via `config.py`, and initializes services.
2. **Scheduling Trigger**: `APScheduler` evaluates the configured hour, minute, and timezone (`SCHEDULE_HOUR`, `SCHEDULE_MINUTE`, `SCHEDULE_TIMEZONE`).
3. **Weather Fetching**: `WeatherService` attempts OpenWeatherMap (if API key present); if missing or failing, transparently falls back to Open-Meteo with latitude/longitude coordinates.
4. **Market Fetching**: `MarketService` iterates over entries in `tickers.json`. Assets with `exchange: "MCX"` invoke the custom web scrapers; all others query `yfinance`.
5. **Formatting**: `formatter.format_dashboard_message` accepts a typed `DashboardReport` object and produces a formatted Telegram message string.
6. **Delivery**: `TelegramService.send_message` delivers the payload asynchronously to the target `TELEGRAM_CHAT_ID`.

---

## 4. Data Structures & DTOs

All application data structures are defined in `src/models.py` using Pydantic:

*   **`MarketDefinition`**: Represents a configured asset from `tickers.json` (symbol, name, flag, exchange, currency, unit, formatting options).
*   **`MarketItem`**: Represents runtime asset values (`current`, `change`, `percent_change`, `is_available`, `error`).
*   **`WeatherData`**: Represents current weather conditions (`temperature`, `high`, `low`, `condition`, `rain_chance`, `location`).
*   **`DashboardReport`**: Top-level model orchestrating the final output, combining weather, a list of market items, timestamp, and timezone.

---

## 5. Error Isolation & Fault Tolerance

A core architectural principle of MorningDashboardBot is **isolation of external dependencies**:
*   **Network Failure Resilience**: `weather_service.py` and `market_service.py` must never allow raw HTTP/network exceptions to bubble up and crash the scheduler.
*   **Graceful Degradation**: If an asset or weather provider fails, the item is tagged with `is_available=False`. The formatter displays `"Data unavailable"` for that section while the rest of the morning report is delivered normally.
*   **Job Error Boundaries**: `scheduler.py` wraps the execution pipeline in an exception boundary so a fatal error in one execution does not terminate the daemon process for future days.

---

## 6. External API Integrations

1.  **Telegram Bot API**:
    *   Library: `python-telegram-bot` (async HTTP).
    *   Requires: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
2.  **Yahoo Finance (`yfinance`)**:
    *   Fetches real-time fast quotes and prior-day closing bars for percentage change calculation.
    *   Subject to Yahoo Finance IP rate-limits (mitigated by once-daily scheduled polling).
3.  **MCX Commodities Scrapers**:
    *   Yahoo Finance does not provide timely data for Indian MCX commodities (e.g., Gold India, Silver India).
    *   Primary source: Regex HTML parser for `economictimes.indiatimes.com`.
    *   Secondary fallback: Regex HTML parser for `goodreturns.in`.
4.  **OpenWeatherMap API**:
    *   Endpoint: `https://api.openweathermap.org/data/2.5/weather`
    *   Activated when `WEATHER_API_KEY` is defined.
5.  **Open-Meteo API**:
    *   Endpoint: `https://api.open-meteo.com/v1/forecast`
    *   Free, zero-authentication fallback using geographic coordinates (`WEATHER_LATITUDE`, `WEATHER_LONGITUDE`).
