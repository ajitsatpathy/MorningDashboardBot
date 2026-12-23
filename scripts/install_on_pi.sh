#!/usr/bin/env bash
# ==============================================================================
# scripts/install_on_pi.sh
#
# Automated installation helper for MorningDashboardBot on Raspberry Pi 4.
# Run this script directly on the Raspberry Pi after extracting the package.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${APP_DIR}"

CURRENT_USER="$(whoami)"
echo "================================================================"
echo " MorningDashboardBot Installation on Raspberry Pi"
echo " Target Directory: ${APP_DIR}"
echo " Running as user:  ${CURRENT_USER}"
echo "================================================================"

# 1. Verify Python 3.11+ is installed
echo "[1/6] Checking Python installation..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 could not be found. Please run: sudo apt install -y python3" >&2
    exit 1
fi

PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PY_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')

if [[ "${PY_MAJOR}" -lt 3 ]] || [[ "${PY_MAJOR}" -eq 3 && "${PY_MINOR}" -lt 11 ]]; then
    echo "ERROR: Python >= 3.11 is required (found Python ${PY_VER}). Aborting." >&2
    exit 1
fi
echo "       Python version verified: ${PY_VER}"

# 2. Check for venv module
echo "[2/6] Checking Python virtual environment module..."
if ! python3 -m venv --help >/dev/null 2>&1; then
    echo "ERROR: python3-venv is missing. Please run: sudo apt install -y python3-venv" >&2
    exit 1
fi
echo "       python3-venv is available."

# 3. Create Virtual Environment
echo "[3/6] Setting up virtual environment in .venv..."
if [[ ! -d ".venv" ]]; then
    python3 -m venv .venv
    echo "       Virtual environment created at ${APP_DIR}/.venv"
else
    echo "       Existing virtual environment found. Reusing .venv"
fi

# 4. Install Dependencies
echo "[4/6] Installing Python dependencies from requirements.txt..."
"${APP_DIR}/.venv/bin/pip" install --upgrade pip --quiet
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" --quiet
echo "       Dependencies installed successfully."

# 5. Setup logs directory and .env template
echo "[5/6] Preparing directories and configuration..."
mkdir -p "${APP_DIR}/logs"
chmod 750 "${APP_DIR}/logs"

if [[ ! -f "${APP_DIR}/.env" ]]; then
    cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
    chmod 600 "${APP_DIR}/.env"
    echo "       Created .env from template with secure permissions (chmod 600)."
    echo "       IMPORTANT: Remember to edit .env with your real TELEGRAM_BOT_TOKEN!"
else
    chmod 600 "${APP_DIR}/.env"
    echo "       Preserved existing .env file and verified chmod 600 permissions."
fi

# 6. Customize systemd service template for current user and path
echo "[6/6] Adapting systemd service unit..."
if [[ -f "${APP_DIR}/deploy/morning-dashboard.service" ]]; then
    sed -i "s|User=pi|User=${CURRENT_USER}|g" "${APP_DIR}/deploy/morning-dashboard.service"
    sed -i "s|Group=pi|Group=$(id -gn "${CURRENT_USER}")|g" "${APP_DIR}/deploy/morning-dashboard.service"
    sed -i "s|/home/pi/apps/MorningDashboardBot|${APP_DIR}|g" "${APP_DIR}/deploy/morning-dashboard.service"
fi
if [[ -f "${APP_DIR}/deploy/morning-dashboard-oneshot.service" ]]; then
    sed -i "s|User=pi|User=${CURRENT_USER}|g" "${APP_DIR}/deploy/morning-dashboard-oneshot.service"
    sed -i "s|Group=pi|Group=$(id -gn "${CURRENT_USER}")|g" "${APP_DIR}/deploy/morning-dashboard-oneshot.service"
    sed -i "s|/home/pi/apps/MorningDashboardBot|${APP_DIR}|g" "${APP_DIR}/deploy/morning-dashboard-oneshot.service"
fi

echo "================================================================"
echo " Installation Complete!"
echo "================================================================"
echo "Next Steps:"
echo "1. Configure your credentials:"
echo "   nano .env"
echo ""
echo "2. Test Telegram connection:"
echo "   .venv/bin/python src/main.py --test-telegram"
echo ""
echo "3. Run a dry run to verify weather and market data:"
echo "   .venv/bin/python src/main.py --dry-run"
echo ""
echo "4. Install and enable systemd daemon service:"
echo "   sudo cp deploy/morning-dashboard.service /etc/systemd/system/"
echo "   sudo systemctl daemon-reload"
echo "   sudo systemctl enable morning-dashboard.service"
echo "   sudo systemctl start morning-dashboard.service"
echo "   sudo systemctl status morning-dashboard.service"
echo "================================================================"
