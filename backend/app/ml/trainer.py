import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    recall_score,
    root_mean_squared_error,
)
from xgboost import XGBClassifier, XGBRegressor

from app.core.config import ARTIFACTS_DIR
from app.ml.features import FEATURE_COLUMNS, FEATURE_LABELS, build_feature_dataframe, extract_clean_training_rows
from app.services.market_data.demo_provider import DemoMarketProvider
from app.services.market_data.yfinance_provider import YFinanceMarketProvider

logger = logging.getLogger(__name__)

TRAINING_UNIVERSE = [
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "ICICIBANK",
    "SBIN",
    "BHARTIARTL",
    "LT",
    "ITC",
    "AXISBANK",
    "KOTAKBANK",
    "SUNPHARMA",
    "BAJFINANCE",
    "MARUTI",
    "TATASTEEL",
]

MODEL_VERSION = "v1.4.0-wf"
TIMEFRAMES = ["5m", "15m", "1h", "1d"]


def _build_candidate_models(random_state: int = 42) -> Dict[str, Tuple[Any, Any]]:
    return {
        "LightGBM": (
            LGBMClassifier(
                n_estimators=180,
                learning_rate=0.04,
                max_depth=5,
                num_leaves=24,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=random_state,
                verbose=-1,
            ),
            LGBMRegressor(
                n_estimators=180,
                learning_rate=0.04,
                max_depth=5,
                num_leaves=24,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=random_state,
                verbose=-1,
            ),
        ),
        "XGBoost": (
            XGBClassifier(
                n_estimators=180,
                learning_rate=0.04,
                max_depth=4,
                subsample=0.85,
                colsample_bytree=0.85,
                eval_metric="logloss",
                random_state=random_state,
                n_jobs=2,
            ),
            XGBRegressor(
                n_estimators=180,
                learning_rate=0.04,
                max_depth=4,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=random_state,
                n_jobs=2,
            ),
        ),
        "RandomForest": (
            RandomForestClassifier(
                n_estimators=160,
                max_depth=8,
                min_samples_leaf=8,
                random_state=random_state,
                n_jobs=2,
            ),
            RandomForestRegressor(
                n_estimators=160,
                max_depth=8,
                min_samples_leaf=8,
                random_state=random_state,
                n_jobs=2,
            ),
        ),
    }


def _bars_to_df(bars) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "timestamp": b.timestamp,
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in bars
        ]
    )


def _load_training_dataset(timeframe: str) -> Tuple[pd.DataFrame, str]:
    yf_provider = YFinanceMarketProvider()
    demo_provider = DemoMarketProvider()

    limit = 600 if timeframe == "1d" else 450
    idx_bars = yf_provider.fetch_ohlcv("^NSEI", timeframe=timeframe, limit=limit)
    data_source = "yfinance_nse_historical"
    if len(idx_bars) < 60:
        idx_bars = demo_provider.fetch_ohlcv("^NSEI", timeframe=timeframe, limit=limit)
        data_source = "demo_snapshot_fallback"
    idx_df = _bars_to_df(idx_bars)

    frames: List[pd.DataFrame] = []
    for sym in TRAINING_UNIVERSE:
        bars = yf_provider.fetch_ohlcv(sym, timeframe=timeframe, limit=limit) if data_source == "yfinance_nse_historical" else []
        if len(bars) < 60:
            if data_source == "yfinance_nse_historical":
                continue
            bars = demo_provider.fetch_ohlcv(sym, timeframe=timeframe, limit=limit)
        raw_df = _bars_to_df(bars)
        feat_df = build_feature_dataframe(raw_df, idx_df, include_targets=True)
        feat_df["symbol"] = sym
        clean_df, _, _ = extract_clean_training_rows(feat_df)
        if not clean_df.empty:
            frames.append(clean_df)

    if not frames:
        # Fallback if live yfinance fetch yielded insufficient bars
        data_source = "demo_snapshot_fallback"
        idx_df = _bars_to_df(demo_provider.fetch_ohlcv("^NSEI", timeframe=timeframe, limit=limit))
        for sym in TRAINING_UNIVERSE:
            raw_df = _bars_to_df(demo_provider.fetch_ohlcv(sym, timeframe=timeframe, limit=limit))
            feat_df = build_feature_dataframe(raw_df, idx_df, include_targets=True)
            feat_df["symbol"] = sym
            clean_df, _, _ = extract_clean_training_rows(feat_df)
            frames.append(clean_df)

    combined = pd.concat(frames, ignore_index=True)
    # Chronological global ordering prevents future cross-stock timestamp leakage
    combined = combined.sort_values(["timestamp", "symbol"]).reset_index(drop=True)
    return combined, data_source


def _evaluate_predictions(
    y_true_dir: np.ndarray,
    y_pred_dir: np.ndarray,
    y_true_ret: np.ndarray,
    y_pred_ret: np.ndarray,
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true_dir, y_pred_dir))
    prec = float(precision_score(y_true_dir, y_pred_dir, zero_division=0))
    rec = float(recall_score(y_true_dir, y_pred_dir, zero_division=0))
    f1 = float(f1_score(y_true_dir, y_pred_dir, zero_division=0))
    dir_acc = float(np.mean((y_pred_ret > 0) == (y_true_ret > 0)))
    mae_pct = float(mean_absolute_error(y_true_ret * 100.0, y_pred_ret * 100.0))
    rmse_pct = float(root_mean_squared_error(y_true_ret * 100.0, y_pred_ret * 100.0))
    cm = confusion_matrix(y_true_dir, y_pred_dir, labels=[0, 1]).tolist()
    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "directional_accuracy": round(dir_acc, 4),
        "mae": round(mae_pct, 4),
        "rmse": round(rmse_pct, 4),
        "confusion_matrix": cm,
    }


def _walk_forward_validation(
    df: pd.DataFrame, model_name: str, n_folds: int = 3
) -> List[Dict[str, Any]]:
    """Expanding-window walk-forward validation over strictly chronological segments."""
    n = len(df)
    fold_size = max(50, n // (n_folds + 2))
    folds: List[Dict[str, Any]] = []
    for fold_idx in range(n_folds):
        train_end = fold_size * (fold_idx + 2)
        test_end = min(n, train_end + fold_size)
        if test_end - train_end < 20:
            break
        train_slice = df.iloc[:train_end]
        test_slice = df.iloc[train_end:test_end]
        clf, reg = _build_candidate_models(42 + fold_idx)[model_name]
        clf.fit(train_slice[FEATURE_COLUMNS], train_slice["target_direction"])
        reg.fit(train_slice[FEATURE_COLUMNS], train_slice["target_return"])
        p_dir = clf.predict(test_slice[FEATURE_COLUMNS])
        p_ret = reg.predict(test_slice[FEATURE_COLUMNS])
        metrics = _evaluate_predictions(
            test_slice["target_direction"].values,
            p_dir,
            test_slice["target_return"].values,
            p_ret,
        )
        start_dt = datetime.fromtimestamp(int(test_slice["timestamp"].iloc[0]), tz=timezone.utc).strftime("%Y-%m-%d")
        end_dt = datetime.fromtimestamp(int(test_slice["timestamp"].iloc[-1]), tz=timezone.utc).strftime("%Y-%m-%d")
        folds.append(
            {
                "fold": fold_idx + 1,
                "train_samples": int(len(train_slice)),
                "test_samples": int(len(test_slice)),
                "period": f"{start_dt} to {end_dt}",
                "accuracy": metrics["accuracy"],
                "f1_score": metrics["f1_score"],
                "directional_accuracy": metrics["directional_accuracy"],
                "mae": metrics["mae"],
            }
        )
    return folds


def train_timeframe(timeframe: str) -> Dict[str, Any]:
    df, data_source = _load_training_dataset(timeframe)
    n = len(df)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    train_df = df.iloc[:train_end]
    val_df = df.iloc[train_end:val_end]
    test_df = df.iloc[val_end:]

    X_train, y_train_dir, y_train_ret = (
        train_df[FEATURE_COLUMNS],
        train_df["target_direction"].values,
        train_df["target_return"].values,
    )
    X_val, y_val_dir, y_val_ret = (
        val_df[FEATURE_COLUMNS],
        val_df["target_direction"].values,
        val_df["target_return"].values,
    )
    X_test, y_test_dir, y_test_ret = (
        test_df[FEATURE_COLUMNS],
        test_df["target_direction"].values,
        test_df["target_return"].values,
    )

    candidates = _build_candidate_models()
    leaderboard: List[Dict[str, Any]] = []
    best_name = None
    best_score = -999.0
    best_pair = None

    for name, (clf, reg) in candidates.items():
        clf.fit(X_train, y_train_dir)
        reg.fit(X_train, y_train_ret)

        val_pred_dir = clf.predict(X_val)
        val_pred_ret = reg.predict(X_val)
        val_metrics = _evaluate_predictions(y_val_dir, val_pred_dir, y_val_ret, val_pred_ret)

        # Selection score prioritizes out-of-sample validation F1 + directional accuracy - MAE penalty
        val_score = val_metrics["f1_score"] * 0.5 + val_metrics["directional_accuracy"] * 0.5 - val_metrics["mae"] * 0.02
        leaderboard.append({"model_name": name, "val_metrics": val_metrics, "selection_score": round(val_score, 4)})
        if val_score > best_score:
            best_score = val_score
            best_name = name
            best_pair = (clf, reg)

    # Re-fit winning model on train + val, evaluate strictly on untouched chronological test set
    trainval_df = df.iloc[:val_end]
    win_clf, win_reg = _build_candidate_models()[best_name]
    win_clf.fit(trainval_df[FEATURE_COLUMNS], trainval_df["target_direction"].values)
    win_reg.fit(trainval_df[FEATURE_COLUMNS], trainval_df["target_return"].values)

    test_pred_dir = win_clf.predict(X_test)
    test_pred_ret = win_reg.predict(X_test)
    test_metrics = _evaluate_predictions(y_test_dir, test_pred_dir, y_test_ret, test_pred_ret)

    # Feature importances
    importances = getattr(win_clf, "feature_importances_", np.ones(len(FEATURE_COLUMNS)))
    norm_imp = importances / (np.sum(importances) or 1.0)
    feature_importance = sorted(
        [
            {
                "feature": col,
                "label": FEATURE_LABELS.get(col, col),
                "importance": round(float(imp), 4),
            }
            for col, imp in zip(FEATURE_COLUMNS, norm_imp)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    # Actual vs Predicted price comparison sample on RELIANCE (or top available symbol in test slice)
    rel_test = test_df[test_df["symbol"] == "RELIANCE"].tail(40)
    if rel_test.empty:
        rel_test = test_df.tail(40)
    rel_pred_ret = win_reg.predict(rel_test[FEATURE_COLUMNS])
    actual_vs_predicted = []
    for (_, row), p_ret in zip(rel_test.iterrows(), rel_pred_ret):
        cur_close = float(row["close"])
        act_next = float(row["target_next_close"])
        pred_next = round(cur_close * (1.0 + float(p_ret)), 2)
        dt_str = datetime.fromtimestamp(int(row["timestamp"]), tz=timezone.utc).strftime("%d %b %H:%M" if timeframe != "1d" else "%d %b %Y")
        actual_vs_predicted.append(
            {
                "timestamp": int(row["timestamp"]),
                "label": dt_str,
                "actual_price": round(act_next, 2),
                "predicted_price": pred_next,
            }
        )

    wf_folds = _walk_forward_validation(df, best_name, n_folds=3)

    date_start = datetime.fromtimestamp(int(df["timestamp"].iloc[0]), tz=timezone.utc).strftime("%Y-%m-%d")
    date_end = datetime.fromtimestamp(int(df["timestamp"].iloc[-1]), tz=timezone.utc).strftime("%Y-%m-%d")

    feature_means = trainval_df[FEATURE_COLUMNS].mean().to_dict()
    feature_stds = trainval_df[FEATURE_COLUMNS].std().replace(0.0, 1.0).to_dict()

    artifact_payload = {
        "timeframe": timeframe,
        "model_name": best_name,
        "model_version": MODEL_VERSION,
        "classifier": win_clf,
        "regressor": win_reg,
        "feature_columns": FEATURE_COLUMNS,
        "feature_means": feature_means,
        "feature_stds": feature_stds,
        "feature_importance": feature_importance,
        "test_metrics": test_metrics,
        "leaderboard": leaderboard,
        "walk_forward_folds": wf_folds,
        "actual_vs_predicted": actual_vs_predicted,
        "train_size": int(len(train_df)),
        "val_size": int(len(val_df)),
        "test_size": int(len(test_df)),
        "total_samples": int(n),
        "date_range_start": date_start,
        "date_range_end": date_end,
        "data_source": data_source,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    artifact_path = ARTIFACTS_DIR / f"model_{timeframe}.joblib"
    joblib.dump(artifact_payload, artifact_path)

    summary_meta = {
        k: v
        for k, v in artifact_payload.items()
        if k not in ("classifier", "regressor", "feature_means", "feature_stds")
    }
    return summary_meta


def train_all_timeframes() -> Dict[str, Any]:
    summaries = {}
    for tf in TIMEFRAMES:
        logger.info("Training ML pipeline for timeframe %s...", tf)
        summaries[tf] = train_timeframe(tf)

    summary_path = ARTIFACTS_DIR / "evaluation_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summaries, f, indent=2)
    return summaries


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = train_all_timeframes()
    for tf, meta in res.items():
        m = meta["test_metrics"]
        print(
            f"[{tf}] winner={meta['model_name']} | samples={meta['total_samples']} "
            f"| acc={m['accuracy']:.3f} | f1={m['f1_score']:.3f} "
            f"| dir_acc={m['directional_accuracy']:.3f} | mae={m['mae']:.3f}%"
        )
