# MorningDashboardBot ☀️📊

An automated, production-ready Python application that delivers a concise, mobile-friendly financial and weather briefing to Telegram every morning at **6:30 AM EST**.

---

## 📱 Sample Telegram Message

```text
☀️ Morning Dashboard

📍 Norwood, MA

🌤 Weather
Temperature: 58°F
High: 63°F
Low: 49°F
Condition: Partly Cloudy
Chance of Rain: 20%

📈 Markets

🇮🇳 Nifty 50
24,850 (+0.45%)

🇮🇳 Sensex
81,120 (+0.39%)

🇺🇸 Nasdaq
22,320 (-0.22%)

💵 USD/INR
86.25 (+0.05%)

🥇 Gold
$3,450/oz (+0.3%)

🕒 Updated:
2026-10-27 06:30 AM EST
```

---

## 🌟 Key Features

- **Accurate Norwood, MA Weather**: Retrieves current temperature, daily forecasted high and low, condition, and precipitation probability. Supports OpenWeatherMap and seamlessly falls back to Open-Meteo (zero-key required).
- **Core Market Trackers**:
  - 🇮🇳 **Nifty 50** (`^NSEI`)
  - 🇮🇳 **Sensex** (`^BSESN`)
  - 🇺🇸 **Nasdaq Composite** (`^IXIC`)
  - 💵 **USD / INR** (`INR=X`)
  - 🥇 **Gold (COMEX)** (`GC=F`)
  - 🥈 **Silver (COMEX)** (`SI=F`)
- **Fault-Tolerant & Resilient**:
  - Isolated asset fetching: An outage in one ticker never blocks the rest of the dashboard.
  - Graceful degradation: Shows `Data unavailable` for individual assets if external APIs fail.
  - Exponential backoff retries for network timeouts and Telegram Flood Control (`RetryAfter`).
  - Automatic Markdown entity fallback to plain text if formatting errors occur.
- **Dual Operating Modes**:
  - Continuous daemon scheduler via **APScheduler** (`6:30 AM America/New_York`).
  - On-demand / CLI trigger (`--now`, `--dry-run`, `--test-telegram`) for OS-level schedulers (cron, Windows Task Scheduler).
- **Comprehensive Logging**: Structured logging to `logs/dashboard.log` and console with timestamps, log levels, and contextual metrics.

---

## 📁 Project Structure

```text
MorningDashboardBot/
│
├── src/
│   ├── __init__.py           # Package marker and metadata
│   ├── config.py             # Settings, environment validation, logging setup
│   ├── models.py             # Pydantic data models (WeatherData, MarketItem, DashboardReport)
│   ├── weather_service.py    # Norwood, MA weather fetcher (OpenWeatherMap + Open-Meteo fallback)
│   ├── market_service.py     # Independent ticker extraction via Yahoo Finance (yfinance)
│   ├── formatter.py          # Telegram Markdown message formatter matching specifications
│   ├── telegram_service.py   # Async/sync Telegram API client with backoff and plain-text fallback
│   ├── scheduler.py          # APScheduler cron configuration and job lifecycle
│   └── main.py               # Primary CLI entrypoint (Daemon, --now, --dry-run, --test-telegram)
│
├── logs/
│   └── dashboard.log         # Application execution log (auto-created at runtime)
│
├── tests/
│   ├── test_config.py        # Settings and logging tests
│   ├── test_weather_service.py # Weather parsing and provider fallback tests
│   ├── test_market_service.py  # Market extraction and error isolation tests
│   ├── test_formatter.py     # Layout and specification compliance tests
│   ├── test_telegram_service.py# Telegram retry, rate-limit, and fallback tests
│   ├── test_scheduler.py     # APScheduler trigger and execution tests
│   └── test_main.py          # CLI flags and entrypoint tests
│
├── .env.example              # Template for environment configuration
├── tickers.json              # Market ticker definitions (Nifty, Sensex, etc.)
├── pyproject.toml            # Project metadata and test configuration
├── requirements.txt          # Python library dependencies
└── README.md                 # Documentation and deployment guide
```

---

## 🛠️ Installation & Setup

### Prerequisites
- Python **3.12+** (compatible with Python 3.11+)
- Git
- A Telegram account

### 1. Clone Repository & Navigate
```bash
git clone <repository-url>
cd MorningDashboardBot
```

### 2. Create Virtual Environment & Install Dependencies
```bash
# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
# On macOS/Linux:
source .venv/bin/activate

# On Windows (cmd.exe):
.venv\Scripts\activate.bat
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 🔑 Telegram Bot & Environment Setup

### Step 1: Create a Telegram Bot
1. Open Telegram and search for [`@BotFather`](https://t.me/botfather).
2. Send `/newbot` and follow instructions to choose a name and username.
3. Save the **Bot Token** generated (format: `123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ`).

### Step 2: Get Your Chat ID
1. Start a conversation with your new bot by pressing **Start** in Telegram.
2. Search for [`@userinfobot`](https://t.me/userinfobot) on Telegram and press **Start**.
3. It will reply with your numerical **Id** (e.g. `987654321`).
*(If sending to a channel or group, add the bot as admin and obtain the group/channel ID via `@getidsbot`)*.

### Step 3: Configure `.env`
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Edit `.env` with your preferred editor and insert your credentials:
```env
TELEGRAM_BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ
TELEGRAM_CHAT_ID=987654321

# Optional: OpenWeatherMap API key (leave blank to use free Open-Meteo fallback)
WEATHER_API_KEY=

# Schedule configuration
SCHEDULE_HOUR=6
SCHEDULE_MINUTE=30
SCHEDULE_TIMEZONE=America/New_York
```

### Multi-Environment Support (`.env`, `.env.dev`, `.env.prod`)

You can maintain multiple environment configuration files for different setups (e.g. `.env.dev` for development/testing, `.env` or `.env.prod` for production).

To set up a development environment:
```bash
cp .env.dev.example .env.dev
```

You can select which environment file to use through any of the following methods:

1. **Application Config (`app_config.json`)** *(Recommended)*:
   Store your active environment in `app_config.json` so you don't need CLI flags:
   ```json
   {
     "active_env": "dev"
   }
   ```
   You can edit `app_config.json` directly or use the `--set-env` command:
   ```bash
   python -m src.main --set-env dev    # Set default to .env.dev
   python -m src.main --set-env prod   # Set default to .env
   ```
   Once set, running `python -m src.main` (or `--now`, `--dry-run`) automatically uses your configured environment.

2. **Interactive Selection Prompt (`--choose-env` / `--select-env`)**:
   Prompts you to pick from all `.env*` files found in the project root:
   ```bash
   python -m src.main --choose-env
   ```

3. **Environment Shorthand (`--env`)**:
   Temporarily override the environment for a single run:
   ```bash
   python -m src.main --env dev --dry-run
   python -m src.main --env prod --now
   ```

4. **Explicit File Path (`--env-file` / `-e`)**:
   Specify any custom `.env` file path:
   ```bash
   python -m src.main -e .env.dev --test-telegram
   python -m src.main --env-file /path/to/custom.env
   ```

5. **Environment Variables (`APP_ENV` / `ENV_FILE`)**:
   Set in systemd service or shell:
   ```bash
   APP_ENV=dev python -m src.main
   ENV_FILE=.env.dev python -m src.main
   ```

*(Resolution precedence: CLI flags > Environment variables > `app_config.json` > `.env`)*

### 4. Configure Market Tickers (`tickers.json`)

All tracked market assets (e.g., Nifty 50, Sensex, Nasdaq, USD/INR, Gold) are maintained in a dedicated `tickers.json` file at the root of the project rather than in Python code. You can easily add, edit, reorder, or remove tickers:

```json
[
  {
    "name": "Nifty 50",
    "symbol": "^NSEI",
    "flag": "🇮🇳",
    "decimals": 0,
    "show_raw_int": true,
    "prefix": "",
    "unit": ""
  },
  {
    "name": "Sensex",
    "symbol": "^BSESN",
    "flag": "🇮🇳",
    "decimals": 0,
    "show_raw_int": true,
    "prefix": "",
    "unit": ""
  }
]
```

Field reference:
- `name` *(required)*: Display title on the Telegram dashboard (e.g. `Nifty 50`, `Sensex`).
- `symbol` *(required)*: Yahoo Finance ticker symbol (e.g. `^NSEI`, `^BSESN`, `^IXIC`, `GC=F`).
- `flag` *(optional)*: Emoji indicator (e.g. `🇮🇳`, `🇺🇸`, `💵`, `🥇`).
- `decimals` *(optional, default 0)*: Decimal places displayed for price values.
- `show_raw_int` *(optional, default false)*: When `true`, formats price as comma-separated integer (e.g. `24,850`).
- `prefix` *(optional)*: Prefix added to formatted value (e.g. `$`).
- `unit` *(optional)*: Suffix added to formatted value (e.g. `/oz`).

You can also point to a custom ticker configuration file using the `TICKERS_FILE` environment variable in `.env`.


---

## 🚀 Running the Bot Locally

### 1. Test Telegram Connection
Verify that your bot token and chat ID are functional:
```bash
python src/main.py --test-telegram
```
*Expected Output:* `Connected successfully! Bot Username: @YourBotName (ID: 123456789)`

### 2. Dry-Run Mode (Preview Live Data Without Sending)
Fetch live market and weather data and view the formatted output directly in your terminal:
```bash
python src/main.py --dry-run
```

### 3. Immediate Live Dispatch (`--now` / `--run-once`)
Trigger an immediate fetch and dispatch a real message to your Telegram chat:
```bash
python src/main.py --now
```

### 4. Continuous Daemon Mode (APScheduler)
Run the application continuously as a daemon. It will sleep and fire automatically every morning at **6:30 AM EST**:
```bash
python src/main.py
```
*Press `Ctrl+C` to cleanly stop the daemon.*

---

## 🧪 Running Automated Tests

Run the full automated test suite (unit tests, provider fallback tests, and format validations):
```bash
pytest
```
Run with verbose output and coverage report:
```bash
pytest -v
```

---

## ⏰ Deployment Guides

You can either run the bot as a **persistent background service** (via APScheduler) or invoke it once daily at 6:30 AM EST using **OS-level schedulers** (via `python src/main.py --now`).

---

### Option A: Linux Cron (Recommended for Cron Users)

1. Open your crontab editor:
   ```bash
   crontab -e
   ```
2. Add a rule to execute at 6:30 AM EST daily.

> **Note on Timezone:**
> If your server timezone is already in EST (`America/New_York`):
> ```cron
> 30 6 * * * cd /home/user/MorningDashboardBot && /home/user/MorningDashboardBot/.venv/bin/python src/main.py --now >> /home/user/MorningDashboardBot/logs/cron.log 2>&1
> ```
> If your server operates in UTC, 6:30 AM EST corresponds to 11:30 AM UTC (or 10:30 AM UTC during Daylight Saving Time). You can set `CRON_TZ=America/New_York`:
> ```cron
> CRON_TZ=America/New_York
> 30 6 * * * cd /home/user/MorningDashboardBot && /home/user/MorningDashboardBot/.venv/bin/python src/main.py --now >> /home/user/MorningDashboardBot/logs/cron.log 2>&1
> ```

---

### Option B: Linux `systemd` Service (Daemon Mode)

To run the bot 24/7 as a managed system service that automatically restarts on reboot:

1. Create a service file at `/etc/systemd/system/morningdashboard.service`:
   ```ini
   [Unit]
   Description=MorningDashboardBot Telegram Service
   After=network-online.target
   Wants=network-online.target

   [Service]
   Type=simple
   User=ajit
   WorkingDirectory=/home/ajit/MorningDashboardBot
   ExecStart=/home/ajit/MorningDashboardBot/.venv/bin/python src/main.py
   Restart=always
   RestartSec=30
   EnvironmentFile=/home/ajit/MorningDashboardBot/.env

   [Install]
   WantedBy=multi-user.target
   ```
2. Reload systemd and enable the service:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable morningdashboard.service
   sudo systemctl start morningdashboard.service
   ```
3. Check status:
   ```bash
   sudo systemctl status morningdashboard.service
   ```

---

### Option C: Windows Task Scheduler

To run the bot once daily at 6:30 AM EST on Windows:

#### Method 1: Using PowerShell (Fastest)
Open PowerShell as Administrator and run:
```powershell
$Action = New-ScheduledTaskAction `
    -Execute "C:\Users\Ajit\WorkspacePython\MorningDashboardBot\.venv\Scripts\python.exe" `
    -Argument "src\main.py --now" `
    -WorkingDirectory "C:\Users\Ajit\WorkspacePython\MorningDashboardBot"

$Trigger = New-ScheduledTaskTrigger -Daily -At 6:30AM

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName "MorningDashboardBot" `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Dispatches Morning Financial & Weather Dashboard to Telegram daily at 6:30 AM"
```

#### Method 2: Using the Graphical Interface (`taskschd.msc`)
1. Press `Win + R`, type `taskschd.msc`, and press Enter.
2. In the right pane, click **Create Basic Task...**.
3. **Name:** `MorningDashboardBot`.
4. **Trigger:** Select **Daily**, then set start time to **06:30:00 AM**.
5. **Action:** Select **Start a program**.
   - **Program/script:** `C:\Users\Ajit\WorkspacePython\MorningDashboardBot\.venv\Scripts\python.exe`
   - **Add arguments:** `src\main.py --now`
   - **Start in:** `C:\Users\Ajit\WorkspacePython\MorningDashboardBot`
6. Click **Finish**.
7. Right-click the newly created task in the list, select **Run** to test it immediately.

---

### Option D: macOS `launchd`

Create `~/Library/LaunchAgents/com.user.morningdashboard.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.morningdashboard</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/ajit/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot/.venv/bin/python</string>
        <string>src/main.py</string>
        <string>--now</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/ajit/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>6</integer>
        <key>Minute</key>
        <integer>30</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/ajit/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot/logs/launchd.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/ajit/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot/logs/launchd.err</string>
</dict>
</plist>
```
Load the agent:
```bash
launchctl load ~/Library/LaunchAgents/com.user.morningdashboard.plist
```

---

## 🪵 Logging & Monitoring

Logs are written to:
`logs/dashboard.log`

### Sample Log Output
```text
2026-12-13 17:20:45 [INFO] [MorningDashboardBot] Bot startup: MorningDashboardBot initializing...
2026-12-13 17:20:45 [INFO] [MorningDashboardBot] Configuration: Schedule=06:30 America/New_York, Location='Norwood, MA'
2026-12-13 17:20:45 [INFO] [src.scheduler] Scheduler execution started at 2026-12-13 05:20:45 PM EST.
2026-12-13 17:20:45 [INFO] [src.weather_service] Initiating weather fetch for Norwood, MA (lat: 42.1945, lon: -71.1995)...
2026-12-13 17:20:45 [INFO] [src.weather_service] Weather fetch success via Open-Meteo: Partly Cloudy, Temp: 44°F, High: 52°F, Low: 24°F, Rain: 2%
2026-12-13 17:20:45 [INFO] [src.market_service] Market data fetch success for Nifty 50 (^NSEI): value=25921.80 (+0.79%)
2026-12-13 17:20:45 [INFO] [src.market_service] Market data fetch success for Sensex (^BSESN): value=84605.19 (+0.91%)
2026-12-13 17:20:45 [INFO] [src.market_service] Market data fetch success for Nasdaq (^IXIC): value=23587.96 (+1.09%)
2026-12-13 17:20:45 [INFO] [src.market_service] Market data fetch success for USD/INR (INR=X): value=92.32 (-0.46%)
2026-12-13 17:20:45 [INFO] [src.market_service] Market data fetch success for Gold (GC=F): value=3743.70 (-0.06%)
2026-12-13 17:20:45 [INFO] [src.telegram_service] Telegram message successfully delivered to chat_id=987654321 (attempt 1).
2026-12-13 17:20:45 [INFO] [src.scheduler] Scheduler execution finished.
```

---

## 🛡️ Error Handling & Reliability Guarantees

| Failure Scenario | Bot Behavior |
|---|---|
| **Internet / DNS outage** | Retries 3 times with exponential backoff. Logs network error. If unresolved, skips send without terminating the daemon. |
| **Yahoo Finance ticker unavailable** | Only that specific ticker shows `Data unavailable`. All other 4 market tickers are fetched and displayed normally. |
| **Weather API error / Quota exceeded** | OpenWeatherMap automatically falls back to Open-Meteo. If both fail, weather displays `Data unavailable` and markets continue. |
| **Telegram Rate Limit (HTTP 429)** | Respects Telegram's `RetryAfter` header, pauses for the specified duration, and retries delivery. |
| **Telegram Markdown parse error** | Catches `BadRequest` entity parsing failure and automatically retries with plain text to guarantee message delivery. |
| **Invalid Telegram Bot Token** | Logs clear diagnostic guidance pointing to `@BotFather` and `.env` without entering an infinite retry loop. |

---

## 📜 License

MIT License. Free to use, modify, and distribute.
