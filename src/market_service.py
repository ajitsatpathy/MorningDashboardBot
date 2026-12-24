"""Market data service for financial indices, currencies, and commodities.

Fetches data for Nifty 50, Sensex, Nasdaq, USD/INR, and Gold using Yahoo Finance.
Each asset is fetched independently with retry logic, ensuring that an issue with
one data source never prevents other market assets from displaying.
"""

from __future__ import annotations

import json
import logging
import math
import numbers
from pathlib import Path
import re
import time
from typing import Any, Optional
import requests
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
        exchange = data.get("exchange", "").upper()
        currency = data.get("currency", "")
        prefix = data.get("prefix", "")
        if not prefix and currency.upper() == "INR":
            prefix = "₹"
        elif not prefix and currency.upper() == "USD":
            prefix = "$"

        retries = self.settings.max_retries
        backoff = self.settings.retry_backoff_sec

        logger.debug(f"Fetching market data for {name} ({symbol}) on exchange '{exchange}'...")

        last_error: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                if exchange == "MCX":
                    curr, prev, chg, pct = self._query_mcx_commodity(symbol)
                else:
                    curr, prev, chg, pct = self._query_ticker(symbol)

                if not all(math.isfinite(v) for v in (curr, prev, chg, pct)):
                    raise ValueError(
                        f"Non-finite price data returned for symbol '{symbol}': "
                        f"current={curr}, prev_close={prev}, change={chg}, pct={pct}"
                    )

                item = MarketItem(
                    name=name,
                    symbol=symbol,
                    flag=data.get("flag", ""),
                    current=curr,
                    change=chg,
                    percent_change=pct,
                    prefix=prefix,
                    unit=data.get("unit", ""),
                    decimals=data.get("decimals", 0),
                    show_raw_int=data.get("show_raw_int", False),
                    exchange=exchange,
                    currency=currency,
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
            prefix=prefix,
            unit=data.get("unit", ""),
            decimals=data.get("decimals", 0),
            show_raw_int=data.get("show_raw_int", False),
            exchange=exchange,
            currency=currency,
            error=str(last_error) if last_error else "Data unavailable",
        )

    def _query_mcx_commodity(self, symbol: str) -> tuple[float, float, float, float]:
        """Query MCX commodity quote (e.g. GOLD, SILVER) and return (current, prev_close, change, percent_change)."""
        sym = symbol.upper().strip()
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        # Primary source: Economic Times commodity summary
        try:
            url = f"https://economictimes.indiatimes.com/commoditysummary/symbol-{sym}.cms"
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                html = resp.text
                m_price = re.search(r'class=\"[^\"]*commodityPrice[^\"]*\">([^<]+)<', html)
                if m_price:
                    current = float(m_price.group(1).replace(",", "").strip())
                    prev_close = current
                    m_prev = re.search(r'class=\"[^\"]*previousClosePrice[^\"]*\">([^<]+)<', html)
                    if m_prev:
                        prev_close = float(m_prev.group(1).replace(",", "").strip())

                    change = current - prev_close
                    pct = (change / prev_close) * 100.0 if prev_close != 0 else 0.0

                    m_chg = re.search(r'class=\"[^\"]*perChng[^\"]*\">([^<]+)<', html)
                    if m_chg:
                        m_vals = re.search(
                            r'([+-]?\d+(?:\.\d+)?)\s*\(\s*([+-]?\d+(?:\.\d+)?)%\s*\)', m_chg.group(1)
                        )
                        if m_vals:
                            change = float(m_vals.group(1))
                            pct = float(m_vals.group(2))

                    return current, prev_close, change, pct
        except Exception as et_err:
            logger.warning(f"Failed to fetch MCX commodity '{symbol}' from primary source: {et_err}")

        # Fallback source: Goodreturns retail bullion rates
        try:
            if "GOLD" in sym:
                url = "https://www.goodreturns.in/gold-rates/"
                r = requests.get(url, headers=headers, timeout=10)
                if r.status_code == 200:
                    m = re.search(r'₹\s*(\d{2,3},\d{3})(?:\s*\(([+-]?\d+)\))?', r.text)
                    if m:
                        current = float(m.group(1).replace(",", ""))
                        change = float(m.group(2)) if m.group(2) else 0.0
                        prev_close = current - change
                        pct = (change / prev_close) * 100.0 if prev_close else 0.0
                        return current, prev_close, change, pct
            elif "SILVER" in sym:
                url = "https://www.goodreturns.in/silver-rates/"
                r = requests.get(url, headers=headers, timeout=10)
                if r.status_code == 200:
                    m = re.search(r'₹\s*(\d{2,3},\d{3})', r.text)
                    if m:
                        current = float(m.group(1).replace(",", ""))
                        return current, current, 0.0, 0.0
        except Exception as fb_err:
            logger.warning(f"Failed to fetch MCX commodity '{symbol}' from fallback source: {fb_err}")

        raise ValueError(f"No valid price data found for MCX commodity '{symbol}'")

    @staticmethod
    def _safe_fast_info_float(ticker: Any, attr: str) -> Optional[float]:
        """Safely extract a finite float attribute from yfinance fast_info."""
        try:
            fast_info = getattr(ticker, "fast_info", None)
            if not fast_info:
                return None
            raw = getattr(fast_info, attr, None)
            if raw is None and hasattr(fast_info, "get"):
                raw = fast_info.get(attr)
            if not isinstance(raw, (numbers.Real, str)):
                return None
            val = float(raw)
            return val if math.isfinite(val) else None
        except (TypeError, ValueError, KeyError, AttributeError):
            return None

    def _query_ticker(self, symbol: str) -> tuple[float, float, float, float]:
        """Query ticker via yfinance and return (current, previous_close, change, percent_change)."""
        ticker = yf.Ticker(symbol)

        # Primary extraction: 5-day historical closing prices, dropping NaN/non-finite rows
        # (Yahoo Finance often appends a trailing NaN daily bar during pre-market hours)
        hist = ticker.history(period="5d", interval="1d")
        valid_closes: list[float] = []
        if not hist.empty and "Close" in hist.columns:
            valid_closes = [
                float(val)
                for val in hist["Close"].dropna().tolist()
                if math.isfinite(float(val))
            ]

        if len(valid_closes) >= 2:
            current = valid_closes[-1]
            prev_close = valid_closes[-2]
            change = current - prev_close
            percent_change = (change / prev_close) * 100.0 if prev_close != 0 else 0.0
            return current, prev_close, change, percent_change

        if len(valid_closes) == 1:
            current = valid_closes[0]
            # Check fast_info for previous close
            prev_close = self._safe_fast_info_float(ticker, "previous_close")
            if prev_close is not None and prev_close > 0:
                change = current - prev_close
                pct = (change / prev_close) * 100.0
                return current, prev_close, change, pct
            return current, current, 0.0, 0.0

        # Fallback to fast_info if history returned empty or all NaN
        last_price = self._safe_fast_info_float(ticker, "last_price")
        prev_close = self._safe_fast_info_float(ticker, "previous_close")
        if last_price is not None and prev_close is not None and prev_close > 0:
            chg = last_price - prev_close
            pct = (chg / prev_close) * 100.0
            return last_price, prev_close, chg, pct

        raise ValueError(f"No valid price data returned by yfinance for symbol '{symbol}'")
