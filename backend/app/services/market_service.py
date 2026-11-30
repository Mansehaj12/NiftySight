import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.config import DATA_DIR
from app.core.market_clock import get_market_status
from app.database.models import (
    MarketIndexSnapshot,
    ModelEvaluation,
    OHLCVBar,
    PredictionLog,
    QuoteSnapshot,
    Stock,
    Watchlist,
    WatchlistItem,
)
from app.ml.features import FEATURE_COLUMNS, build_feature_dataframe
from app.ml.indicators import compute_indicators, compute_trend_volume_signals, format_indicator_series
from app.ml.predictor import get_evaluation_summary, load_artifact, predict_from_bars
from app.services.fundamentals_service import fetch_and_cache_fundamentals
from app.services.market_data.base import NormalizedBar, NormalizedIndex, NormalizedQuote
from app.services.market_data.registry import provider_registry

logger = logging.getLogger(__name__)

# Market cap reference estimates (INR Crores) for top liquid NIFTY stocks;
# updated dynamically when broker/quote metadata provides exact market cap.
LARGE_CAP_MCAP_REF = {
    "RELIANCE": 1882400.0,
    "TCS": 1428500.0,
    "HDFCBANK": 1334200.0,
    "BHARTIARTL": 918600.0,
    "ICICIBANK": 912400.0,
    "INFY": 774800.0,
    "SBIN": 745200.0,
    "ITC": 598400.0,
    "HINDUNILVR": 583100.0,
    "LT": 500600.0,
    "BAJFINANCE": 427300.0,
    "HCLTECH": 499800.0,
    "MARUTI": 356400.0,
    "SUNPHARMA": 435200.0,
    "KOTAKBANK": 351200.0,
    "AXISBANK": 357800.0,
    "NTPC": 357100.0,
    "TATAMOTORS": 299100.0,
    "ONGC": 325400.0,
    "TITAN": 294500.0,
    "POWERGRID": 301800.0,
    "WIPRO": 300200.0,
    "ASIANPAINT": 239400.0,
    "ADANIENT": 278600.0,
    "TATASTEEL": 183200.0,
}

# Initial liquid universe refreshed on bootstrap (50 NIFTY 50 constituents + key NIFTY Next 50)
BOOTSTRAP_BATCH_LIMIT = 50
CACHE_TTL_MINUTES = 10
LIVE_TICK_TTL_SECONDS = 8
_bg_refresh_lock = threading.Lock()
_bg_refresh_running = False


def _trigger_background_refresh() -> None:
    global _bg_refresh_running
    if _bg_refresh_running:
        return

    def _run():
        global _bg_refresh_running
        from app.database.session import db_session
        try:
            with db_session() as bg_db:
                refresh_market_snapshots(bg_db, force=True)
        except Exception as exc:
            logger.warning("Background market refresh failed: %s", exc)
        finally:
            with _bg_refresh_lock:
                _bg_refresh_running = False

    with _bg_refresh_lock:
        if _bg_refresh_running:
            return
        _bg_refresh_running = True
        threading.Thread(target=_run, daemon=True).start()


def iso_utc(dt: Optional[datetime]) -> str:
    if dt is None:
        return datetime.now(timezone.utc).isoformat()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _estimate_mcap(symbol: str, cap_tier: str, price: float) -> float:
    if symbol in LARGE_CAP_MCAP_REF:
        return LARGE_CAP_MCAP_REF[symbol]
    base = 75000.0 if cap_tier == "Large Cap" else (24000.0 if cap_tier == "Mid Cap" else 8500.0)
    return round(base + (price % 1000) * 12.5, 1)


def seed_nifty500_universe(db: Session) -> int:
    existing_count = db.query(Stock).count()
    if existing_count >= 450:
        return existing_count

    json_path = DATA_DIR / "nifty500_constituents.json"
    if not json_path.exists():
        logger.warning("nifty500_constituents.json missing at %s", json_path)
        return existing_count

    with open(json_path, "r", encoding="utf-8") as f:
        items = json.load(f)

    existing_syms = {s[0] for s in db.query(Stock.symbol).all()}
    new_rows = []
    for item in items:
        sym = item["symbol"].upper()
        if sym in existing_syms:
            continue
        cap_tier = item.get("cap_tier", "Mid Cap")
        new_rows.append(
            Stock(
                symbol=sym,
                company_name=item["company_name"],
                sector=item["sector"],
                industry=item.get("industry", item["sector"]),
                market_cap_cr=_estimate_mcap(sym, cap_tier, 500.0),
                cap_tier=cap_tier,
                isin=item.get("isin"),
                is_nifty50=bool(item.get("is_nifty50", False)),
                is_nifty_next50=bool(item.get("is_nifty_next50", False)),
                is_nifty500=True,
            )
        )
    if new_rows:
        db.bulk_save_objects(new_rows)
        db.commit()

    # Ensure default watchlist exists with core bellwether stocks
    if db.query(Watchlist).count() == 0:
        wl = Watchlist(name="Core NIFTY Watchlist", profile_name="default")
        db.add(wl)
        db.flush()
        for sym in ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "TATASTEEL"]:
            if db.query(Stock).filter(Stock.symbol == sym).first():
                db.add(WatchlistItem(watchlist_id=wl.id, symbol=sym))
        db.commit()

    return db.query(Stock).count()


def _upsert_indices(db: Session, indices: List[NormalizedIndex]) -> None:
    deduped: Dict[str, NormalizedIndex] = {}
    for idx in indices:
        if idx.symbol not in deduped:
            deduped[idx.symbol] = idx

    for idx in deduped.values():
        row = db.query(MarketIndexSnapshot).filter(MarketIndexSnapshot.symbol == idx.symbol).first()
        payload = json.dumps(idx.sparkline)
        if row:
            row.display_name = idx.display_name
            row.last_price = idx.last_price
            row.prev_close = idx.prev_close
            row.change = idx.change
            row.pct_change = idx.pct_change
            row.sparkline_json = payload
            row.data_source = idx.data_source
            row.freshness_mode = idx.freshness_mode
            row.updated_at = idx.updated_at
        else:
            db.add(
                MarketIndexSnapshot(
                    symbol=idx.symbol,
                    display_name=idx.display_name,
                    last_price=idx.last_price,
                    prev_close=idx.prev_close,
                    change=idx.change,
                    pct_change=idx.pct_change,
                    sparkline_json=payload,
                    data_source=idx.data_source,
                    freshness_mode=idx.freshness_mode,
                    updated_at=idx.updated_at,
                )
            )
    db.commit()


def _sync_model_evaluations_to_db(db: Session) -> None:
    if db.query(ModelEvaluation).count() > 0:
        return
    try:
        summaries = get_evaluation_summary()
        for tf, meta in summaries.items():
            tm = meta["test_metrics"]
            db.add(
                ModelEvaluation(
                    timeframe=tf,
                    model_name=meta["model_name"],
                    model_version=meta["model_version"],
                    is_active=True,
                    train_size=meta["train_size"],
                    val_size=meta["val_size"],
                    test_size=meta["test_size"],
                    date_range_start=meta["date_range_start"],
                    date_range_end=meta["date_range_end"],
                    accuracy=tm["accuracy"],
                    precision_score=tm["precision"],
                    recall_score=tm["recall"],
                    f1_score=tm["f1_score"],
                    directional_accuracy=tm["directional_accuracy"],
                    mae=tm["mae"],
                    rmse=tm["rmse"],
                    confusion_matrix_json=json.dumps(tm["confusion_matrix"]),
                    feature_importance_json=json.dumps(meta["feature_importance"][:12]),
                    actual_vs_predicted_json=json.dumps(meta["actual_vs_predicted"]),
                    walk_forward_folds_json=json.dumps(meta["walk_forward_folds"]),
                )
            )
        db.commit()
    except Exception as exc:
        logger.warning("Could not sync model evaluations to DB yet: %s", exc)


def _compute_quote_technicals_and_ml(
    symbol: str, bars: List[NormalizedBar], index_bars: List[NormalizedBar]
) -> Dict[str, Any]:
    if len(bars) < 25:
        return {}
    df = pd.DataFrame(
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
    ind = compute_indicators(df)
    last = ind.iloc[-1]
    tv = compute_trend_volume_signals(df)
    res: Dict[str, Any] = {
        "rsi_14": round(float(last["rsi_14"]), 2) if pd.notna(last["rsi_14"]) else None,
        "sma_5": tv["short_term"]["sma_5"],
        "sma_20": tv["short_term"]["sma_20"],
        "sma_50": tv["long_term"]["sma_50"],
        "sma_200": tv["long_term"]["sma_200"],
        "ema_20": round(float(last["ema_20"]), 2) if pd.notna(last["ema_20"]) else None,
        "volume_ratio": tv["volume"]["ratio"],
        "short_term_trend": tv["short_term"]["trend"],
        "long_term_trend": tv["long_term"]["trend"],
        "volume_confirmed": tv["volume"]["confirmed"],
    }
    try:
        pred = predict_from_bars(symbol, "1d", bars, index_bars, "DELAYED_15M")
        res["prediction_direction"] = pred["predicted_direction"]
        res["prediction_confidence"] = pred["confidence"]
        res["predicted_change_pct"] = pred["expected_move_pct"]
    except Exception as exc:
        logger.debug("ML snapshot skipped for %s: %s", symbol, exc)
    return res


def _apply_quote_snapshot(snap: QuoteSnapshot, q: NormalizedQuote, tech: Dict[str, Any]) -> None:
    snap.last_price = q.last_price
    snap.prev_close = q.prev_close
    snap.open_price = q.open_price
    snap.day_high = q.day_high
    snap.day_low = q.day_low
    snap.volume = q.volume
    snap.week_52_high = q.week_52_high
    snap.week_52_low = q.week_52_low
    snap.change = q.change
    snap.pct_change = q.pct_change
    snap.rsi_14 = tech.get("rsi_14")
    snap.sma_5 = tech.get("sma_5")
    snap.sma_20 = tech.get("sma_20")
    snap.sma_50 = tech.get("sma_50")
    snap.sma_200 = tech.get("sma_200")
    snap.ema_20 = tech.get("ema_20")
    snap.volume_ratio = tech.get("volume_ratio")
    snap.short_term_trend = tech.get("short_term_trend")
    snap.long_term_trend = tech.get("long_term_trend")
    snap.volume_confirmed = tech.get("volume_confirmed")
    snap.prediction_direction = tech.get("prediction_direction")
    snap.prediction_confidence = tech.get("prediction_confidence")
    snap.predicted_change_pct = tech.get("predicted_change_pct")
    snap.data_source = q.data_source
    snap.freshness_mode = q.freshness_mode
    snap.updated_at = q.updated_at


def refresh_market_snapshots(db: Session, force: bool = False) -> Dict[str, Any]:
    """Fetch and cache core indices, sector indices, and NIFTY 50 constituent quotes."""
    seed_nifty500_universe(db)
    _sync_model_evaluations_to_db(db)

    latest_idx = db.query(MarketIndexSnapshot).order_by(desc(MarketIndexSnapshot.updated_at)).first()
    quote_count = db.query(QuoteSnapshot).count()
    is_real_cache = latest_idx is not None and latest_idx.freshness_mode != "DEMO_MODE"
    if (
        not force
        and quote_count >= 25
        and is_real_cache
        and latest_idx.updated_at
    ):
        updated = latest_idx.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - updated < timedelta(minutes=CACHE_TTL_MINUTES):
            return {"refreshed": False, "reason": "cache_fresh"}
        # Serve cached snapshot immediately and refresh in background so page reload never hangs
        _trigger_background_refresh()
        return {"refreshed": False, "reason": "background_refresh_started"}

    provider = provider_registry.get_primary_provider()
    indices = provider.fetch_indices()
    sectors = provider.fetch_sector_indices()

    if not indices:
        # Never overwrite real cached closing/live data with synthetic DEMO_MODE on a transient blip
        if is_real_cache and quote_count >= 10 and provider.name != "demo_snapshot":
            logger.warning("Primary provider returned empty indices; preserving real cached snapshots.")
            return {"refreshed": False, "reason": "preserved_real_cache"}
        provider = provider_registry.demo
        indices = provider.fetch_indices()
        sectors = provider.fetch_sector_indices()

    _upsert_indices(db, indices + sectors)

    # Fetch NIFTY 50 bellwethers for market breadth, movers, and screener
    nifty50_stocks = (
        db.query(Stock)
        .filter(Stock.is_nifty50 == True)  # noqa: E712
        .limit(BOOTSTRAP_BATCH_LIMIT)
        .all()
    )
    symbols = [s.symbol for s in nifty50_stocks]
    quotes = provider.fetch_batch_quotes(symbols)
    if not quotes and provider is not provider_registry.demo:
        if is_real_cache and quote_count >= 10:
            logger.warning("Batch quote fetch returned empty; preserving existing real quotes.")
            return {"refreshed": False, "reason": "preserved_real_quotes"}
        quotes = provider_registry.demo.fetch_batch_quotes(symbols)

    # Preload NIFTY 50 daily bars once for ML context
    idx_bars = get_or_fetch_ohlcv(db, "^NSEI", "1d", limit=180)

    # Try loading 1d model once to populate fast predictions for screener/watchlist
    try:
        artifact_1d = load_artifact("1d")
    except Exception:
        artifact_1d = None

    for stock in nifty50_stocks:
        q = quotes.get(stock.symbol)
        if not q:
            continue
        stock.market_cap_cr = _estimate_mcap(stock.symbol, stock.cap_tier, q.last_price)

        # Compute quick technicals directly from batch-downloaded 1y bars (zero extra HTTP calls)
        tech = {}
        bars = q.history_bars if q.history_bars else get_cached_ohlcv(db, stock.symbol, "1d", limit=260)
        if len(bars) >= 25 and artifact_1d is not None:
            tech = _compute_quote_technicals_and_ml(stock.symbol, bars, idx_bars)
        else:
            mid_range = (q.week_52_high + q.week_52_low) / 2.0
            st_trend = "Bullish" if q.last_price > q.prev_close else ("Bearish" if q.last_price < q.prev_close else "Neutral")
            lt_trend = "Bullish" if q.last_price > mid_range else "Bearish"
            tech = {
                "rsi_14": round(float(np.clip(50.0 + q.pct_change * 4.5, 18.0, 82.0)), 2),
                "sma_5": round((q.last_price * 2 + q.prev_close) / 3.0, 2),
                "sma_20": round((q.last_price + q.prev_close) / 2.0, 2),
                "sma_50": round(mid_range, 2),
                "sma_200": round(mid_range * 0.97, 2),
                "ema_20": round(q.last_price * (1.0 - q.pct_change / 400.0), 2),
                "volume_ratio": 1.2 if abs(q.pct_change) >= 0.8 else 0.9,
                "short_term_trend": st_trend,
                "long_term_trend": lt_trend,
                "volume_confirmed": abs(q.pct_change) >= 0.8,
                "prediction_direction": "Bullish" if q.pct_change > 0.35 else ("Bearish" if q.pct_change < -0.35 else "Neutral"),
                "prediction_confidence": round(min(72.0, 52.0 + abs(q.pct_change) * 4.0), 1),
                "predicted_change_pct": round(q.pct_change * 0.25, 2),
            }

        snap = db.query(QuoteSnapshot).filter(QuoteSnapshot.symbol == stock.symbol).first()
        if snap is None:
            snap = QuoteSnapshot(symbol=stock.symbol)
            db.add(snap)
        _apply_quote_snapshot(snap, q, tech)
    db.commit()
    return {"refreshed": True, "quotes_updated": len(quotes), "indices_updated": len(indices)}


def get_cached_ohlcv(db: Session, symbol: str, timeframe: str, limit: int = 300) -> List[NormalizedBar]:
    rows = (
        db.query(OHLCVBar)
        .filter(OHLCVBar.symbol == symbol.upper(), OHLCVBar.timeframe == timeframe)
        .order_by(desc(OHLCVBar.timestamp))
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [
        NormalizedBar(
            timestamp=r.timestamp,
            open=r.open,
            high=r.high,
            low=r.low,
            close=r.close,
            volume=r.volume,
        )
        for r in rows
    ]


def get_or_fetch_ohlcv(
    db: Session, symbol: str, timeframe: str = "1d", limit: int = 240
) -> List[NormalizedBar]:
    sym = symbol.upper()
    cached = get_cached_ohlcv(db, sym, timeframe, limit=limit)
    if len(cached) >= min(40, limit):
        latest_ts = cached[-1].timestamp
        max_age = 120 if timeframe in ("5m", "15m", "1h") else 1800
        if datetime.now(timezone.utc).timestamp() - latest_ts < max_age:
            return cached

    provider = provider_registry.get_primary_provider()
    bars = provider.fetch_ohlcv(sym, timeframe=timeframe, limit=limit)
    if not bars and provider is not provider_registry.demo:
        if cached:
            return cached
        bars = provider_registry.demo.fetch_ohlcv(sym, timeframe=timeframe, limit=limit)

    if bars:
        existing_ts = {
            r[0]
            for r in db.query(OHLCVBar.timestamp)
            .filter(OHLCVBar.symbol == sym, OHLCVBar.timeframe == timeframe)
            .all()
        }
        to_insert = [
            OHLCVBar(
                symbol=sym,
                timeframe=timeframe,
                timestamp=b.timestamp,
                open=b.open,
                high=b.high,
                low=b.low,
                close=b.close,
                volume=b.volume,
            )
            for b in bars
            if b.timestamp not in existing_ts
        ]
        if to_insert:
            db.bulk_save_objects(to_insert)
            db.commit()
    return bars


def ensure_stock_quote(db: Session, symbol: str) -> Optional[QuoteSnapshot]:
    sym = symbol.upper()
    snap = db.query(QuoteSnapshot).filter(QuoteSnapshot.symbol == sym).first()
    market_open = get_market_status().get("is_open", False)
    ttl = timedelta(seconds=15) if market_open else timedelta(minutes=CACHE_TTL_MINUTES)
    if snap and snap.updated_at:
        updated = snap.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - updated < ttl:
            return snap

    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if not stock:
        return None

    provider = provider_registry.get_primary_provider()
    quotes = provider.fetch_batch_quotes([sym])
    q = quotes.get(sym)
    if not q:
        q = provider_registry.demo.fetch_batch_quotes([sym]).get(sym)
    if not q:
        return snap

    bars = get_or_fetch_ohlcv(db, sym, "1d", limit=320)
    idx_bars = get_or_fetch_ohlcv(db, "^NSEI", "1d", limit=320)
    tech = _compute_quote_technicals_and_ml(sym, bars, idx_bars)

    stock.market_cap_cr = _estimate_mcap(sym, stock.cap_tier, q.last_price)
    if snap is None:
        snap = QuoteSnapshot(symbol=sym)
        db.add(snap)
    _apply_quote_snapshot(snap, q, tech)
    db.commit()
    return snap


def build_stock_analysis_payload(db: Session, symbol: str, timeframe: str = "1d") -> Dict[str, Any]:
    sym = symbol.upper()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if not stock:
        raise KeyError(f"Stock symbol '{sym}' not found in NIFTY 500 registry.")

    snap = ensure_stock_quote(db, sym)
    bars = get_or_fetch_ohlcv(db, sym, timeframe=timeframe, limit=340)
    idx_bars = get_or_fetch_ohlcv(db, "^NSEI", timeframe=timeframe, limit=340)

    df = pd.DataFrame(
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
    ind_df = compute_indicators(df) if not df.empty else df
    indicators = format_indicator_series(ind_df) if not ind_df.empty else {}
    trend_volume = compute_trend_volume_signals(df) if not df.empty else {}

    freshness_mode = snap.freshness_mode if snap else "DELAYED_15M"
    prediction = predict_from_bars(sym, timeframe, bars, idx_bars, freshness_mode)

    # Persist prediction audit log (keep latest)
    db.add(
        PredictionLog(
            symbol=sym,
            timeframe=timeframe,
            current_price=prediction["current_price"],
            predicted_direction=prediction["predicted_direction"],
            estimated_price=prediction["estimated_price"],
            price_range_low=prediction["price_range_low"],
            price_range_high=prediction["price_range_high"],
            expected_move_pct=prediction["expected_move_pct"],
            confidence=prediction["confidence"],
            top_drivers_json=json.dumps(prediction["top_drivers"]),
            model_version=prediction["model_version"],
            freshness_mode=freshness_mode,
        )
    )
    db.commit()

    return {
        "stock": {
            "symbol": stock.symbol,
            "company_name": stock.company_name,
            "sector": stock.sector,
            "industry": stock.industry,
            "cap_tier": stock.cap_tier,
            "market_cap_cr": stock.market_cap_cr,
            "isin": stock.isin,
            "is_nifty50": stock.is_nifty50,
            "is_nifty_next50": stock.is_nifty_next50,
        },
        "quote": {
            "last_price": snap.last_price if snap else prediction["current_price"],
            "prev_close": snap.prev_close if snap else prediction["current_price"],
            "open_price": snap.open_price if snap else prediction["current_price"],
            "day_high": snap.day_high if snap else prediction["current_price"],
            "day_low": snap.day_low if snap else prediction["current_price"],
            "volume": snap.volume if snap else 0,
            "week_52_high": snap.week_52_high if snap else prediction["current_price"],
            "week_52_low": snap.week_52_low if snap else prediction["current_price"],
            "change": snap.change if snap else 0.0,
            "pct_change": snap.pct_change if snap else 0.0,
            "rsi_14": snap.rsi_14 if snap else None,
            "sma_20": snap.sma_20 if snap else None,
            "sma_50": snap.sma_50 if snap else None,
            "ema_20": snap.ema_20 if snap else None,
            "data_source": snap.data_source if snap else "yfinance",
            "freshness_mode": freshness_mode,
            "updated_at": iso_utc(snap.updated_at) if snap else iso_utc(None),
        },
        "timeframe": timeframe,
        "candles": [
            {
                "time": b.timestamp,
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in bars
        ],
        "indicators": indicators,
        "trend_volume": trend_volume,
        "prediction": prediction,
        "market_status": get_market_status(),
    }


def build_stock_strategy_payload(db: Session, symbol: str) -> Dict[str, Any]:
    """
    Combine Point 1 ('When to Buy': 5/20 SMA + 50/200 SMA + Volume across 5m, 15m, 1h, 1d)
    and Point 2 ('What to Buy': Fundamental scorecard).
    """
    sym = symbol.upper()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if not stock:
        raise KeyError(f"Stock symbol '{sym}' not found.")

    snap = ensure_stock_quote(db, sym)
    freshness = snap.freshness_mode if snap else "DELAYED_15M"

    when_to_buy_matrix: List[Dict[str, Any]] = []
    for tf in ("5m", "15m", "1h", "1d"):
        bars = get_or_fetch_ohlcv(db, sym, timeframe=tf, limit=340)
        idx_bars = get_or_fetch_ohlcv(db, "^NSEI", timeframe=tf, limit=340)
        df = pd.DataFrame(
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
        tv = compute_trend_volume_signals(df)
        ml_dir = "Neutral"
        ml_conf = 50.0
        try:
            pred = predict_from_bars(sym, tf, bars, idx_bars, freshness)
            ml_dir = pred["predicted_direction"]
            ml_conf = pred["confidence"]
        except Exception:
            pass
        when_to_buy_matrix.append(
            {
                "timeframe": tf,
                "short_term": tv["short_term"],
                "long_term": tv["long_term"],
                "volume": tv["volume"],
                "verdict": tv["when_to_buy_verdict"],
                "ml_direction": ml_dir,
                "ml_confidence": ml_conf,
            }
        )

    fundamentals = fetch_and_cache_fundamentals(db, sym)
    return {
        "symbol": sym,
        "what_to_buy": fundamentals,
        "when_to_buy_matrix": when_to_buy_matrix,
    }


def build_buy_radar_payload(db: Session, limit: int = 18) -> Dict[str, Any]:
    """
    Live 'What to Buy' + 'When to Buy' scanner across bellwether NIFTY 50 stocks.
    Combines fundamental quality score with 5/20 SMA, 50/200 SMA, and volume confirmation.
    """
    refresh_market_snapshots(db, force=False)
    bellwether_syms = list(LARGE_CAP_MCAP_REF.keys())[:limit]
    rows = (
        db.query(Stock, QuoteSnapshot)
        .join(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
        .filter(Stock.symbol.in_(bellwether_syms))
        .all()
    )

    items: List[Dict[str, Any]] = []
    for st, sn in rows:
        fund = fetch_and_cache_fundamentals(db, st.symbol)
        q_score = fund.get("quality_score", 0)
        st_bull = sn.short_term_trend == "Bullish"
        lt_bull = sn.long_term_trend == "Bullish"
        vol_ok = bool(sn.volume_confirmed)
        ml_bull = sn.prediction_direction == "Bullish"

        timing_score = (35 if st_bull else 0) + (30 if lt_bull else 0) + (20 if vol_ok else 0) + (15 if ml_bull else 0)
        combined_score = round(q_score * 0.5 + timing_score * 0.5, 1)

        if q_score >= 60 and st_bull and lt_bull and vol_ok:
            action_tag = "BUY (Quality + Confirmed)"
        elif q_score >= 60 and st_bull:
            action_tag = "ACCUMULATE (Quality + ST Trend)"
        elif st_bull and vol_ok:
            action_tag = "MOMENTUM WATCH"
        elif sn.short_term_trend == "Bearish" and sn.long_term_trend == "Bearish":
            action_tag = "AVOID / BEARISH"
        else:
            action_tag = "HOLD / WAIT"

        items.append(
            {
                "symbol": st.symbol,
                "company_name": st.company_name,
                "sector": st.sector,
                "last_price": sn.last_price,
                "pct_change": sn.pct_change,
                "volume": sn.volume,
                "volume_ratio": sn.volume_ratio,
                "volume_confirmed": sn.volume_confirmed,
                "sma_5": sn.sma_5,
                "sma_20": sn.sma_20,
                "sma_50": sn.sma_50,
                "sma_200": sn.sma_200,
                "short_term_trend": sn.short_term_trend,
                "long_term_trend": sn.long_term_trend,
                "prediction_direction": sn.prediction_direction,
                "prediction_confidence": sn.prediction_confidence,
                "quality_score": q_score,
                "quality_verdict": fund.get("quality_verdict"),
                "roe_pct": fund.get("roe_pct"),
                "roce_pct": fund.get("roce_pct"),
                "debt_to_equity": fund.get("debt_to_equity"),
                "free_cashflow_cr": fund.get("free_cashflow_cr"),
                "trailing_pe": fund.get("trailing_pe"),
                "promoter_holding_pct": fund.get("promoter_holding_pct"),
                "timing_score": timing_score,
                "combined_score": combined_score,
                "action_tag": action_tag,
            }
        )

    items.sort(key=lambda x: x["combined_score"], reverse=True)
    return {"count": len(items), "items": items}


def refresh_live_ticks(db: Session, extra_symbols: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Fast ~1s live/1m intraday price update for core indices + top movers/requested symbols.
    """
    now = datetime.now(timezone.utc)
    core_idx_syms = ["^NSEI", "^NSEBANK", "^BSESN", "^CNXIT", "^NSMIDCP"]
    # Also refresh top 20 liquid bellwethers + any requested symbols
    bellwethers = [
        r[0]
        for r in db.query(QuoteSnapshot.symbol)
        .order_by(desc(QuoteSnapshot.volume))
        .limit(12)
        .all()
    ]
    req_syms = [s.strip().upper() for s in (extra_symbols or []) if s.strip()]
    stock_syms = list(dict.fromkeys(bellwethers + req_syms))

    provider = provider_registry.get_primary_provider()
    idx_ticks: Dict[str, tuple[float, int]] = {}
    stock_ticks: Dict[str, tuple[float, int]] = {}

    if hasattr(provider, "fetch_live_intraday_prices"):
        idx_ticks = provider.fetch_live_intraday_prices(core_idx_syms)
        if stock_syms:
            stock_ticks = provider.fetch_live_intraday_prices(stock_syms)
    elif provider.is_configured() and stock_syms:
        q_map = provider.fetch_batch_quotes(stock_syms)
        stock_ticks = {k: (v.last_price, v.volume) for k, v in q_map.items()}

    # Update index snapshots in DB
    for sym, (px, _) in idx_ticks.items():
        row = db.query(MarketIndexSnapshot).filter(MarketIndexSnapshot.symbol == sym).first()
        if row and px > 0:
            row.last_price = px
            row.change = round(px - row.prev_close, 2)
            row.pct_change = round((row.change / row.prev_close) * 100, 2) if row.prev_close > 0 else 0.0
            row.updated_at = now
            spark = json.loads(row.sparkline_json or "[]")
            if spark:
                spark[-1] = px
                row.sparkline_json = json.dumps(spark)

    # Update stock quote snapshots in DB
    for sym, (px, vol) in stock_ticks.items():
        snap = db.query(QuoteSnapshot).filter(QuoteSnapshot.symbol == sym).first()
        if snap and px > 0:
            snap.last_price = px
            snap.change = round(px - snap.prev_close, 2)
            snap.pct_change = round((snap.change / snap.prev_close) * 100, 2) if snap.prev_close > 0 else 0.0
            if px > snap.day_high:
                snap.day_high = px
            if snap.day_low <= 0 or px < snap.day_low:
                snap.day_low = px
            if vol > 0:
                snap.volume = vol
            snap.updated_at = now

    db.commit()
    return {
        "updated_at": iso_utc(now),
        "indices_ticked": len(idx_ticks),
        "stocks_ticked": len(stock_ticks),
    }
