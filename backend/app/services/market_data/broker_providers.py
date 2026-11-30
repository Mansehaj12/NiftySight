import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List

import httpx

from app.core.config import settings
from app.services.market_data.base import (
    MarketDataProvider,
    NormalizedBar,
    NormalizedIndex,
    NormalizedQuote,
)
from app.services.market_data.yfinance_provider import CORE_INDICES, SECTOR_INDICES

logger = logging.getLogger(__name__)


class UpstoxProvider(MarketDataProvider):
    """Official Upstox API v2 adapter (requires UPSTOX_ACCESS_TOKEN in .env)."""

    name = "upstox"
    freshness_mode = "LIVE"
    BASE_URL = "https://api.upstox.com/v2"

    def is_configured(self) -> bool:
        return bool(settings.UPSTOX_ACCESS_TOKEN.strip())

    def _headers(self) -> dict:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {settings.UPSTOX_ACCESS_TOKEN.strip()}",
        }

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1d", limit: int = 300) -> List[NormalizedBar]:
        if not self.is_configured():
            return []
        interval_map = {"5m": "5minute", "15m": "15minute", "1h": "60minute", "1d": "day"}
        interval = interval_map.get(timeframe, "day")
        to_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        from_date = (datetime.now(timezone.utc) - timedelta(days=365 if timeframe == "1d" else 30)).strftime("%Y-%m-%d")
        instrument_key = f"NSE_EQ|{symbol.upper()}"
        url = f"{self.BASE_URL}/historical-candle/{instrument_key}/{interval}/{to_date}/{from_date}"
        try:
            resp = httpx.get(url, headers=self._headers(), timeout=10)
            resp.raise_for_status()
            candles = resp.json().get("data", {}).get("candles", [])
            bars = []
            for c in reversed(candles[-limit:]):
                ts = int(datetime.fromisoformat(c[0]).timestamp())
                bars.append(NormalizedBar(ts, float(c[1]), float(c[2]), float(c[3]), float(c[4]), int(c[5])))
            return bars
        except Exception as exc:
            logger.warning("Upstox OHLCV request failed for %s: %s", symbol, exc)
            return []

    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        if not self.is_configured() or not symbols:
            return {}
        keys = ",".join(f"NSE_EQ|{s.upper()}" for s in symbols[:50])
        url = f"{self.BASE_URL}/market-quote/quotes"
        try:
            resp = httpx.get(url, params={"symbol": keys}, headers=self._headers(), timeout=10)
            resp.raise_for_status()
            data = resp.json().get("data", {})
            now = datetime.now(timezone.utc)
            out: Dict[str, NormalizedQuote] = {}
            for _, payload in data.items():
                sym = payload.get("symbol", "").split(":")[-1].replace("-EQ", "")
                ohlc = payload.get("ohlc", {})
                last = float(payload.get("last_price", 0))
                prev = float(ohlc.get("close", last))
                chg = round(last - prev, 2)
                pct = round((chg / prev) * 100, 2) if prev > 0 else 0.0
                out[sym] = NormalizedQuote(
                    symbol=sym,
                    last_price=last,
                    prev_close=prev,
                    open_price=float(ohlc.get("open", last)),
                    day_high=float(ohlc.get("high", last)),
                    day_low=float(ohlc.get("low", last)),
                    volume=int(payload.get("volume", 0)),
                    week_52_high=float(payload.get("upper_circuit_limit", last)),
                    week_52_low=float(payload.get("lower_circuit_limit", last)),
                    change=chg,
                    pct_change=pct,
                    data_source="upstox",
                    freshness_mode="LIVE",
                    updated_at=now,
                )
            return out
        except Exception as exc:
            logger.warning("Upstox quote fetch failed: %s", exc)
            return {}

    def fetch_indices(self) -> List[NormalizedIndex]:
        return []

    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        return []


class KiteConnectProvider(MarketDataProvider):
    """Official Zerodha Kite Connect v3 adapter (requires KITE_API_KEY & KITE_ACCESS_TOKEN)."""

    name = "kite"
    freshness_mode = "LIVE"
    BASE_URL = "https://api.kite.trade"

    def is_configured(self) -> bool:
        return bool(settings.KITE_API_KEY.strip() and settings.KITE_ACCESS_TOKEN.strip())

    def _headers(self) -> dict:
        return {
            "X-Kite-Version": "3",
            "Authorization": f"token {settings.KITE_API_KEY.strip()}:{settings.KITE_ACCESS_TOKEN.strip()}",
        }

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1d", limit: int = 300) -> List[NormalizedBar]:
        # Kite historical API uses numeric instrument tokens mapped from /instruments
        return []

    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        if not self.is_configured() or not symbols:
            return {}
        params = [("i", f"NSE:{s.upper()}") for s in symbols[:100]]
        try:
            resp = httpx.get(f"{self.BASE_URL}/quote", params=params, headers=self._headers(), timeout=10)
            resp.raise_for_status()
            data = resp.json().get("data", {})
            now = datetime.now(timezone.utc)
            out: Dict[str, NormalizedQuote] = {}
            for key, payload in data.items():
                sym = key.split(":")[-1]
                ohlc = payload.get("ohlc", {})
                last = float(payload.get("last_price", 0))
                prev = float(ohlc.get("close", last))
                chg = round(last - prev, 2)
                pct = round((chg / prev) * 100, 2) if prev > 0 else 0.0
                out[sym] = NormalizedQuote(
                    symbol=sym,
                    last_price=last,
                    prev_close=prev,
                    open_price=float(ohlc.get("open", last)),
                    day_high=float(ohlc.get("high", last)),
                    day_low=float(ohlc.get("low", last)),
                    volume=int(payload.get("volume", 0)),
                    week_52_high=float(ohlc.get("high", last)),
                    week_52_low=float(ohlc.get("low", last)),
                    change=chg,
                    pct_change=pct,
                    data_source="kite",
                    freshness_mode="LIVE",
                    updated_at=now,
                )
            return out
        except Exception as exc:
            logger.warning("Kite quote fetch failed: %s", exc)
            return {}

    def fetch_indices(self) -> List[NormalizedIndex]:
        return []

    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        return []


class AngelSmartAPIProvider(MarketDataProvider):
    """Official Angel One SmartAPI adapter (requires ANGEL_API_KEY & ANGEL_ACCESS_TOKEN)."""

    name = "angel_smartapi"
    freshness_mode = "LIVE"

    def is_configured(self) -> bool:
        return bool(settings.ANGEL_API_KEY.strip() and settings.ANGEL_ACCESS_TOKEN.strip())

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1d", limit: int = 300) -> List[NormalizedBar]:
        return []

    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        return {}

    def fetch_indices(self) -> List[NormalizedIndex]:
        return []

    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        return []


__all__ = [
    "UpstoxProvider",
    "KiteConnectProvider",
    "AngelSmartAPIProvider",
    "CORE_INDICES",
    "SECTOR_INDICES",
]
