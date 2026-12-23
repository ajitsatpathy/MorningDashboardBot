# Raspberry Pi 4 Installation and Deployment Guide

A complete, beginner-friendly, production-grade guide for deploying **MorningDashboardBot** from macOS onto a **Raspberry Pi 4** running Raspberry Pi OS (64-bit).

---

## Table of Contents

1. [Overview & Prerequisites](#1-overview--prerequisites)
2. [Step 1: Connect to Raspberry Pi from macOS](#step-1-connect-to-raspberry-pi-from-macos)
3. [Step 2: Install Required Software on Raspberry Pi](#step-2-install-required-software-on-raspberry-pi)
4. [Step 3: Create Deployment Package on macOS](#step-3-create-deployment-package-on-macos)
5. [Step 4: Transfer Package to Raspberry Pi](#step-4-transfer-package-to-raspberry-pi)
6. [Step 5: Install Application and Virtual Environment](#step-5-install-application-and-virtual-environment)
7. [Step 6: Configure Environment and Credentials](#step-6-configure-environment-and-credentials)
8. [Step 7: Manual Testing & Verification](#step-7-manual-testing--verification)
9. [Step 8: Host Application with Systemd](#step-8-host-application-with-systemd)
10. [Step 9: Schedule at 6:30 AM Eastern Time](#step-9-schedule-at-630-am-eastern-time)
11. [Step 10: Verify Automatic Execution & Reboot Resilience](#step-10-verify-automatic-execution--reboot-resilience)
12. [Step 11: Logging, Monitoring & Log Rotation](#step-11-logging-monitoring--log-rotation)
13. [Step 12: Application Update & Rollback Process](#step-12-application-update--rollback-process)
14. [Step 13: Troubleshooting](#step-13-troubleshooting)
15. [Step 14: Security Hardening](#step-14-security-hardening)
16. [Installation Checklist](#installation-checklist)
17. [Quick Command Reference](#quick-command-reference)

---

## 1. Overview & Prerequisites

This guide explains how to package MorningDashboardBot on your macOS development machine, transfer it to a Raspberry Pi 4, configure its environment securely, and configure it to send your daily morning dashboard to Telegram automatically every day at **6:30 AM Eastern Time (`America/New_York`)**.

### Hardware & Software Assumptions
*   **Hardware:** Raspberry Pi 4 (2GB, 4GB, or 8GB RAM).
*   **Operating System:** Raspberry Pi OS 64-bit (Debian 12 Bookworm) already installed and connected to your local network (Ethernet or Wi-Fi).
*   **Access:** Headless operation (no monitor or keyboard attached to the Pi). All administration is done via SSH from macOS.
*   **Python Version:** Python >= 3.11 (native default on Raspberry Pi OS Bookworm is Python 3.11).

### Command Notation Used in this Guide
To prevent confusion, every command block is marked with where it must be run:
*   `[MAC TERMINAL]`: Run inside Terminal on your macOS computer.
*   `[RASPBERRY PI TERMINAL]`: Run inside your SSH session on the Raspberry Pi.

### Placeholders
Throughout this guide, replace these placeholders with your actual values:
*   `<PI_USERNAME>`: Your Linux username on the Raspberry Pi (default is often `pi` or your custom username set during initial setup).
*   `<PI_IP_ADDRESS>`: The local IPv4 address of your Raspberry Pi (e.g., `192.168.1.150`).
*   `<PI_HOSTNAME>`: The network hostname of your Raspberry Pi (default is `raspberrypi`).

---

## Step 1: Connect to Raspberry Pi from macOS

### 1.1 Locate Your Raspberry Pi IP Address
`[MAC TERMINAL]`

Find the IP address of your Raspberry Pi on your local network using mDNS:
```bash
ping -c 2 <PI_HOSTNAME>.local
# Example: ping -c 2 raspberrypi.local
```
If mDNS does not resolve, check your home Wi-Fi router's DHCP client list or run:
```bash
arp -a | grep -i "b8:27:eb\|dc:a6:32\|e4:5f:01"
```
*(The MAC address prefixes above belong to Raspberry Pi devices).*

### 1.2 Enable SSH (If not already enabled)
If SSH is disabled on your Raspberry Pi:
1. Power down the Pi, insert its microSD card into your Mac.
2. In macOS Terminal, create an empty file named `ssh` in the boot volume:
   ```bash
   touch /Volumes/bootfs/ssh
   ```
3. Re-insert the card into the Pi and power it on.

### 1.3 Connect via SSH
`[MAC TERMINAL]`

Connect from your Mac to the Raspberry Pi:
```bash
ssh <PI_USERNAME>@<PI_IP_ADDRESS>
# Example: ssh pi@192.168.1.150
```
*(Accept the host fingerprint warning by typing `yes` on your first connection).*

### 1.4 Verify Raspberry Pi System Specifications
`[RASPBERRY PI TERMINAL]`

Verify that your Raspberry Pi meets all system requirements:

```bash
# 1. Verify 64-bit Linux kernel (must output 'aarch64')
uname -m

# 2. Verify OS release (Debian 12 / Bookworm)
cat /etc/os-release | grep -E 'PRETTY_NAME|VERSION_CODENAME'

# 3. Check memory (ensure at least 1 GB total)
free -h

# 4. Check available storage (ensure at least 2 GB free on root /)
df -h /

# 5. Check current system time and network sync status
timedatectl
```

---

## Step 2: Install Required Software on Raspberry Pi

`[RASPBERRY PI TERMINAL]`

Update the package lists and install Python 3, the virtual environment module, pip, and essential build tools.

### 2.1 Update System Packages
```bash
sudo apt update && sudo apt upgrade -y
```

### 2.2 Install Python and System Libraries
Raspberry Pi OS Bookworm includes Python 3.11+. Install `python3-venv`, `python3-pip`, `git`, and core development headers:
```bash
sudo apt install -y python3 python3-pip python3-venv git build-essential libffi-dev
```

### 2.3 Verify Installed Versions
```bash
python3 --version
# Expected: Python 3.11.x or Python 3.12.x

python3 -m venv --help >/dev/null && echo "python3-venv is ready!"
# Expected: python3-venv is ready!
```

> **Why Virtual Environments are Required:** Starting with Debian 12 (Bookworm), Python enforces **PEP 668** (`externally-managed-environment`). You cannot and should never run `sudo pip install`. All application packages must be installed inside an isolated Python virtual environment (`.venv`).

---

## Step 3: Create Deployment Package on macOS

`[MAC TERMINAL]`

All code development happens on macOS. Before copying files to your Raspberry Pi, create a clean deployment archive that excludes `.git`, `.venv`, test caches, and confidential `.env` credentials.

### 3.1 Automated Packaging with `package_for_pi.sh`
The project includes an automated packaging script that validates files, verifies version numbers, performs a security leak audit, and outputs a SHA-256 checksum:

```bash
# Navigate to the project root directory on your Mac
cd ~/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot

# Ensure the script is executable
chmod +x scripts/package_for_pi.sh

# Run the packaging script
./scripts/package_for_pi.sh
```

**Expected output:**
```text
================================================================
 Packaging MorningDashboardBot for Raspberry Pi Deployment
================================================================
[1/6] Validating required project files...
       All required project files verified.
[2/6] Detecting application version...
       Target version: v1.0.0
[3/6] Building archive 'MorningDashboardBot-v1.0.0.tar.gz'...
[4/6] Performing security audit on package contents...
       Security audit passed: No credential files detected.
[5/6] Generating SHA-256 checksum...
[6/6] Packaging complete!
================================================================
 Package Summary:
   Archive:  dist/MorningDashboardBot-v1.0.0.tar.gz
   SHA-256:  <64-character-hash>
================================================================
```

### 3.2 Manual Alternative (If not using the script)
```bash
mkdir -p dist
tar --exclude='.git' \
    --exclude='.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.pytest_cache' \
    --exclude='.DS_Store' \
    --exclude='logs' \
    --exclude='dist' \
    --exclude='.env' \
    --exclude='.env.dev' \
    --exclude='.env.prod' \
    --exclude='.env.local' \
    --exclude='*.bak' \
    -czf dist/MorningDashboardBot-v1.0.0.tar.gz \
    pyproject.toml requirements.txt tickers.json .env.example .env.dev.example app_config.json README.md src deploy scripts docs
```

---

## Step 4: Transfer Package to Raspberry Pi

### 4.1 Copy Archive Using SCP
`[MAC TERMINAL]`

Transfer the tarball and its checksum file to your Raspberry Pi home directory:
```bash
scp dist/MorningDashboardBot-v1.0.0.tar.gz* <PI_USERNAME>@<PI_IP_ADDRESS>:/home/<PI_USERNAME>/
```

### 4.2 Verify Transfer and Checksum on Raspberry Pi
`[RASPBERRY PI TERMINAL]`

Verify that the archive arrived intact:
```bash
cd /home/<PI_USERNAME>

# Check that the files exist
ls -lh MorningDashboardBot-v1.0.0.tar.gz*

# Verify SHA-256 integrity
sha256sum -c MorningDashboardBot-v1.0.0.tar.gz.sha256
# Expected output: MorningDashboardBot-v1.0.0.tar.gz: OK
```

---

## Step 5: Install Application and Virtual Environment

`[RASPBERRY PI TERMINAL]`

Deploy the application to `/home/<PI_USERNAME>/apps/MorningDashboardBot`.

### 5.1 Create Directory and Extract
```bash
# Create the parent apps directory
mkdir -p /home/<PI_USERNAME>/apps/MorningDashboardBot

# Move archive into the application folder and extract
mv /home/<PI_USERNAME>/MorningDashboardBot-v1.0.0.tar.gz /home/<PI_USERNAME>/apps/MorningDashboardBot/
cd /home/<PI_USERNAME>/apps/MorningDashboardBot

tar -xzf MorningDashboardBot-v1.0.0.tar.gz

# Remove the archive after extraction
rm MorningDashboardBot-v1.0.0.tar.gz
```

### 5.2 Option A: Automated Installation (Recommended)
Run the included installation helper:
```bash
cd ss
```
This script will:
1. Verify Python >= 3.11 and `python3-venv`.
2. Create `/home/<PI_USERNAME>/apps/MorningDashboardBot/.venv`.
3. Install all pinned dependencies from `requirements.txt`.
4. Create the `logs/` directory with secure permissions.
5. Create `.env` from `.env.example` with `chmod 600`.
6. Customize the `deploy/morning-dashboard.service` unit file to match your username and path.

### 5.3 Option B: Manual Installation
If executing manually without the script:
```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot

# Create virtual environment
python3 -m venv .venv

# Activate environment
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create logs directory
mkdir -p logs
chmod 750 logs

# Verify dependencies
python -c "import pydantic, yfinance, apscheduler, telegram, requests, pytz; print('All dependencies imported successfully')"
```

---

## Step 6: Configure Environment and Credentials

`[RASPBERRY PI TERMINAL]`

### 6.1 Create and Edit `.env`
If not already created by `install_on_pi.sh`:
```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot
cp .env.example .env
```

Open `.env` using the `nano` text editor:
```bash
nano .env
```

### 6.2 Required Configuration Values
Fill in your actual Telegram bot credentials and schedule parameters:

```ini
# =====================================================================
# MorningDashboardBot Configuration (.env)
# =====================================================================

# --- Required: Telegram Credentials ---
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ_example
TELEGRAM_CHAT_ID=-1001234567890

# --- Optional: Weather Provider ---
# Leave blank to use free Open-Meteo without an API key!
WEATHER_API_KEY=
WEATHER_LOCATION=Norwood, MA
WEATHER_LATITUDE=42.1945
WEATHER_LONGITUDE=-71.1995

# --- Schedule Settings (Daily at 6:30 AM Eastern Time) ---
SCHEDULE_HOUR=6
SCHEDULE_MINUTE=30
SCHEDULE_TIMEZONE=America/New_York

# --- Operational Settings ---
TICKERS_FILE=tickers.json
LOG_LEVEL=INFO
LOG_FILE=logs/dashboard.log
MAX_RETRIES=3
RETRY_BACKOFF_SEC=2.0
REQUEST_TIMEOUT_SEC=15.0
```

> **How to Save and Exit `nano`:**
> 1. Press `Ctrl + O`, then press `Enter` to save changes.
> 2. Press `Ctrl + X` to exit the editor.

### 6.3 Restrict Permissions on `.env`
Protect your bot token from being read by other Linux users:
```bash
chmod 600 /home/<PI_USERNAME>/apps/MorningDashboardBot/.env
```

---

## Step 7: Manual Testing & Verification

`[RASPBERRY PI TERMINAL]`

Before configuring background execution, test the application manually in all supported operational modes.

### 7.1 Test Telegram Bot Connectivity
Verify that your bot token and chat ID are functional:
```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot
.venv/bin/python src/main.py --test-telegram
```
**Expected Output:**
```text
Telegram credentials verified successfully! Bot username: @YourBotName
```

### 7.2 Run Dry-Run Mode (Preview Data Without Sending)
Fetch live weather and market indicators and print the formatted Telegram message directly to your terminal:
```bash
.venv/bin/python src/main.py --dry-run
```
**Expected Output:**
```text
☀️ Morning Dashboard

🌤 Weather
Norwood, MA: 38°F, Clear (High: 42°F / Low: 29°F)

📈 Markets
🇮🇳 Nifty 50
25,729 (+0.27%)
...
🥇 Gold
$3,678/oz (-1.52%)
🥈 Silver
$42.75/oz (-1.33%)
🇮🇳 Gold India
₹125,755/10g (-1.04%)
🇮🇳 Silver India
₹151,341/1kg (-0.91%)
```

### 7.3 Trigger Live On-Demand Execution
Trigger an immediate live dispatch to your Telegram chat or channel:
```bash
.venv/bin/python src/main.py --now
```
Check your Telegram app. You should receive the complete morning dashboard notification immediately.

---

## Step 8: Host Application with Systemd

To ensure the bot runs 24/7 without needing an active SSH session, host it using `systemd`.

### Architectural Comparison: Option A vs. Option B
MorningDashboardBot supports two deployment models:

| Feature | Option A: Daemon Service (Recommended) | Option B: Systemd Timer |
| :--- | :--- | :--- |
| **Execution Command** | `.venv/bin/python src/main.py` | `.venv/bin/python src/main.py --now` |
| **Scheduler** | Internal `APScheduler` (CronTrigger) | Linux `systemd` timer |
| **Memory Footprint** | ~35 MB continuous resident memory | 0 MB idle, spawns Python at 6:30 AM |
| **Timezone Management** | Managed by Python `pytz` (automatic DST) | Relies on system host clock |
| **Failure Recovery** | `Restart=always` with backoff | Systemd job retry |

> **CRITICAL RULE:** Choose **ONE** method only. Never enable both Option A and Option B simultaneously, or you will receive duplicate Telegram messages every morning.

---

### Installing Option A: Continuous Daemon Service (Recommended)
`[RASPBERRY PI TERMINAL]`

In Option A, the bot runs as a background service and uses its internal scheduler.

#### 1. Inspect or Adapt Unit File
The unit file is located at `deploy/morning-dashboard.service`:
```ini
[Unit]
Description=Morning Dashboard Bot (Continuous Daemon Service)
After=network-online.target time-sync.target
Wants=network-online.target time-sync.target

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory=/home/pi/apps/MorningDashboardBot
ExecStart=/home/pi/apps/MorningDashboardBot/.venv/bin/python src/main.py
Restart=always
RestartSec=15
NoNewPrivileges=true
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=/home/pi/apps/MorningDashboardBot/logs
StandardOutput=journal
StandardError=journal
SyslogIdentifier=morningdashboard

[Install]
WantedBy=multi-user.target
```

*(Note: If your username is not `pi`, update `User=`, `Group=`, and paths accordingly).*
  You can verify your user and group at any time by running:

   1 # Print your current username:
   2 whoami
   3
   4 # Print your primary group name:
   5 id -gn
   
#### 2. Install and Enable Service
```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot

# Copy service unit to systemd directory
sudo cp deploy/morning-dashboard.service /etc/systemd/system/

# Reload systemd daemon
sudo systemctl daemon-reload

# Enable service to start automatically on boot
sudo systemctl enable morning-dashboard.service

# Start service immediately
sudo systemctl start morning-dashboard.service

# Verify service is active and running
sudo systemctl status morning-dashboard.service
```

**Expected output:**
```text
● morning-dashboard.service - Morning Dashboard Bot (Continuous Daemon Service)
     Loaded: loaded (/etc/systemd/system/morning-dashboard.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-19 10:00:00 EST; 5s ago
   Main PID: 12345 (python)
      Tasks: 2 (limit: 4165)
     Memory: 34.2M
```

---

### Installing Option B: Systemd Timer (Alternative)
If you prefer running the bot only once per day and exiting:

```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot

# Copy timer and oneshot unit files
sudo cp deploy/morning-dashboard-oneshot.service /etc/systemd/system/
sudo cp deploy/morning-dashboard.timer /etc/systemd/system/

# Reload and enable the timer
sudo systemctl daemon-reload
sudo systemctl enable --now morning-dashboard.timer

# Verify timer is scheduled
systemctl list-timers morning-dashboard.timer
```

---

## Step 9: Schedule at 6:30 AM Eastern Time

### 9.1 How Eastern Time and DST are Handled
Eastern Time alternates between **EST (UTC-5)** in winter and **EDT (UTC-4)** in summer.
*   **Option A (Daemon):** Uses `pytz.timezone("America/New_York")` configured via `SCHEDULE_TIMEZONE=America/New_York` in `.env`. Python automatically recalculates the exact UTC offset every single day, seamlessly accommodating Daylight Saving Time transitions.
*   **Option B (Systemd Timer):** Uses `OnCalendar=*-*-* 06:30:00 America/New_York`. Systemd evaluates the IANA timezone database dynamically.

### 9.2 Verify Next Scheduled Execution
`[RASPBERRY PI TERMINAL]`

For Option A (Daemon Service):
```bash
journalctl -u morning-dashboard.service -n 20 --no-pager | grep -i "Next run"
```
**Expected Output:**
```text
Scheduler daemon active. Next run scheduled at: 2026-12-20 06:30:00-05:00
```

For Option B (Systemd Timer):
```bash
systemctl list-timers morning-dashboard.timer
```

### 9.3 Systemd Timer Persistence (`Persistent=false`)
In `deploy/morning-dashboard.timer`, we explicitly configure:
```ini
Persistent=false
```
*   **Why `Persistent=false` is Recommended:** If your Raspberry Pi loses power or is rebooted at 2:00 PM, `Persistent=true` would detect that 6:30 AM was missed and immediately send a stale morning dashboard in the middle of the afternoon. With `Persistent=false`, missed morning runs are skipped, and the bot cleanly waits for the next morning at 6:30 AM.

---

## Step 10: Verify Automatic Execution & Reboot Resilience

`[RASPBERRY PI TERMINAL]`

Test that the service cleanly restarts after an unexpected power outage or system reboot.

### 10.1 Reboot the Raspberry Pi
```bash
sudo reboot
```

### 10.2 Reconnect and Confirm Service Status
Wait 45 seconds, reconnect via SSH from macOS, and check the status:
```bash
ssh <PI_USERNAME>@<PI_IP_ADDRESS>

sudo systemctl status morning-dashboard.service
```
Ensure `Active: active (running)` is displayed.

---

## Step 11: Logging, Monitoring & Log Rotation

### 11.1 View Application File Logs
`[RASPBERRY PI TERMINAL]`

The bot writes structured logs to `logs/dashboard.log`:
```bash
cd /home/<PI_USERNAME>/apps/MorningDashboardBot

# View the last 50 lines of logs
tail -n 50 logs/dashboard.log

# Follow logs in real-time
tail -f logs/dashboard.log
```

### 11.2 View Systemd Journal Logs
```bash
# Follow logs generated by the systemd service
journalctl -u morning-dashboard.service -f

# View logs generated today only
journalctl -u morning-dashboard.service --since today
```

### 11.3 Monitor Resource Consumption
The bot is designed to be lightweight and idle at near 0% CPU:
```bash
# Check memory used by the Python process
ps aux | grep "[p]ython src/main.py" | awk '{print "PID: "$2, "CPU: "$3"%", "RAM: "$6/1024" MB"}'
```
Typical resource consumption:
*   **CPU:** 0.0% idle (bursts to ~4% during 2-second morning execution).
*   **Memory:** ~32 MB to ~42 MB resident RAM.

### 11.4 Configure Logrotate (Recommended)
Prevent `logs/dashboard.log` from growing indefinitely by configuring Linux `logrotate`:

```bash
sudo nano /etc/logrotate.d/morningdashboard
```
Paste the following configuration:
```text
/home/*/apps/MorningDashboardBot/logs/dashboard.log {
    weekly
    rotate 4
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
```
Save and exit (`Ctrl + O`, `Enter`, `Ctrl + X`).

---

## Step 12: Application Update & Rollback Process

When you make changes to the code on macOS, follow this safe deployment procedure.

### 12.1 Development and Packaging on Mac
`[MAC TERMINAL]`
```bash
cd ~/Ajit/WorkspacePython/MorningDashboardBot/MorningDashboardBot

# 1. Run test suite to verify code changes
pytest

# 2. Package the new version
./scripts/package_for_pi.sh

# 3. Transfer new package to Raspberry Pi
scp dist/MorningDashboardBot-v*.tar.gz <PI_USERNAME>@<PI_IP_ADDRESS>:/home/<PI_USERNAME>/
```

### 12.2 Deploying the Update on Raspberry Pi
`[RASPBERRY PI TERMINAL]`
```bash
# 1. Stop the running service
sudo systemctl stop morning-dashboard.service

# 2. Create a backup of the current installation
cp -r /home/<PI_USERNAME>/apps/MorningDashboardBot /home/<PI_USERNAME>/apps/MorningDashboardBot.backup

# 3. Extract the new version over the existing directory (preserves .env)
cd /home/<PI_USERNAME>/apps/MorningDashboardBot
tar -xzf /home/<PI_USERNAME>/MorningDashboardBot-v*.tar.gz

# 4. Update dependencies inside virtual environment
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 5. Run a dry run to verify updated functionality
.venv/bin/python src/main.py --dry-run

# 6. Restart the systemd service
sudo systemctl start morning-dashboard.service
sudo systemctl status morning-dashboard.service

# 7. Clean up transferred tarball and backup if successful
rm /home/<PI_USERNAME>/MorningDashboardBot-v*.tar.gz
rm -rf /home/<PI_USERNAME>/apps/MorningDashboardBot.backup
```

### 12.3 Rollback Procedure (If Update Fails)
```bash
sudo systemctl stop morning-dashboard.service
rm -rf /home/<PI_USERNAME>/apps/MorningDashboardBot
mv /home/<PI_USERNAME>/apps/MorningDashboardBot.backup /home/<PI_USERNAME>/apps/MorningDashboardBot
sudo systemctl start morning-dashboard.service
```

---

## Step 13: Troubleshooting

| Symptom / Error | Possible Cause | Diagnostic Command | Resolution |
| :--- | :--- | :--- | :--- |
| `ssh: connect to host: Connection refused` | SSH service disabled on Pi | `ping <PI_IP_ADDRESS>` | Create empty `/boot/firmware/ssh` file on SD card. |
| `error: externally-managed-environment` | Attempted `pip install` globally | `pip install -r requirements.txt` | Always use `.venv/bin/pip install` inside virtual environment. |
| `Telegram API error: Unauthorized` | Invalid `TELEGRAM_BOT_TOKEN` | `.venv/bin/python src/main.py --test-telegram` | Re-copy token from @BotFather into `.env`. |
| `Telegram API error: Chat not found` | Bot not added to channel/chat | `.venv/bin/python src/main.py --test-telegram` | Message bot `/start` or add bot as Admin to target channel. |
| `ValueError: No valid price data found for MCX` | HTML layout changed upstream | `.venv/bin/python src/main.py --dry-run` | Check internet access; verify `tickers.json` symbol. |
| `Failed to start morning-dashboard.service` | Bad file path or user permission | `journalctl -u morning-dashboard.service -e` | Verify user in unit file matches `whoami`. |
| Duplicate Telegram messages | Competing schedulers active | `systemctl status morning-dashboard*` | Disable either Option A service or Option B timer. |

---

## Step 14: Security Hardening

1.  **Run as Dedicated User:** Never run MorningDashboardBot as `root`. Run under standard user `pi`.
2.  **Restrict `.env` File Permissions:** Keep API keys restricted:
    ```bash
    chmod 600 /home/<PI_USERNAME>/apps/MorningDashboardBot/.env
    ```
3.  **SSH Key Authentication:** Disable password login on Raspberry Pi by adding your Mac SSH public key to `~/.ssh/authorized_keys`:
    ```bash
    # Run from Mac Terminal:
    ssh-copy-id <PI_USERNAME>@<PI_IP_ADDRESS>
    ```
4.  **Systemd Sandboxing:** The provided unit file enforces `NoNewPrivileges=true`, `ProtectSystem=full`, and `ProtectHome=read-only` (except `logs/`).

---

## Installation Checklist

```text
[ ] Raspberry Pi OS 64-bit verified (uname -m outputs aarch64)
[ ] SSH connection working from macOS Terminal
[ ] Python >= 3.11, python3-pip, and python3-venv installed
[ ] Deployment package created on Mac (package_for_pi.sh)
[ ] Package transferred to Raspberry Pi using SCP
[ ] SHA-256 checksum verified on Raspberry Pi
[ ] Archive extracted into /home/<PI_USERNAME>/apps/MorningDashboardBot
[ ] Virtual environment created (.venv) and dependencies installed
[ ] .env created with TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
[ ] Permissions on .env restricted with chmod 600
[ ] Manual test passed: --test-telegram
[ ] Manual test passed: --dry-run
[ ] Manual test passed: --now (message received on Telegram)
[ ] deploy/morning-dashboard.service installed to /etc/systemd/system/
[ ] Systemd daemon reloaded (systemctl daemon-reload)
[ ] Service enabled (systemctl enable morning-dashboard.service)
[ ] Service started and confirmed active (systemctl status)
[ ] Next run verified at 06:30:00 America/New_York in journal logs
[ ] Raspberry Pi reboot test passed and service automatically resumed
```

---

## Quick Command Reference

```bash
# --- SSH Access ---
ssh <PI_USERNAME>@<PI_IP_ADDRESS>

# --- Service Operations ---
sudo systemctl start morning-dashboard.service      # Start daemon
sudo systemctl stop morning-dashboard.service       # Stop daemon
sudo systemctl restart morning-dashboard.service    # Restart daemon
sudo systemctl status morning-dashboard.service     # Check status
sudo systemctl enable morning-dashboard.service     # Enable on boot
sudo systemctl disable morning-dashboard.service    # Disable boot startup

# --- Viewing Logs ---
journalctl -u morning-dashboard.service -f          # Live systemd log stream
tail -f /home/<PI_USERNAME>/apps/MorningDashboardBot/logs/dashboard.log

# --- Manual Triggers ---
cd /home/<PI_USERNAME>/apps/MorningDashboardBot
.venv/bin/python src/main.py --dry-run              # Preview output
.venv/bin/python src/main.py --now                  # Send Telegram alert now

# --- System Health ---
free -h                                             # Check RAM
df -h /                                             # Check Disk space
timedatectl                                         # Check system clock
sudo reboot                                         # Reboot Raspberry Pi
```
