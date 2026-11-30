from typing import Any, Dict, List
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

    # Moving averages (short term: 5 & 20; long term: 50 & 200)
    out["sma_5"] = close.rolling(window=5, min_periods=2).mean()
    out["sma_20"] = close.rolling(window=20, min_periods=5).mean()
    out["sma_50"] = close.rolling(window=50, min_periods=10).mean()
    out["sma_200"] = close.rolling(window=200, min_periods=50).mean()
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


def compute_trend_volume_signals(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Evaluate short-term trend (5 & 20 SMA crossover), long-term trend (50 & 200 SMA crossover),
    and volume confirmation for 'When to Buy' entry timing.
    """
    if df.empty or len(df) < 10:
        return {
            "short_term": {"trend": "Neutral", "signal": "Insufficient Data", "sma_5": None, "sma_20": None, "spread_pct": 0.0},
            "long_term": {"trend": "Neutral", "signal": "Insufficient Data", "sma_50": None, "sma_200": None, "spread_pct": 0.0},
            "volume": {"latest": 0, "avg_20": 0, "ratio": 1.0, "confirmed": False, "status": "Insufficient Data"},
            "when_to_buy_verdict": "Wait",
        }

    ind = compute_indicators(df)
    last = ind.iloc[-1]
    lookback = ind.iloc[max(0, len(ind) - 4) : -1]

    def _val(v):
        return round(float(v), 2) if pd.notna(v) and not np.isinf(v) else None

    sma5 = _val(last["sma_5"])
    sma20 = _val(last["sma_20"])
    sma50 = _val(last["sma_50"])
    sma200 = _val(last["sma_200"])

    # Short-term 5 & 20 SMA
    st_trend = "Neutral"
    st_signal = "Sideways"
    st_spread = 0.0
    if sma5 is not None and sma20 is not None and sma20 > 0:
        st_spread = round(((sma5 - sma20) / sma20) * 100.0, 2)
        if sma5 > sma20:
            st_trend = "Bullish"
            crossed = any(
                pd.notna(r["sma_5"]) and pd.notna(r["sma_20"]) and r["sma_5"] <= r["sma_20"]
                for _, r in lookback.iterrows()
            )
            st_signal = "Bullish Crossover (5 > 20)" if crossed else "Bullish Alignment (5 > 20)"
        elif sma5 < sma20:
            st_trend = "Bearish"
            crossed = any(
                pd.notna(r["sma_5"]) and pd.notna(r["sma_20"]) and r["sma_5"] >= r["sma_20"]
                for _, r in lookback.iterrows()
            )
            st_signal = "Bearish Crossover (5 < 20)" if crossed else "Bearish Alignment (5 < 20)"

    # Long-term 50 & 200 SMA
    lt_trend = "Neutral"
    lt_signal = "Insufficient Bars"
    lt_spread = 0.0
    if sma50 is not None and sma200 is not None and sma200 > 0:
        lt_spread = round(((sma50 - sma200) / sma200) * 100.0, 2)
        if sma50 > sma200:
            lt_trend = "Bullish"
            crossed = any(
                pd.notna(r["sma_50"]) and pd.notna(r["sma_200"]) and r["sma_50"] <= r["sma_200"]
                for _, r in lookback.iterrows()
            )
            lt_signal = "Golden Cross (50 > 200)" if crossed else "Long-Term Uptrend (50 > 200)"
        elif sma50 < sma200:
            lt_trend = "Bearish"
            crossed = any(
                pd.notna(r["sma_50"]) and pd.notna(r["sma_200"]) and r["sma_50"] >= r["sma_200"]
                for _, r in lookback.iterrows()
            )
            lt_signal = "Death Cross (50 < 200)" if crossed else "Long-Term Downtrend (50 < 200)"

    # Volume confirmation (ignore zero-volume incomplete final bar if previous bar has volume)
    latest_vol = float(last["volume"]) if pd.notna(last["volume"]) else 0.0
    if latest_vol <= 0 and len(ind) >= 2:
        latest_vol = float(ind.iloc[-2]["volume"]) if pd.notna(ind.iloc[-2]["volume"]) else 0.0
    avg_vol = float(last["vol_sma_20"]) if pd.notna(last["vol_sma_20"]) else latest_vol
    vol_ratio = round(latest_vol / avg_vol, 2) if avg_vol > 0 else 1.0
    vol_confirmed = vol_ratio >= 1.15
    if vol_ratio >= 1.5:
        vol_status = f"Strong Volume Surge ({vol_ratio:.2f}x avg)"
    elif vol_confirmed:
        vol_status = f"Volume Confirmed ({vol_ratio:.2f}x avg)"
    else:
        vol_status = f"Weak Volume ({vol_ratio:.2f}x avg)"

    if st_trend == "Bullish" and lt_trend == "Bullish" and vol_confirmed:
        verdict = "Strong Buy Timing"
    elif st_trend == "Bullish" and (lt_trend == "Bullish" or vol_confirmed):
        verdict = "Bullish Entry Watch"
    elif st_trend == "Bearish" and lt_trend == "Bearish":
        verdict = "Bearish / Avoid"
    else:
        verdict = "Wait / Neutral"

    return {
        "short_term": {
            "trend": st_trend,
            "signal": st_signal,
            "sma_5": sma5,
            "sma_20": sma20,
            "spread_pct": st_spread,
        },
        "long_term": {
            "trend": lt_trend,
            "signal": lt_signal,
            "sma_50": sma50,
            "sma_200": sma200,
            "spread_pct": lt_spread,
        },
        "volume": {
            "latest": int(latest_vol),
            "avg_20": int(avg_vol),
            "ratio": vol_ratio,
            "confirmed": vol_confirmed,
            "status": vol_status,
        },
        "when_to_buy_verdict": verdict,
    }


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
        "sma_5": _series("sma_5"),
        "sma_20": _series("sma_20"),
        "sma_50": _series("sma_50"),
        "sma_200": _series("sma_200"),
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
