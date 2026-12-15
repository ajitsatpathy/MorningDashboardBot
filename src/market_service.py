"""Market data service for financial indices, currencies, and commodities.

Fetches data for Nifty 50, Sensex, Nasdaq, USD/INR, and Gold using Yahoo Finance.
Each asset is fetched independently with retry logic, ensuring that an issue with
one data source never prevents other market assets from displaying.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import time
from typing import Any, Optional
import yfinance as yf

from src.config import DEFAULT_TICKERS_FILE, Settings, get_settings
from src.models import MarketDefinition, MarketItem

logger = logging.getLogger(__name__)

# Fallback definitions in case the external configuration file is missing or invalid
FALLBACK_MARKET_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "Nifty 50",
        "symbol": "^NSEI",
        "flag": "🇮🇳",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "Sensex",
        "symbol": "^BSESN",
        "flag": "🇮🇳",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "S&P 500",
        "symbol": "^GSPC",
        "flag": "🇺🇸",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "Dow Jones",
        "symbol": "^DJI",
        "flag": "🇺🇸",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "Nasdaq",
        "symbol": "^IXIC",
        "flag": "🇺🇸",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "Russell 3000",
        "symbol": "^RUT",
        "flag": "🇺🇸",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "USD/INR",
        "symbol": "INR=X",
        "flag": "💵",
        "decimals": 2,
        "show_raw_int": False,
        "prefix": "",
        "unit": "",
    },
    {
        "name": "Gold",
        "symbol": "GC=F",
        "flag": "🥇",
        "decimals": 0,
        "show_raw_int": True,
        "prefix": "$",
        "unit": "/oz",
    },
    {
        "name": "Silver",
        "symbol": "SI=F",
        "flag": "🥈",
        "decimals": 2,
        "show_raw_int": False,
        "prefix": "$",
        "unit": "/oz",
    },
]


def load_market_definitions(
    file_path: Optional[Path | str] = None,
) -> list[dict[str, Any]]:
    """Load and validate market ticker definitions from an external JSON file.

    If file_path is omitted, loads from DEFAULT_TICKERS_FILE (tickers.json).
    Validates entries against MarketDefinition. Falls back to
    FALLBACK_MARKET_DEFINITIONS if the file cannot be found or read.
    """
    target = Path(file_path) if file_path else DEFAULT_TICKERS_FILE
    if not target.exists():
        logger.warning(
            f"Tickers configuration file not found at '{target}'. Falling back to default definitions."
        )
        return [dict(item) for item in FALLBACK_MARKET_DEFINITIONS]

    try:
        with open(target, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        if not isinstance(raw_data, list):
            logger.error(
                f"Tickers file '{target}' must contain a JSON array of objects. Falling back to default definitions."
            )
            return [dict(item) for item in FALLBACK_MARKET_DEFINITIONS]

        validated: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_data):
            if not isinstance(item, dict):
                logger.warning(
                    f"Skipping invalid ticker entry at index {idx} in '{target}': expected JSON object."
                )
                continue
            try:
                definition = MarketDefinition(**item)
                validated.append(definition.model_dump())
            except Exception as val_err:
                logger.warning(
                    f"Skipping invalid ticker entry at index {idx} ({item.get('name', 'unknown')}): {val_err}"
                )

        if not validated:
            logger.warning(
                f"No valid tickers parsed from '{target}'. Falling back to default definitions."
            )
            return [dict(item) for item in FALLBACK_MARKET_DEFINITIONS]

        logger.info(f"Loaded {len(validated)} ticker definition(s) from '{target}'.")
        return validated
    except Exception as err:
        logger.error(
            f"Failed to read tickers configuration file '{target}': {err}. Falling back to default definitions."
        )
        return [dict(item) for item in FALLBACK_MARKET_DEFINITIONS]


# Default definitions loaded from external tickers file (with fallback)
DEFAULT_MARKET_DEFINITIONS: list[dict[str, Any]] = load_market_definitions()


class MarketService:
    """Service to fetch key market indicators with isolated error resilience."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        market_definitions: Optional[list[dict[str, Any]]] = None,
        tickers_file: Optional[Path | str] = None,
    ):
        self.settings = settings or get_settings()
        if market_definitions is not None:
            self.market_definitions = market_definitions
        elif tickers_file is not None:
            self.market_definitions = load_market_definitions(tickers_file)
        else:
            self.market_definitions = load_market_definitions(self.settings.tickers_file)

    def fetch_all_markets(self) -> list[MarketItem]:
        """Fetch all configured market assets.

        Iterates through each asset individually so errors in one asset do not
        block retrieval of others.
        """
        logger.info(f"Starting fetch for {len(self.market_definitions)} market assets...")
        results: list[MarketItem] = []

        for item_def in self.market_definitions:
            market_item = self.fetch_single_market(item_def)
            results.append(market_item)

        success_count = sum(1 for m in results if m.is_available)
        logger.info(
            f"Completed market fetch: {success_count}/{len(results)} assets retrieved successfully."
        )
        return results

    def fetch_single_market(self, item_def: dict[str, Any] | MarketDefinition) -> MarketItem:
        """Fetch a single market asset with retry logic and error isolation."""
        data = item_def.model_dump() if isinstance(item_def, MarketDefinition) else item_def
        name = data["name"]
        symbol = data["symbol"]
        retries = self.settings.max_retries
        backoff = self.settings.retry_backoff_sec

        logger.debug(f"Fetching market data for {name} ({symbol})...")

        last_error: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                curr, prev, chg, pct = self._query_ticker(symbol)
                item = MarketItem(
                    name=name,
                    symbol=symbol,
                    flag=data.get("flag", ""),
                    current=curr,
                    change=chg,
                    percent_change=pct,
                    prefix=data.get("prefix", ""),
                    unit=data.get("unit", ""),
                    decimals=data.get("decimals", 0),
                    show_raw_int=data.get("show_raw_int", False),
                    error=None,
                )
                logger.info(
                    f"Market data fetch success for {name} ({symbol}): "
                    f"value={curr:.2f}, change={chg:+.2f} ({pct:+.2f}%)"
                )
                return item
            except Exception as err:
                last_error = err
                logger.warning(
                    f"Attempt {attempt}/{retries} failed for {name} ({symbol}): {err}"
                )
                if attempt < retries:
                    time.sleep(backoff * attempt)

        logger.error(
            f"Market data fetch permanently failed for {name} ({symbol}) after {retries} attempts: {last_error}"
        )
        return MarketItem(
            name=name,
            symbol=symbol,
            flag=data.get("flag", ""),
            current=None,
            change=None,
            percent_change=None,
            prefix=data.get("prefix", ""),
            unit=data.get("unit", ""),
            decimals=data.get("decimals", 0),
            show_raw_int=data.get("show_raw_int", False),
            error=str(last_error) if last_error else "Data unavailable",
        )

    def _query_ticker(self, symbol: str) -> tuple[float, float, float, float]:
        """Query ticker via yfinance and return (current, previous_close, change, percent_change)."""
        ticker = yf.Ticker(symbol)

        # Primary extraction: 5-day historical closing prices
        hist = ticker.history(period="5d", interval="1d")
        if not hist.empty and len(hist) >= 2:
            current = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2])
            change = current - prev_close
            percent_change = (change / prev_close) * 100.0 if prev_close != 0 else 0.0
            return current, prev_close, change, percent_change

        if not hist.empty and len(hist) == 1:
            current = float(hist["Close"].iloc[-1])
            # Check fast_info for previous close
            fast_info = getattr(ticker, "fast_info", None)
            prev_close = (
                getattr(fast_info, "previous_close", None)
                if fast_info
                else None
            )
            if prev_close and prev_close > 0:
                change = current - float(prev_close)
                pct = (change / float(prev_close)) * 100.0
                return current, float(prev_close), change, pct
            return current, current, 0.0, 0.0

        # Fallback to fast_info if history returned empty
        fast_info = getattr(ticker, "fast_info", None)
        if fast_info:
            last_price = getattr(fast_info, "last_price", None)
            prev_close = getattr(fast_info, "previous_close", None)
            if last_price is not None and prev_close is not None and prev_close > 0:
                curr = float(last_price)
                prev = float(prev_close)
                chg = curr - prev
                pct = (chg / prev) * 100.0
                return curr, prev, chg, pct

        raise ValueError(f"No valid price data returned by yfinance for symbol '{symbol}'")
