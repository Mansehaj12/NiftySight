import logging
import math
from datetime import datetime, timezone
from typing import Dict, List

import pandas as pd
import yfinance as yf

from app.services.market_data.base import (
    MarketDataProvider,
    NormalizedBar,
    NormalizedIndex,
    NormalizedQuote,
)

logger = logging.getLogger(__name__)

CORE_INDICES = [
    ("^NSEI", "NIFTY 50"),
    ("^NSEBANK", "NIFTY BANK"),
    ("^BSESN", "SENSEX"),
    ("^CNXIT", "NIFTY IT"),
    ("^NSMIDCP", "NIFTY NEXT 50"),
]

SECTOR_INDICES = [
    ("^NSEBANK", "Banking"),
    ("^CNXIT", "Information Technology"),
    ("^CNXAUTO", "Automobile"),
    ("^CNXPHARMA", "Pharma & Healthcare"),
    ("^CNXFMCG", "FMCG"),
    ("^CNXMETAL", "Metals & Mining"),
    ("^CNXENERGY", "Energy & Oil"),
    ("^CNXREALTY", "Realty"),
    ("^CNXFIN", "Financial Services"),
]

TIMEFRAME_CONFIG = {
    "5m": ("5m", "5d"),
    "15m": ("15m", "1mo"),
    "1h": ("60m", "3mo"),
    "1d": ("1d", "2y"),
}


def to_yf_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if s.startswith("^") or s.endswith(".NS") or s.endswith(".BO"):
        return s
    return f"{s}.NS"


def _safe_float(val, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


class YFinanceMarketProvider(MarketDataProvider):
    """Legitimate delayed/historical NSE/BSE data adapter backed by Yahoo Finance."""

    name = "yfinance"
    freshness_mode = "DELAYED_15M"

    def is_configured(self) -> bool:
        return True

    def fetch_ohlcv(
        self, symbol: str, timeframe: str = "1d", limit: int = 300
    ) -> List[NormalizedBar]:
        interval, period = TIMEFRAME_CONFIG.get(timeframe, ("1d", "1y"))
        yf_sym = to_yf_symbol(symbol)
        try:
            df = yf.Ticker(yf_sym).history(period=period, interval=interval, auto_adjust=False)
            if df is None or df.empty:
                return []
            df = df.dropna(subset=["Open", "High", "Low", "Close"]).tail(limit)
            bars: List[NormalizedBar] = []
            for idx, row in df.iterrows():
                ts = int(pd.Timestamp(idx).timestamp())
                o = round(_safe_float(row["Open"]), 2)
                h = round(_safe_float(row["High"]), 2)
                l = round(_safe_float(row["Low"]), 2)
                c = round(_safe_float(row["Close"]), 2)
                v = int(_safe_float(row.get("Volume", 0), 0))
                if c <= 0:
                    continue
                bars.append(NormalizedBar(timestamp=ts, open=o, high=h, low=l, close=c, volume=max(0, v)))
            return bars
        except Exception as exc:
            logger.warning("yfinance OHLCV fetch failed for %s (%s): %s", symbol, timeframe, exc)
            return []

    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        if not symbols:
            return {}
        results: Dict[str, NormalizedQuote] = {}
        yf_map = {to_yf_symbol(s): s.upper() for s in symbols}
        yf_tickers = list(yf_map.keys())
        now = datetime.now(timezone.utc)

        try:
            # Download 1y daily bars in chunks to derive accurate latest price, prev close, and 52W range
            chunk_size = 50
            for start in range(0, len(yf_tickers), chunk_size):
                chunk = yf_tickers[start : start + chunk_size]
                data = yf.download(
                    tickers=" ".join(chunk),
                    period="1y",
                    interval="1d",
                    group_by="ticker",
                    progress=False,
                    threads=True,
                )
                if data is None or data.empty:
                    continue

                is_multi = isinstance(data.columns, pd.MultiIndex)
                for yf_sym in chunk:
                    nse_sym = yf_map[yf_sym]
                    try:
                        df = data[yf_sym] if is_multi else data
                        df = df.dropna(subset=["Close"])
                        if df.empty:
                            continue
                        latest = df.iloc[-1]
                        prev = df.iloc[-2] if len(df) >= 2 else latest
                        last_price = round(_safe_float(latest["Close"]), 2)
                        prev_close = round(_safe_float(prev["Close"], last_price), 2)
                        if last_price <= 0:
                            continue
                        change = round(last_price - prev_close, 2)
                        pct_change = round((change / prev_close) * 100, 2) if prev_close > 0 else 0.0
                        w52_high = round(_safe_float(df["High"].max(), last_price), 2)
                        w52_low = round(_safe_float(df["Low"].min(), last_price), 2)
                        hist_bars = [
                            NormalizedBar(
                                timestamp=int(pd.Timestamp(ts_idx).timestamp()),
                                open=round(_safe_float(r["Open"], last_price), 2),
                                high=round(_safe_float(r["High"], last_price), 2),
                                low=round(_safe_float(r["Low"], last_price), 2),
                                close=round(_safe_float(r["Close"], last_price), 2),
                                volume=max(0, int(_safe_float(r.get("Volume", 0), 0))),
                            )
                            for ts_idx, r in df.tail(260).iterrows()
                        ]
                        results[nse_sym] = NormalizedQuote(
                            symbol=nse_sym,
                            last_price=last_price,
                            prev_close=prev_close,
                            open_price=round(_safe_float(latest["Open"], last_price), 2),
                            day_high=round(_safe_float(latest["High"], last_price), 2),
                            day_low=round(_safe_float(latest["Low"], last_price), 2),
                            volume=int(_safe_float(latest.get("Volume", 0), 0)),
                            week_52_high=w52_high,
                            week_52_low=w52_low,
                            change=change,
                            pct_change=pct_change,
                            data_source="yfinance",
                            freshness_mode="DELAYED_15M",
                            updated_at=now,
                            history_bars=hist_bars,
                        )
                    except Exception:
                        continue
        except Exception as exc:
            logger.warning("yfinance batch quote fetch failed: %s", exc)

        return results

    def _fetch_index_group(self, pairs: List[tuple[str, str]]) -> List[NormalizedIndex]:
        now = datetime.now(timezone.utc)
        out: List[NormalizedIndex] = []
        tickers = [p[0] for p in pairs]
        try:
            data = yf.download(
                tickers=" ".join(tickers),
                period="1mo",
                interval="1d",
                group_by="ticker",
                progress=False,
                threads=True,
            )
            if data is None or data.empty:
                return out
            is_multi = isinstance(data.columns, pd.MultiIndex)
            for sym, name in pairs:
                try:
                    df = data[sym] if is_multi else data
                    df = df.dropna(subset=["Close"])
                    if df.empty:
                        continue
                    closes = [round(_safe_float(x), 2) for x in df["Close"].tolist()[-18:]]
                    last_price = closes[-1]
                    prev_close = closes[-2] if len(closes) >= 2 else last_price
                    change = round(last_price - prev_close, 2)
                    pct_change = round((change / prev_close) * 100, 2) if prev_close > 0 else 0.0
                    out.append(
                        NormalizedIndex(
                            symbol=sym,
                            display_name=name,
                            last_price=last_price,
                            prev_close=prev_close,
                            change=change,
                            pct_change=pct_change,
                            sparkline=closes,
                            data_source="yfinance",
                            freshness_mode="DELAYED_15M",
                            updated_at=now,
                        )
                    )
                except Exception:
                    continue
        except Exception as exc:
            logger.warning("yfinance index group fetch failed: %s", exc)
        return out

    def fetch_indices(self) -> List[NormalizedIndex]:
        return self._fetch_index_group(CORE_INDICES)

    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        return self._fetch_index_group(SECTOR_INDICES)

    def fetch_live_intraday_prices(self, symbols: List[str]) -> Dict[str, tuple[float, int]]:
        """
        Fast concurrent regularMarketPrice lookup via yfinance fast_info for live ticking during NSE hours.
        Returns {original_symbol: (latest_price, day_volume)}.
        """
        if not symbols:
            return {}
        from concurrent.futures import ThreadPoolExecutor

        def _fetch_one(orig_sym: str):
            yf_sym = to_yf_symbol(orig_sym)
            try:
                fi = yf.Ticker(yf_sym).fast_info
                px = round(_safe_float(getattr(fi, "last_price", None)), 2)
                vol = int(_safe_float(getattr(fi, "last_volume", 0), 0))
                if px > 0:
                    return orig_sym, (px, vol)
            except Exception as exc:
                logger.debug("fast_info tick failed for %s: %s", orig_sym, exc)
            return orig_sym, None

        out: Dict[str, tuple[float, int]] = {}
        with ThreadPoolExecutor(max_workers=min(16, len(symbols))) as pool:
            for orig_sym, val in pool.map(_fetch_one, symbols):
                if val is not None:
                    out[orig_sym] = val
        return out
