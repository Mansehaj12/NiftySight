from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.ml.indicators import compute_indicators

FEATURE_COLUMNS: List[str] = [
    "ret_1",
    "ret_2",
    "ret_3",
    "ret_5",
    "ret_10",
    "price_vs_sma20",
    "price_vs_sma50",
    "sma20_vs_sma50",
    "price_vs_ema20",
    "price_vs_vwap",
    "rsi_14",
    "rsi_slope",
    "macd_norm",
    "macd_hist_norm",
    "bb_pct_b",
    "bb_bandwidth",
    "atr_pct",
    "volatility_10",
    "volatility_20",
    "volume_zscore",
    "volume_ratio_20",
    "candle_body_pct",
    "upper_wick_pct",
    "lower_wick_pct",
    "momentum_10",
    "index_ret_1",
    "index_ret_5",
    "rel_strength_5",
]

FEATURE_LABELS: Dict[str, str] = {
    "ret_1": "1-Bar Price Return",
    "ret_2": "2-Bar Price Return",
    "ret_3": "3-Bar Price Return",
    "ret_5": "5-Bar Momentum Return",
    "ret_10": "10-Bar Trend Return",
    "price_vs_sma20": "Price / SMA 20 Deviation",
    "price_vs_sma50": "Price / SMA 50 Deviation",
    "sma20_vs_sma50": "SMA 20 / SMA 50 Crossover Spread",
    "price_vs_ema20": "Price / EMA 20 Deviation",
    "price_vs_vwap": "Price / VWAP Deviation",
    "rsi_14": "RSI (14) Momentum",
    "rsi_slope": "RSI (14) 3-Bar Slope",
    "macd_norm": "MACD Normalized",
    "macd_hist_norm": "MACD Histogram Momentum",
    "bb_pct_b": "Bollinger %B Position",
    "bb_bandwidth": "Bollinger Bandwidth",
    "atr_pct": "ATR (14) Volatility %",
    "volatility_10": "10-Bar Realized Volatility",
    "volatility_20": "20-Bar Realized Volatility",
    "volume_zscore": "Volume Z-Score (20)",
    "volume_ratio_20": "Volume / 20-Bar Avg",
    "candle_body_pct": "Candle Body Strength",
    "upper_wick_pct": "Upper Wick Rejection",
    "lower_wick_pct": "Lower Wick Support",
    "momentum_10": "10-Bar Rate of Change",
    "index_ret_1": "NIFTY 50 1-Bar Return",
    "index_ret_5": "NIFTY 50 5-Bar Return",
    "rel_strength_5": "Relative Strength vs NIFTY 50",
}


def build_feature_dataframe(
    stock_df: pd.DataFrame,
    index_df: Optional[pd.DataFrame] = None,
    include_targets: bool = True,
) -> pd.DataFrame:
    """
    Build strictly causal ML features from OHLCV data (+ optional NIFTY 50 index bars).
    When include_targets=True, targets are next-bar direction and return (shift(-1)),
    never mixed into input features.
    """
    df = stock_df.sort_values("timestamp").reset_index(drop=True)
    df = compute_indicators(df)

    close = df["close"].astype(float).replace(0.0, np.nan)
    open_p = df["open"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    volume = df["volume"].astype(float)

    df["ret_1"] = close.pct_change(1)
    df["ret_2"] = close.pct_change(2)
    df["ret_3"] = close.pct_change(3)
    df["ret_5"] = close.pct_change(5)
    df["ret_10"] = close.pct_change(10)

    df["price_vs_sma20"] = (close - df["sma_20"]) / df["sma_20"].replace(0.0, np.nan)
    df["price_vs_sma50"] = (close - df["sma_50"]) / df["sma_50"].replace(0.0, np.nan)
    df["sma20_vs_sma50"] = (df["sma_20"] - df["sma_50"]) / df["sma_50"].replace(0.0, np.nan)
    df["price_vs_ema20"] = (close - df["ema_20"]) / df["ema_20"].replace(0.0, np.nan)
    df["price_vs_vwap"] = (close - df["vwap"]) / df["vwap"].replace(0.0, np.nan)

    df["rsi_slope"] = df["rsi_14"].diff(3)
    df["macd_norm"] = df["macd"] / close
    df["macd_hist_norm"] = df["macd_hist"] / close

    bb_range = (df["bb_upper"] - df["bb_lower"]).replace(0.0, np.nan)
    df["bb_pct_b"] = ((close - df["bb_lower"]) / bb_range).fillna(0.5)
    df["bb_bandwidth"] = (bb_range / df["bb_mid"].replace(0.0, np.nan)).fillna(0.0)

    df["atr_pct"] = (df["atr_14"] / close).fillna(0.0)
    df["volatility_10"] = df["ret_1"].rolling(10, min_periods=5).std().fillna(0.0)
    df["volatility_20"] = df["ret_1"].rolling(20, min_periods=5).std().fillna(0.0)

    vol_mean = volume.rolling(20, min_periods=5).mean()
    vol_std = volume.rolling(20, min_periods=5).std().replace(0.0, np.nan)
    df["volume_zscore"] = ((volume - vol_mean) / vol_std).clip(-4.0, 4.0).fillna(0.0)
    df["volume_ratio_20"] = (volume / vol_mean.replace(0.0, np.nan)).clip(0.0, 6.0).fillna(1.0)

    candle_range = (high - low).replace(0.0, np.nan)
    df["candle_body_pct"] = ((close - open_p) / close).fillna(0.0)
    df["upper_wick_pct"] = ((high - np.maximum(open_p, close)) / candle_range).fillna(0.0)
    df["lower_wick_pct"] = ((np.minimum(open_p, close) - low) / candle_range).fillna(0.0)
    df["momentum_10"] = close / close.shift(10) - 1.0

    # Align NIFTY 50 benchmark returns causally using merge_asof (backward)
    if index_df is not None and not index_df.empty:
        idx = index_df.sort_values("timestamp")[["timestamp", "close"]].copy()
        idx["index_ret_1"] = idx["close"].pct_change(1).fillna(0.0)
        idx["index_ret_5"] = idx["close"].pct_change(5).fillna(0.0)
        merged = pd.merge_asof(
            df[["timestamp"]].sort_values("timestamp"),
            idx[["timestamp", "index_ret_1", "index_ret_5"]],
            on="timestamp",
            direction="backward",
        )
        df["index_ret_1"] = merged["index_ret_1"].fillna(0.0).values
        df["index_ret_5"] = merged["index_ret_5"].fillna(0.0).values
    else:
        df["index_ret_1"] = 0.0
        df["index_ret_5"] = 0.0

    df["rel_strength_5"] = df["ret_5"] - df["index_ret_5"]

    if include_targets:
        df["target_return"] = close.shift(-1) / close - 1.0
        df["target_direction"] = (df["target_return"] > 0.0).astype(int)
        df["target_next_close"] = close.shift(-1)

    return df


def extract_clean_training_rows(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, pd.Series]:
    cols = FEATURE_COLUMNS + ["target_direction", "target_return", "timestamp", "close", "target_next_close"]
    clean = df.dropna(subset=cols).copy()
    for c in FEATURE_COLUMNS:
        clean[c] = clean[c].replace([np.inf, -np.inf], 0.0).clip(-5.0, 5.0)
    # Clip extreme return outliers only on target regression training stability
    clean["target_return"] = clean["target_return"].clip(-0.15, 0.15)
    return clean, clean["target_direction"].astype(int), clean["target_return"].astype(float)
