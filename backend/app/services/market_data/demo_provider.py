import hashlib
import math
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from app.services.market_data.base import (
    MarketDataProvider,
    NormalizedBar,
    NormalizedIndex,
    NormalizedQuote,
)
from app.services.market_data.yfinance_provider import CORE_INDICES, SECTOR_INDICES

# Reference baseline prices (used ONLY in offline DEMO_MODE; clearly labeled DEMO_MODE in API & UI)
DEMO_REFERENCE_PRICES = {
    "RELIANCE": 1389.00,
    "TCS": 3942.50,
    "HDFCBANK": 1748.20,
    "INFY": 1865.40,
    "ICICIBANK": 1296.80,
    "SBIN": 834.60,
    "BHARTIARTL": 1612.30,
    "ITC": 478.90,
    "LT": 3640.00,
    "TATAMOTORS": 812.45,
    "AXISBANK": 1156.10,
    "KOTAKBANK": 1764.30,
    "SUNPHARMA": 1814.70,
    "BAJFINANCE": 6895.00,
    "HINDUNILVR": 2482.60,
    "MARUTI": 11340.00,
    "WIPRO": 574.20,
    "HCLTECH": 1842.90,
    "NTPC": 368.40,
    "ONGC": 258.75,
    "POWERGRID": 324.60,
    "TITAN": 3318.50,
    "ASIANPAINT": 2496.10,
    "ADANIENT": 2418.00,
    "TATASTEEL": 146.80,
}

DEMO_INDEX_PRICES = {
    "^NSEI": 25841.10,
    "^NSEBANK": 63905.55,
    "^BSESN": 84092.88,
    "^CNXIT": 32867.30,
    "^NSMIDCP": 73243.15,
    "^CNXAUTO": 28377.95,
    "^CNXPHARMA": 29147.15,
    "^CNXFMCG": 49628.95,
    "^CNXMETAL": 11928.00,
    "^CNXENERGY": 37124.50,
    "^CNXREALTY": 976.35,
    "^CNXFIN": 30693.65,
}


def _symbol_seed(symbol: str) -> int:
    return int(hashlib.md5(symbol.encode("utf-8")).hexdigest()[:8], 16)


class DemoMarketProvider(MarketDataProvider):
    """Deterministic historical-like sample provider used ONLY when offline or in explicit DEMO_MODE."""

    name = "demo_snapshot"
    freshness_mode = "DEMO_MODE"

    def is_configured(self) -> bool:
        return True

    def _base_price(self, symbol: str) -> float:
        sym = symbol.upper().replace(".NS", "")
        if sym in DEMO_REFERENCE_PRICES:
            return DEMO_REFERENCE_PRICES[sym]
        if sym in DEMO_INDEX_PRICES:
            return DEMO_INDEX_PRICES[sym]
        seed = _symbol_seed(sym)
        return round(180.0 + (seed % 3800) + ((seed % 97) / 100.0), 2)

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1d", limit: int = 300) -> List[NormalizedBar]:
        base = self._base_price(symbol)
        seed = _symbol_seed(symbol)
        step_seconds = {"5m": 300, "15m": 900, "1h": 3600, "1d": 86400}.get(timeframe, 86400)
        vol_scale = {"5m": 0.0022, "15m": 0.0038, "1h": 0.0065, "1d": 0.014}.get(timeframe, 0.014)

        now_ts = int(datetime(2026, 11, 30, 10, 30, tzinfo=timezone.utc).timestamp())
        bars: List[NormalizedBar] = []
        price = base * 0.92
        for i in range(limit):
            ts = now_ts - (limit - i) * step_seconds
            wave = math.sin((i + (seed % 31)) * 0.23) * 0.6 + math.cos((i + seed % 17) * 0.11) * 0.4
            drift = 0.00035 + wave * vol_scale
            o = round(price, 2)
            c = round(max(10.0, o * (1 + drift)), 2)
            spread = abs(c - o) + o * vol_scale * 0.45
            h = round(max(o, c) + spread * 0.55, 2)
            l = round(max(5.0, min(o, c) - spread * 0.5), 2)
            volume = int(120000 + ((seed + i * 7919) % 1800000))
            bars.append(NormalizedBar(timestamp=ts, open=o, high=h, low=l, close=c, volume=volume))
            price = c
        return bars

    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        now = datetime.now(timezone.utc)
        out: Dict[str, NormalizedQuote] = {}
        for sym in symbols:
            bars = self.fetch_ohlcv(sym, "1d", limit=60)
            if not bars:
                continue
            last = bars[-1]
            prev = bars[-2] if len(bars) >= 2 else last
            chg = round(last.close - prev.close, 2)
            pct = round((chg / prev.close) * 100, 2) if prev.close > 0 else 0.0
            out[sym.upper()] = NormalizedQuote(
                symbol=sym.upper(),
                last_price=last.close,
                prev_close=prev.close,
                open_price=last.open,
                day_high=last.high,
                day_low=last.low,
                volume=last.volume,
                week_52_high=round(max(b.high for b in bars) * 1.06, 2),
                week_52_low=round(min(b.low for b in bars) * 0.91, 2),
                change=chg,
                pct_change=pct,
                data_source="demo_snapshot",
                freshness_mode="DEMO_MODE",
                updated_at=now,
            )
        return out

    def _demo_indices(self, pairs: List[tuple[str, str]]) -> List[NormalizedIndex]:
        now = datetime.now(timezone.utc)
        out: List[NormalizedIndex] = []
        for sym, name in pairs:
            bars = self.fetch_ohlcv(sym, "1d", limit=18)
            closes = [b.close for b in bars]
            last = closes[-1]
            prev = closes[-2]
            chg = round(last - prev, 2)
            pct = round((chg / prev) * 100, 2) if prev > 0 else 0.0
            out.append(
                NormalizedIndex(
                    symbol=sym,
                    display_name=name,
                    last_price=last,
                    prev_close=prev,
                    change=chg,
                    pct_change=pct,
                    sparkline=closes,
                    data_source="demo_snapshot",
                    freshness_mode="DEMO_MODE",
                    updated_at=now,
                )
            )
        return out

    def fetch_indices(self) -> List[NormalizedIndex]:
        return self._demo_indices(CORE_INDICES)

    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        return self._demo_indices(SECTOR_INDICES)
