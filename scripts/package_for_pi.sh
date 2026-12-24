#!/usr/bin/env bash
# ==============================================================================
# scripts/package_for_pi.sh
#
# Packages MorningDashboardBot on macOS for deployment to Raspberry Pi 4.
# Produces a versioned tar.gz archive and a SHA-256 checksum in dist/.
# Rigorously excludes virtual environments, git history, cache files, and
# any .env files containing sensitive API tokens or chat IDs.
# ==============================================================================

set -euo pipefail

# Ensure script is executed from the project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "================================================================"
echo " Packaging MorningDashboardBot for Raspberry Pi Deployment"
echo "================================================================"

# 1. Validate required source files and configurations
echo "[1/6] Validating required project files..."
REQUIRED_FILES=(
    "pyproject.toml"
    "requirements.txt"
    "tickers.json"
    ".env.example"
    "app_config.json"
    "src/main.py"
    "src/config.py"
    "src/models.py"
    "src/scheduler.py"
    "src/market_service.py"
    "src/weather_service.py"
    "src/formatter.py"
    "src/telegram_service.py"
)

for file in "${REQUIRED_FILES[@]}"; do
    if [[ ! -f "${file}" ]]; then
        echo "ERROR: Required file '${file}' is missing! Aborting." >&2
        exit 1
    fi
done
echo "       All required project files verified."

# 2. Extract version from pyproject.toml
echo "[2/6] Detecting application version..."
VERSION=$(grep -E '^version\s*=' pyproject.toml | head -n 1 | cut -d'"' -f2 | tr -d ' ')
if [[ -z "${VERSION}" ]]; then
    VERSION="1.0.0"
    echo "       Warning: Could not parse version from pyproject.toml. Falling back to v${VERSION}."
else
    echo "       Target version: v${VERSION}"
fi

# 3. Prepare output directory
DIST_DIR="${PROJECT_ROOT}/dist"
mkdir -p "${DIST_DIR}"
mkdir -p "${PROJECT_ROOT}/docs"
ARCHIVE_NAME="MorningDashboardBot-v${VERSION}.tar.gz"
ARCHIVE_PATH="${DIST_DIR}/${ARCHIVE_NAME}"
CHECKSUM_PATH="${ARCHIVE_PATH}.sha256"

# 4. Create deployment archive
echo "[3/6] Building archive '${ARCHIVE_NAME}'..."
rm -f "${ARCHIVE_PATH}" "${CHECKSUM_PATH}"

tar --exclude='.git' \
    --exclude='.git*' \
    --exclude='.venv' \
    --exclude='venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.pyo' \
    --exclude='.pytest_cache' \
    --exclude='.DS_Store' \
    --exclude='*/.DS_Store' \
    --exclude='logs/*.log' \
    --exclude='logs' \
    --exclude='dist' \
    --exclude='.env' \
    --exclude='.env.dev' \
    --exclude='.env.prod' \
    --exclude='.env.local' \
    --exclude='.env.test' \
    --exclude='.env.staging' \
    --exclude='.env.bak' \
    --exclude='*.bak' \
    --exclude='*.swp' \
    --exclude='*.swo' \
    -czf "${ARCHIVE_PATH}" \
    pyproject.toml \
    requirements.txt \
    tickers.json \
    .env.example \
    .env.dev.example \
    app_config.json \
    README.md \
    src \
    deploy \
    scripts \
    docs

# 5. Security audit: Verify no secrets or credentials leaked into the archive
echo "[4/6] Performing security audit on package contents..."
LEAKED_FILES=$(tar -tzf "${ARCHIVE_PATH}" | grep -E '(^\.env$|^\.env\.|/\.env$|/\.env\.)' | grep -v -E '\.example$' || true)

if [[ -n "${LEAKED_FILES}" ]]; then
    echo "SECURITY CRITICAL ERROR: Found secret environment file(s) in archive:" >&2
    echo "${LEAKED_FILES}" >&2
    rm -f "${ARCHIVE_PATH}"
    echo "Archive deleted to protect credentials. Aborting." >&2
    exit 1
fi

# Verify that .env.example is present
if ! tar -tzf "${ARCHIVE_PATH}" | grep -q '\.env\.example'; then
    echo "ERROR: .env.example was not included in the archive!" >&2
    exit 1
fi
echo "       Security audit passed: .env.example included, no secret files detected."

# 6. Generate SHA-256 checksum
echo "[5/6] Generating SHA-256 checksum..."
if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "${ARCHIVE_PATH}" | awk '{print $1}' > "${CHECKSUM_PATH}"
elif command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${ARCHIVE_PATH}" | awk '{print $1}' > "${CHECKSUM_PATH}"
fi
CHECKSUM=$(cat "${CHECKSUM_PATH}")

ARCHIVE_SIZE=$(du -h "${ARCHIVE_PATH}" | cut -f1 | tr -d ' ')

echo "[6/6] Packaging complete!"
echo "================================================================"
echo " Package Summary:"
echo "   Archive:  ${ARCHIVE_PATH}"
echo "   Size:     ${ARCHIVE_SIZE}"
echo "   SHA-256:  ${CHECKSUM}"
echo "================================================================"
echo "Next step: Transfer to Raspberry Pi using SCP:"
echo "   scp ${ARCHIVE_PATH} <PI_USERNAME>@<PI_IP_ADDRESS>:/home/<PI_USERNAME>/"
echo "================================================================"
