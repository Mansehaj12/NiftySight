import json
import logging
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd

from app.core.config import ARTIFACTS_DIR
from app.ml.features import FEATURE_COLUMNS, FEATURE_LABELS, build_feature_dataframe
from app.ml.trainer import MODEL_VERSION, TIMEFRAMES, train_timeframe

logger = logging.getLogger(__name__)

DISCLAIMER_TEXT = (
    "Model probability is a statistical estimate derived from historical technical patterns and "
    "market context. It is not a guaranteed future price or financial/investment advice."
)

# Cap per-bar move predictions to sensible volatility envelopes per timeframe
MAX_MOVE_PCT = {"5m": 1.25, "15m": 2.0, "1h": 3.5, "1d": 6.5}


@lru_cache(maxsize=8)
def load_artifact(timeframe: str) -> Dict[str, Any]:
    path = ARTIFACTS_DIR / f"model_{timeframe}.joblib"
    if not path.exists():
        logger.info("Artifact for %s not found; running trainer...", timeframe)
        train_timeframe(timeframe)
    return joblib.load(path)


def clear_artifact_cache() -> None:
    load_artifact.cache_clear()


def get_evaluation_summary() -> Dict[str, Any]:
    summary_path = ARTIFACTS_DIR / "evaluation_summary.json"
    if summary_path.exists():
        with open(summary_path, "r", encoding="utf-8") as f:
            return json.load(f)
    summaries = {}
    for tf in TIMEFRAMES:
        art = load_artifact(tf)
        summaries[tf] = {
            k: v
            for k, v in art.items()
            if k not in ("classifier", "regressor", "feature_means", "feature_stds")
        }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summaries, f, indent=2)
    return summaries


def predict_from_bars(
    symbol: str,
    timeframe: str,
    stock_bars,
    index_bars,
    freshness_mode: str,
) -> Dict[str, Any]:
    if not stock_bars or len(stock_bars) < 25:
        raise ValueError(f"Insufficient OHLCV bars ({len(stock_bars) if stock_bars else 0}) for {symbol} ({timeframe})")

    artifact = load_artifact(timeframe)
    clf = artifact["classifier"]
    reg = artifact["regressor"]

    stock_df = pd.DataFrame(
        [
            {
                "timestamp": b.timestamp,
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in stock_bars
        ]
    )
    index_df = (
        pd.DataFrame(
            [
                {
                    "timestamp": b.timestamp,
                    "open": b.open,
                    "high": b.high,
                    "low": b.low,
                    "close": b.close,
                    "volume": b.volume,
                }
                for b in index_bars
            ]
        )
        if index_bars
        else None
    )

    feat_df = build_feature_dataframe(stock_df, index_df, include_targets=False)
    latest_row = feat_df.iloc[-1:].copy()
    for c in FEATURE_COLUMNS:
        latest_row[c] = latest_row[c].replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-5.0, 5.0)

    X_latest = latest_row[FEATURE_COLUMNS]
    proba = clf.predict_proba(X_latest)[0]
    prob_up = float(proba[1]) if len(proba) > 1 else float(proba[0])
    raw_pred_ret = float(reg.predict(X_latest)[0])

    max_move = MAX_MOVE_PCT.get(timeframe, 4.0)
    expected_move_pct = float(np.clip(raw_pred_ret * 100.0, -max_move, max_move))

    # Align direction label with calibrated probability & predicted move
    if prob_up >= 0.53:
        direction = "Bullish"
        confidence = round(min(94.0, max(53.0, prob_up * 100.0)), 1)
        if expected_move_pct < 0.04:
            expected_move_pct = round(max(0.08, abs(expected_move_pct)), 2)
    elif prob_up <= 0.47:
        direction = "Bearish"
        confidence = round(min(94.0, max(53.0, (1.0 - prob_up) * 100.0)), 1)
        if expected_move_pct > -0.04:
            expected_move_pct = round(-max(0.08, abs(expected_move_pct)), 2)
    else:
        direction = "Neutral"
        confidence = round(50.0 + abs(prob_up - 0.5) * 100.0, 1)

    current_price = round(float(stock_df["close"].iloc[-1]), 2)
    estimated_price = round(current_price * (1.0 + expected_move_pct / 100.0), 2)

    # Uncertainty band from test MAE & latest ATR
    mae_pct = float(artifact["test_metrics"].get("mae", 0.6))
    band_pct = max(mae_pct, 0.25)
    price_range_low = round(estimated_price * (1.0 - band_pct / 100.0), 2)
    price_range_high = round(estimated_price * (1.0 + band_pct / 100.0), 2)

    # Rank contributing technical indicators for this specific stock & bar
    means = artifact.get("feature_means", {})
    stds = artifact.get("feature_stds", {})
    imp_map = {item["feature"]: item["importance"] for item in artifact.get("feature_importance", [])}
    drivers: List[Dict[str, Any]] = []
    for col in FEATURE_COLUMNS:
        val = float(X_latest[col].iloc[0])
        z = (val - float(means.get(col, 0.0))) / (float(stds.get(col, 1.0)) or 1.0)
        score = abs(z) * float(imp_map.get(col, 0.01))
        drivers.append(
            {
                "feature": col,
                "indicator": FEATURE_LABELS.get(col, col),
                "raw_value": round(val, 4),
                "importance": round(float(imp_map.get(col, 0.0)), 4),
                "z_score": round(z, 2),
                "impact_score": round(score, 4),
                "signal": "Bullish" if z > 0.25 else ("Bearish" if z < -0.25 else "Neutral"),
            }
        )
    top_drivers = sorted(drivers, key=lambda d: d["impact_score"], reverse=True)[:5]

    # Stock-specific recent actual vs predicted backtest series (last 20 valid bars)
    hist_df = feat_df.dropna(subset=FEATURE_COLUMNS).tail(21).copy()
    history_comparison: List[Dict[str, Any]] = []
    if len(hist_df) >= 6:
        for c in FEATURE_COLUMNS:
            hist_df[c] = hist_df[c].replace([np.inf, -np.inf], 0.0).clip(-5.0, 5.0)
        hist_rets = reg.predict(hist_df[FEATURE_COLUMNS])
        rows_list = hist_df.to_dict("records")
        for idx_i in range(len(rows_list) - 1):
            cur_r = rows_list[idx_i]
            nxt_r = rows_list[idx_i + 1]
            p_ret = float(np.clip(hist_rets[idx_i] * 100.0, -max_move, max_move))
            pred_px = round(float(cur_r["close"]) * (1.0 + p_ret / 100.0), 2)
            act_px = round(float(nxt_r["close"]), 2)
            dt_str = datetime.fromtimestamp(int(nxt_r["timestamp"]), tz=timezone.utc).strftime(
                "%d %b %H:%M" if timeframe != "1d" else "%d %b"
            )
            history_comparison.append(
                {
                    "timestamp": int(nxt_r["timestamp"]),
                    "label": dt_str,
                    "actual_price": act_px,
                    "predicted_price": pred_px,
                }
            )

    return {
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "current_price": current_price,
        "predicted_direction": direction,
        "estimated_price": estimated_price,
        "price_range_low": price_range_low,
        "price_range_high": price_range_high,
        "expected_move_pct": round(expected_move_pct, 2),
        "confidence": confidence,
        "prob_up": round(prob_up * 100.0, 1),
        "top_drivers": top_drivers,
        "historical_comparison": history_comparison,
        "model_name": artifact.get("model_name", "LightGBM"),
        "model_version": artifact.get("model_version", MODEL_VERSION),
        "historical_performance": artifact.get("test_metrics", {}),
        "evaluation_window": f"{artifact.get('date_range_start')} to {artifact.get('date_range_end')}",
        "dataset_size": artifact.get("total_samples", 0),
        "freshness_mode": freshness_mode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": DISCLAIMER_TEXT,
    }
