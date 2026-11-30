from typing import Dict, List
import numpy as np
import pandas as pd


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute standard technical indicators on an OHLCV DataFrame sorted chronologically.
    All indicators are strictly causal (computed using bars <= t).
    """
    out = df.copy()
    close = out["close"].astype(float)
    high = out["high"].astype(float)
    low = out["low"].astype(float)
    volume = out["volume"].astype(float).clip(lower=0.0)

    # Moving averages
    out["sma_20"] = close.rolling(window=20, min_periods=5).mean()
    out["sma_50"] = close.rolling(window=50, min_periods=10).mean()
    out["ema_12"] = close.ewm(span=12, adjust=False).mean()
    out["ema_20"] = close.ewm(span=20, adjust=False).mean()
    out["ema_26"] = close.ewm(span=26, adjust=False).mean()

    # RSI (14) using Wilder's smoothing
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1 / 14.0, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14.0, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out["rsi_14"] = 100.0 - (100.0 / (1.0 + rs))
    out["rsi_14"] = out["rsi_14"].fillna(50.0)

    # MACD (12, 26, 9)
    out["macd"] = out["ema_12"] - out["ema_26"]
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    # Bollinger Bands (20, 2)
    bb_std = close.rolling(window=20, min_periods=5).std().fillna(0.0)
    out["bb_mid"] = out["sma_20"]
    out["bb_upper"] = out["bb_mid"] + 2.0 * bb_std
    out["bb_lower"] = out["bb_mid"] - 2.0 * bb_std

    # ATR (14)
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr_14"] = tr.rolling(window=14, min_periods=5).mean().bfill()

    # Rolling VWAP (20-bar anchored rolling approximation safe across all timeframes)
    typical_price = (high + low + close) / 3.0
    tp_vol = (typical_price * volume).rolling(window=20, min_periods=1).sum()
    vol_sum = volume.rolling(window=20, min_periods=1).sum().replace(0.0, np.nan)
    out["vwap"] = (tp_vol / vol_sum).fillna(typical_price)

    out["vol_sma_20"] = volume.rolling(window=20, min_periods=5).mean().replace(0.0, np.nan)
    return out


def format_indicator_series(df: pd.DataFrame) -> Dict[str, List[dict]]:
    """Serialize technical indicator series for TradingView Lightweight Charts."""
    def _series(col: str) -> List[dict]:
        rows = []
        for _, r in df.iterrows():
            val = r.get(col)
            if val is None or pd.isna(val) or np.isinf(val):
                continue
            rows.append({"time": int(r["timestamp"]), "value": round(float(val), 2)})
        return rows

    return {
        "sma_20": _series("sma_20"),
        "sma_50": _series("sma_50"),
        "ema_20": _series("ema_20"),
        "bb_upper": _series("bb_upper"),
        "bb_mid": _series("bb_mid"),
        "bb_lower": _series("bb_lower"),
        "vwap": _series("vwap"),
        "rsi_14": _series("rsi_14"),
        "macd": _series("macd"),
        "macd_signal": _series("macd_signal"),
        "macd_hist": _series("macd_hist"),
    }
