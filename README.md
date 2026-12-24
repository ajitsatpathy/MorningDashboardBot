# ☀️ MorningDashboardBot

> **Your automated daily morning briefing delivered straight to Telegram.**  
> Get hyper-local weather conditions and global/domestic financial market movements in one clean, glanceable message every morning.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)]()
[![Tests](https://img.shields.io/badge/Tests-Pytest%20Passing-brightgreen.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)]()

---

## 📱 What It Looks Like

Every morning at your scheduled time, you receive a concise, mobile-friendly briefing in Telegram:

```text
☀️ Morning Dashboard

📍 Norwood, MA

🌤 Weather
Temperature: 72°F
High: 78°F
Low: 65°F
Condition: Partly Cloudy
Chance of Rain: 20%

📈 Markets

🇮🇳 Nifty 50
24,850 (+0.45%)

🥇 Gold
$3,450/oz (+0.3%)

💵 USD/INR
86.25 (+0.05%)

🇮🇳 Gold India
₹125,755/10g (-1.04%)

🕒 Updated:
2026-12-24 06:30 AM EST
```

---

## ✨ Key Features

* **Hyper-Local Weather**: Current temperature, daytime high/low, conditions, and precipitation probability via OpenWeatherMap (with zero-setup fallback to Open-Meteo).
* **Global & Domestic Markets**: Track stock indices, commodities, currencies, and crypto via Yahoo Finance (`yfinance`).
* **Indian MCX Commodities**: Built-in fallback scrapers for Indian Gold and Silver spot prices.
* **Automated Daily Scheduling**: Fires automatically at your chosen wake-up hour and minute (`APScheduler`).
* **Resilient & Fault-Tolerant**: If one market asset or weather API is temporarily down, the bot still delivers the rest of your morning report.
* **Lightweight**: Runs anywhere—from your Mac or PC to a $35 Raspberry Pi.

---

## 🚀 Quickstart

Get your bot running in under 5 minutes:

### 1. Clone & Set Up Virtual Environment
```bash
git clone <your-repo-url>
cd MorningDashboardBot

python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy the example environment file:
```bash
cp .env.example .env
```

Open `.env` in any text editor and fill in your Telegram credentials:
```ini
TELEGRAM_BOT_TOKEN="your-bot-token-here"
TELEGRAM_CHAT_ID="your-telegram-chat-id"
```

### 3. Test Your Setup
```bash
# Validate your Telegram credentials
python src/main.py --test-telegram

# Fetch data and print to your terminal without sending to Telegram
python src/main.py --dry-run

# Trigger a report immediately and send to Telegram
python src/main.py --now
```

### 4. Run the Daemon
```bash
# Starts the background scheduler (runs daily at your configured time)
python src/main.py
```

---

## 🔑 Getting Your Telegram Credentials

Setting up a Telegram bot takes less than 2 minutes:

1. **Get your Bot Token**:
   * Open Telegram and search for `@BotFather`.
   * Send `/newbot` and follow the prompts to name your bot.
   * Copy the HTTP API token provided (e.g., `123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ`). Put this in `TELEGRAM_BOT_TOKEN`.

2. **Get your Chat ID**:
   * Open Telegram and start a chat with your new bot by pressing **Start** (or send `/start`).
   * Search for `@userinfobot` on Telegram and press **Start**. It will reply with your numeric **Id** (e.g., `987654321`).
   * Put this number in `TELEGRAM_CHAT_ID`. (If sending to a channel, use `@YourChannelName`).

---

## ⚙️ Customization & Settings

### Change Your City / Location
Edit your `.env` file:
```ini
WEATHER_LOCATION="Norwood, MA"
WEATHER_LATITUDE="42.1945"
WEATHER_LONGITUDE="-71.1995"
```
*(Tip: You can get an optional free API key from [OpenWeatherMap](https://openweathermap.org/api) and set `WEATHER_API_KEY`, but the bot automatically works out-of-the-box using Open-Meteo coordinates without any API key!)*

### Change Your Wake-Up Time & Timezone
In your `.env` file, set the 24-hour time and your timezone:
```ini
SCHEDULE_HOUR=6
SCHEDULE_MINUTE=30
SCHEDULE_TIMEZONE="America/New_York"
```

### Customize Your Tracked Markets (`tickers.json`)
The assets shown in the morning report are defined in `tickers.json`. You can easily add, remove, or reorder them.

**Example: Adding Apple (AAPL) or S&P 500:**
```json
[
  {
    "name": "S&P 500",
    "symbol": "^GSPC",
    "flag": "🇺🇸",
    "exchange": "NYSE",
    "currency": "USD",
    "decimals": 2
  },
  {
    "name": "Apple",
    "symbol": "AAPL",
    "flag": "🍎",
    "exchange": "NASDAQ",
    "currency": "USD",
    "decimals": 2,
    "prefix": "$"
  }
]
```
Any standard ticker available on Yahoo Finance (stocks, ETFs, crypto like `BTC-USD`, forex like `EURUSD=X`) works automatically.

---

## 🛠️ CLI Reference

| Command | Description |
| :--- | :--- |
| `python src/main.py` | Starts the scheduler daemon (runs continuously). |
| `python src/main.py --now` | Runs the full pipeline once immediately and sends to Telegram. |
| `python src/main.py --dry-run` | Runs the full pipeline once and prints to the terminal (skips Telegram). |
| `python src/main.py --test-telegram` | Verifies your bot token and chat ID with a test ping. |
| `python src/main.py -e .env.prod` | Runs with a custom environment file. |

---

## 📋 Complete Configuration Reference

| Environment Variable | Description | Default | Required? |
| :--- | :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather | *None* | **Yes** |
| `TELEGRAM_CHAT_ID` | Your numeric Chat ID or `@ChannelName` | *None* | **Yes** |
| `WEATHER_LOCATION` | City name shown in report header | `Norwood, MA` | No |
| `WEATHER_LATITUDE` | Latitude for weather queries | `42.1945` | No |
| `WEATHER_LONGITUDE` | Longitude for weather queries | `-71.1995` | No |
| `WEATHER_API_KEY` | OpenWeatherMap API Key | *None* | No (Falls back to Open-Meteo) |
| `SCHEDULE_HOUR` | 24-hour delivery hour (0–23) | `6` | No |
| `SCHEDULE_MINUTE` | Delivery minute (0–59) | `30` | No |
| `SCHEDULE_TIMEZONE` | tz database timezone name | `America/New_York` | No |
| `TICKERS_FILE` | Path to market definitions JSON | `tickers.json` | No |
| `LOG_LEVEL` | Logging verbosity (`INFO`, `DEBUG`, `WARNING`) | `INFO` | No |

---

## 🍓 Production Deployment (Raspberry Pi & Linux)

To run the bot 24/7 on a Raspberry Pi, home server, or Linux VPS, use `systemd`:

```bash
# Copy the provided systemd service unit
sudo cp deploy/morning-dashboard.service /etc/systemd/system/

# Enable and start the background daemon
sudo systemctl daemon-reload
sudo systemctl enable morning-dashboard.service
sudo systemctl start morning-dashboard.service

# Check status and live logs
sudo systemctl status morning-dashboard.service
journalctl -u morning-dashboard.service -f
```

👉 **For a complete, step-by-step Raspberry Pi 4 guide (packaging, SCP transfer, systemd, log rotation), see the [Raspberry Pi Installation Guide](docs/RASPBERRY_PI_INSTALLATION_GUIDE.md).**

---

## 🧪 Testing

Run the test suite with `pytest`:
```bash
pytest
```
All external APIs (Yahoo Finance, OpenWeatherMap, Telegram) are fully mocked, ensuring fast and offline-capable tests.

---

## 📚 Project Documentation

* 📐 **[Architecture & Technical Specifications](docs/ARCHITECTURE.md)**: System design, Mermaid component & sequence diagrams, DTO data models, and error boundaries.
* 💻 **[Development & Contributing Guide](docs/DEVELOPMENT.md)**: Local developer setup, adding new scrapers/APIs, coding conventions, and test guidelines.
* 🍓 **[Raspberry Pi 4 Deployment Guide](docs/RASPBERRY_PI_INSTALLATION_GUIDE.md)**: Production guide for running as a headless Raspberry Pi daemon.
* 🤖 **[AI Agent Skill Context](SKILL.md)**: Complete operational skill, architecture invariants, and playbooks for LLMs and AI coding assistants.

---

## 📄 License

This project is licensed under the MIT License.
