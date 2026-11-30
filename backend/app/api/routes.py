import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.market_clock import get_market_status
from app.database.models import (
    FundamentalSnapshot,
    MarketIndexSnapshot,
    QuoteSnapshot,
    Stock,
    Watchlist,
    WatchlistItem,
)
from app.database.session import DB_BACKEND, get_db
from app.ml.predictor import clear_artifact_cache, get_evaluation_summary, predict_from_bars
from app.ml.trainer import TIMEFRAMES, train_all_timeframes
from app.schemas.api import WatchlistCreate, WatchlistItemCreate
from app.services.market_data.registry import provider_registry
from app.services.market_data.yfinance_provider import CORE_INDICES, SECTOR_INDICES
from app.services.market_service import (
    build_buy_radar_payload,
    build_stock_analysis_payload,
    build_stock_strategy_payload,
    get_or_fetch_ohlcv,
    iso_utc,
    refresh_live_ticks,
    refresh_market_snapshots,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

CORE_IDX_SYMBOLS = [s for s, _ in CORE_INDICES]
SECTOR_IDX_SYMBOLS = [s for s, _ in SECTOR_INDICES]


def _serialize_quote_row(stock: Stock, snap: Optional[QuoteSnapshot]) -> Dict[str, Any]:
    return {
        "symbol": stock.symbol,
        "company_name": stock.company_name,
        "sector": stock.sector,
        "cap_tier": stock.cap_tier,
        "market_cap_cr": stock.market_cap_cr,
        "is_nifty50": stock.is_nifty50,
        "is_nifty_next50": stock.is_nifty_next50,
        "last_price": snap.last_price if snap else None,
        "prev_close": snap.prev_close if snap else None,
        "change": snap.change if snap else None,
        "pct_change": snap.pct_change if snap else None,
        "volume": snap.volume if snap else None,
        "day_high": snap.day_high if snap else None,
        "day_low": snap.day_low if snap else None,
        "week_52_high": snap.week_52_high if snap else None,
        "week_52_low": snap.week_52_low if snap else None,
        "rsi_14": snap.rsi_14 if snap else None,
        "sma_5": snap.sma_5 if snap else None,
        "sma_20": snap.sma_20 if snap else None,
        "sma_50": snap.sma_50 if snap else None,
        "sma_200": snap.sma_200 if snap else None,
        "ema_20": snap.ema_20 if snap else None,
        "volume_ratio": snap.volume_ratio if snap else None,
        "short_term_trend": snap.short_term_trend if snap else None,
        "long_term_trend": snap.long_term_trend if snap else None,
        "volume_confirmed": snap.volume_confirmed if snap else None,
        "prediction_direction": snap.prediction_direction if snap else None,
        "prediction_confidence": snap.prediction_confidence if snap else None,
        "predicted_change_pct": snap.predicted_change_pct if snap else None,
        "data_source": snap.data_source if snap else None,
        "freshness_mode": snap.freshness_mode if snap else None,
        "updated_at": iso_utc(snap.updated_at) if snap and snap.updated_at else None,
    }


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    stock_count = db.query(Stock).count()
    quote_count = db.query(QuoteSnapshot).count()
    return {
        "status": "ok",
        "database_backend": DB_BACKEND,
        "stocks_indexed": stock_count,
        "quotes_cached": quote_count,
        "market_status": get_market_status(),
        "data_provider": provider_registry.get_provider_status(),
    }


@router.post("/market/refresh")
def trigger_market_refresh(db: Session = Depends(get_db)):
    res = refresh_market_snapshots(db, force=True)
    return {"status": "ok", **res, "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/market/ticks")
def live_market_ticks(
    symbols: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    extra = [s.strip() for s in symbols.split(",")] if symbols else []
    res = refresh_live_ticks(db, extra_symbols=extra)
    return {"status": "ok", **res}


@router.get("/market/overview")
def market_overview(
    nifty_timeframe: str = Query(default="1d", pattern="^(5m|15m|1h|1d)$"),
    db: Session = Depends(get_db),
):
    refresh_market_snapshots(db, force=False)

    idx_rows = db.query(MarketIndexSnapshot).all()
    idx_map = {r.symbol: r for r in idx_rows}

    def _serialize_idx(sym: str, override_name: Optional[str] = None):
        r = idx_map.get(sym)
        if not r:
            return None
        return {
            "symbol": r.symbol,
            "name": override_name or r.display_name,
            "last_price": r.last_price,
            "prev_close": r.prev_close,
            "change": r.change,
            "pct_change": r.pct_change,
            "sparkline": json.loads(r.sparkline_json or "[]"),
            "data_source": r.data_source,
            "freshness_mode": r.freshness_mode,
            "updated_at": iso_utc(r.updated_at) if r.updated_at else None,
        }

    core_indices = [x for x in (_serialize_idx(s, n) for s, n in CORE_INDICES) if x]
    sector_indices = [x for x in (_serialize_idx(s, n) for s, n in SECTOR_INDICES) if x]
    sector_sorted = sorted(sector_indices, key=lambda x: x["pct_change"], reverse=True)

    # Stock breadth & movers from cached quotes
    quoted_pairs = (
        db.query(Stock, QuoteSnapshot)
        .join(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
        .all()
    )
    all_rows = [_serialize_quote_row(st, sn) for st, sn in quoted_pairs]
    advances = sum(1 for r in all_rows if (r["pct_change"] or 0) > 0)
    declines = sum(1 for r in all_rows if (r["pct_change"] or 0) < 0)
    unchanged = len(all_rows) - advances - declines

    top_gainers = sorted(all_rows, key=lambda r: r["pct_change"] or -999, reverse=True)[:7]
    top_losers = sorted(all_rows, key=lambda r: r["pct_change"] or 999)[:7]
    most_active = sorted(all_rows, key=lambda r: r["volume"] or 0, reverse=True)[:7]

    # High conviction ML signals
    ml_signals = sorted(
        [r for r in all_rows if r.get("prediction_confidence") is not None],
        key=lambda r: r["prediction_confidence"] or 0,
        reverse=True,
    )[:8]

    # NIFTY 50 chart bars (sync latest live index close onto trailing bar)
    nifty_bars = get_or_fetch_ohlcv(db, "^NSEI", timeframe=nifty_timeframe, limit=180)
    nifty_live = idx_map.get("^NSEI")
    chart_bars = [
        {"time": b.timestamp, "open": b.open, "high": b.high, "low": b.low, "close": b.close, "volume": b.volume}
        for b in nifty_bars
    ]
    if chart_bars and nifty_live and nifty_live.last_price > 0 and nifty_live.freshness_mode != "DEMO_MODE":
        last_bar = chart_bars[-1]
        px = nifty_live.last_price
        last_bar["close"] = px
        if px > last_bar["high"]:
            last_bar["high"] = px
        if px < last_bar["low"]:
            last_bar["low"] = px

    # Sector breadth from constituents
    sector_groups: Dict[str, List[float]] = {}
    for r in all_rows:
        sector_groups.setdefault(r["sector"], []).append(r["pct_change"] or 0.0)
    constituent_sectors = sorted(
        [
            {
                "sector": sec,
                "avg_pct_change": round(sum(vals) / len(vals), 2),
                "advancers": sum(1 for v in vals if v > 0),
                "decliners": sum(1 for v in vals if v < 0),
                "count": len(vals),
            }
            for sec, vals in sector_groups.items()
        ],
        key=lambda x: x["avg_pct_change"],
        reverse=True,
    )

    freshness = core_indices[0]["freshness_mode"] if core_indices else "DELAYED_15M"
    last_updated = core_indices[0]["updated_at"] if core_indices else datetime.now(timezone.utc).isoformat()

    return {
        "market_status": get_market_status(),
        "data_freshness": {
            "mode": freshness,
            "provider": provider_registry.get_primary_provider().name,
            "last_updated": last_updated,
        },
        "indices": core_indices,
        "breadth": {
            "advances": advances,
            "declines": declines,
            "unchanged": unchanged,
            "total_tracked": len(all_rows),
            "ad_ratio": round(advances / max(1, declines), 2),
        },
        "nifty50_chart": chart_bars,
        "nifty50_timeframe": nifty_timeframe,
        "sector_heatmap": sector_sorted,
        "top_gaining_sectors": sector_sorted[:4],
        "top_declining_sectors": list(reversed(sector_sorted[-4:])),
        "constituent_sectors": constituent_sectors,
        "top_gainers": top_gainers,
        "top_losers": top_losers,
        "most_active": most_active,
        "ml_signals": ml_signals,
    }


@router.get("/stocks/search")
def search_stocks(
    q: str = Query(default="", max_length=64),
    sector: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Stock, QuoteSnapshot).outerjoin(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Stock.symbol.ilike(term),
                Stock.company_name.ilike(term),
                Stock.sector.ilike(term),
            )
        )
    if sector:
        query = query.filter(Stock.sector == sector)

    rows = (
        query.order_by(desc(Stock.is_nifty50), desc(Stock.is_nifty_next50), asc(Stock.symbol))
        .limit(limit)
        .all()
    )
    return {
        "count": len(rows),
        "results": [_serialize_quote_row(st, sn) for st, sn in rows],
    }


@router.get("/stocks/directory")
def stocks_directory(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=10, le=100),
    sector: Optional[str] = None,
    index_filter: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Stock, QuoteSnapshot).outerjoin(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Stock.symbol.ilike(term), Stock.company_name.ilike(term), Stock.sector.ilike(term)))
    if sector and sector != "ALL":
        query = query.filter(Stock.sector == sector)
    if index_filter == "NIFTY50":
        query = query.filter(Stock.is_nifty50 == True)  # noqa: E712
    elif index_filter == "NIFTY_NEXT_50":
        query = query.filter(Stock.is_nifty_next50 == True)  # noqa: E712

    total = query.count()
    rows = (
        query.order_by(desc(Stock.is_nifty50), desc(Stock.market_cap_cr), asc(Stock.symbol))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    sectors = [r[0] for r in db.query(Stock.sector).distinct().order_by(asc(Stock.sector)).all()]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "sectors": sectors,
        "items": [_serialize_quote_row(st, sn) for st, sn in rows],
    }


@router.get("/stocks/{symbol}/strategy")
def get_stock_strategy(symbol: str, db: Session = Depends(get_db)):
    try:
        return build_stock_strategy_payload(db, symbol)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception("Error computing strategy for %s", symbol)
        raise HTTPException(status_code=500, detail=f"Strategy computation failed: {exc}")


@router.get("/strategy/buy-radar")
def get_buy_radar(
    limit: int = Query(default=18, ge=5, le=30),
    db: Session = Depends(get_db),
):
    return build_buy_radar_payload(db, limit=limit)


@router.get("/stocks/{symbol}")
def get_stock_analysis(
    symbol: str,
    timeframe: str = Query(default="1d", pattern="^(5m|15m|1h|1d)$"),
    db: Session = Depends(get_db),
):
    try:
        return build_stock_analysis_payload(db, symbol, timeframe=timeframe)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception("Error analyzing %s (%s)", symbol, timeframe)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}")


@router.get("/predictions/performance/summary")
def prediction_performance_summary():
    summaries = get_evaluation_summary()
    return {
        "timeframes": TIMEFRAMES,
        "models": summaries,
    }


@router.get("/predictions/signals")
def prediction_signals(
    direction: Optional[str] = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    refresh_market_snapshots(db, force=False)
    query = (
        db.query(Stock, QuoteSnapshot)
        .join(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
        .filter(QuoteSnapshot.prediction_direction.isnot(None))
    )
    if direction and direction in ("Bullish", "Bearish", "Neutral"):
        query = query.filter(QuoteSnapshot.prediction_direction == direction)
    rows = query.order_by(desc(QuoteSnapshot.prediction_confidence)).limit(limit).all()
    return {
        "count": len(rows),
        "signals": [_serialize_quote_row(st, sn) for st, sn in rows],
    }


@router.post("/predictions/retrain")
def retrain_models():
    summaries = train_all_timeframes()
    clear_artifact_cache()
    return {"status": "retrained", "timeframes": list(summaries.keys())}


@router.get("/predictions/{symbol}")
def get_stock_prediction(
    symbol: str,
    timeframe: str = Query(default="5m", pattern="^(5m|15m|1h|1d)$"),
    db: Session = Depends(get_db),
):
    sym = symbol.upper()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if not stock:
        raise HTTPException(status_code=404, detail=f"Symbol '{sym}' not found.")
    bars = get_or_fetch_ohlcv(db, sym, timeframe=timeframe, limit=240)
    idx_bars = get_or_fetch_ohlcv(db, "^NSEI", timeframe=timeframe, limit=240)
    snap = db.query(QuoteSnapshot).filter(QuoteSnapshot.symbol == sym).first()
    freshness = snap.freshness_mode if snap else provider_registry.get_primary_provider().freshness_mode
    try:
        return predict_from_bars(sym, timeframe, bars, idx_bars, freshness)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/screener")
def stock_screener(
    preset: Optional[str] = None,
    sector: Optional[str] = None,
    cap_tier: Optional[str] = None,
    direction: Optional[str] = None,
    min_rsi: Optional[float] = None,
    max_rsi: Optional[float] = None,
    min_pct_change: Optional[float] = None,
    max_pct_change: Optional[float] = None,
    min_volume: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    ma_crossover: Optional[str] = None,
    min_roe: Optional[float] = None,
    max_de: Optional[float] = None,
    positive_fcf: Optional[bool] = None,
    sort_by: str = "pct_change",
    sort_dir: str = "desc",
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
):
    refresh_market_snapshots(db, force=False)
    rows = (
        db.query(Stock, QuoteSnapshot, FundamentalSnapshot)
        .join(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
        .outerjoin(FundamentalSnapshot, Stock.symbol == FundamentalSnapshot.symbol)
        .all()
    )
    items = []
    for st, sn, fn in rows:
        row_dict = _serialize_quote_row(st, sn)
        row_dict["roe_pct"] = fn.roe_pct if fn else None
        row_dict["roce_pct"] = fn.roce_pct if fn else None
        row_dict["debt_to_equity"] = fn.debt_to_equity if fn else None
        row_dict["free_cashflow_cr"] = fn.free_cashflow_cr if fn else None
        row_dict["trailing_pe"] = fn.trailing_pe if fn else None
        row_dict["quality_score"] = fn.quality_score if fn else None
        items.append(row_dict)

    # Apply preset overrides
    if preset == "top_gainers":
        items = [i for i in items if (i["pct_change"] or 0) > 0]
        sort_by, sort_dir = "pct_change", "desc"
    elif preset == "top_losers":
        items = [i for i in items if (i["pct_change"] or 0) < 0]
        sort_by, sort_dir = "pct_change", "asc"
    elif preset == "high_volume":
        sort_by, sort_dir = "volume", "desc"
    elif preset == "rsi_oversold":
        items = [i for i in items if i["rsi_14"] is not None and i["rsi_14"] <= 35]
        sort_by, sort_dir = "rsi_14", "asc"
    elif preset == "rsi_overbought":
        items = [i for i in items if i["rsi_14"] is not None and i["rsi_14"] >= 65]
        sort_by, sort_dir = "rsi_14", "desc"
    elif preset == "bullish_momentum":
        items = [i for i in items if i["prediction_direction"] == "Bullish"]
        sort_by, sort_dir = "prediction_confidence", "desc"
    elif preset == "bearish_momentum":
        items = [i for i in items if i["prediction_direction"] == "Bearish"]
        sort_by, sort_dir = "prediction_confidence", "desc"
    elif preset == "sma_5_20_bullish":
        items = [i for i in items if i.get("short_term_trend") == "Bullish" and i.get("volume_confirmed")]
        sort_by, sort_dir = "volume_ratio", "desc"
    elif preset == "sma_50_200_golden":
        items = [i for i in items if i.get("long_term_trend") == "Bullish" and i.get("volume_confirmed")]
        sort_by, sort_dir = "volume_ratio", "desc"
    elif preset == "volume_breakout":
        items = [i for i in items if (i.get("volume_ratio") or 0) >= 1.25]
        sort_by, sort_dir = "volume_ratio", "desc"
    elif preset == "quality_fundamentals":
        items = [i for i in items if (i.get("quality_score") or 0) >= 60]
        sort_by, sort_dir = "quality_score", "desc"

    # Explicit user filters
    if sector and sector != "ALL":
        items = [i for i in items if i["sector"] == sector]
    if cap_tier and cap_tier != "ALL":
        items = [i for i in items if i["cap_tier"] == cap_tier]
    if direction and direction != "ALL":
        items = [i for i in items if i["prediction_direction"] == direction]
    if min_rsi is not None:
        items = [i for i in items if i["rsi_14"] is not None and i["rsi_14"] >= min_rsi]
    if max_rsi is not None:
        items = [i for i in items if i["rsi_14"] is not None and i["rsi_14"] <= max_rsi]
    if min_pct_change is not None:
        items = [i for i in items if (i["pct_change"] or -999) >= min_pct_change]
    if max_pct_change is not None:
        items = [i for i in items if (i["pct_change"] or 999) <= max_pct_change]
    if min_volume is not None:
        items = [i for i in items if (i["volume"] or 0) >= min_volume]
    if min_price is not None:
        items = [i for i in items if (i["last_price"] or 0) >= min_price]
    if max_price is not None:
        items = [i for i in items if (i["last_price"] or 1e9) <= max_price]
    if ma_crossover == "above_sma20":
        items = [i for i in items if i["last_price"] and i["sma_20"] and i["last_price"] > i["sma_20"]]
    elif ma_crossover == "golden_cross":
        items = [i for i in items if i["sma_20"] and i["sma_50"] and i["sma_20"] > i["sma_50"]]
    elif ma_crossover == "sma_5_20_bull":
        items = [i for i in items if i.get("short_term_trend") == "Bullish"]
    elif ma_crossover == "sma_50_200_bull":
        items = [i for i in items if i.get("long_term_trend") == "Bullish"]
    elif ma_crossover == "below_sma50":
        items = [i for i in items if i["last_price"] and i["sma_50"] and i["last_price"] < i["sma_50"]]
    if min_roe is not None:
        items = [i for i in items if i.get("roe_pct") is not None and i["roe_pct"] >= min_roe]
    if max_de is not None:
        items = [i for i in items if i.get("debt_to_equity") is not None and i["debt_to_equity"] <= max_de]
    if positive_fcf:
        items = [i for i in items if i.get("free_cashflow_cr") is not None and i["free_cashflow_cr"] > 0]

    reverse = sort_dir.lower() != "asc"
    items.sort(key=lambda x: (x.get(sort_by) is None, x.get(sort_by) or 0), reverse=reverse)
    sectors = sorted({r[0].sector for r in rows})
    return {
        "total": len(items),
        "sectors": sectors,
        "results": items[:limit],
    }


@router.get("/watchlists")
def list_watchlists(profile_name: str = "default", db: Session = Depends(get_db)):
    refresh_market_snapshots(db, force=False)
    lists = db.query(Watchlist).filter(Watchlist.profile_name == profile_name).all()
    if not lists:
        wl = Watchlist(name="Core Watchlist", profile_name=profile_name)
        db.add(wl)
        db.commit()
        db.refresh(wl)
        lists = [wl]

    out = []
    for wl in lists:
        item_syms = [it.symbol for it in wl.items]
        rows = (
            db.query(Stock, QuoteSnapshot)
            .outerjoin(QuoteSnapshot, Stock.symbol == QuoteSnapshot.symbol)
            .filter(Stock.symbol.in_(item_syms) if item_syms else False)
            .all()
        )
        out.append(
            {
                "id": wl.id,
                "name": wl.name,
                "profile_name": wl.profile_name,
                "items": [_serialize_quote_row(st, sn) for st, sn in rows],
            }
        )
    return {"watchlists": out}


@router.post("/watchlists")
def create_watchlist(payload: WatchlistCreate, db: Session = Depends(get_db)):
    wl = Watchlist(name=payload.name.strip(), profile_name=payload.profile_name.strip())
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return {"id": wl.id, "name": wl.name, "profile_name": wl.profile_name, "items": []}


@router.post("/watchlists/{watchlist_id}/items")
def add_watchlist_item(watchlist_id: int, payload: WatchlistItemCreate, db: Session = Depends(get_db)):
    wl = db.query(Watchlist).filter(Watchlist.id == watchlist_id).first()
    if not wl:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    sym = payload.symbol.strip().upper()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    if not stock:
        raise HTTPException(status_code=404, detail=f"Symbol '{sym}' not found")
    exists = (
        db.query(WatchlistItem)
        .filter(WatchlistItem.watchlist_id == watchlist_id, WatchlistItem.symbol == sym)
        .first()
    )
    if not exists:
        db.add(WatchlistItem(watchlist_id=watchlist_id, symbol=sym))
        db.commit()
    return {"status": "added", "watchlist_id": watchlist_id, "symbol": sym}


@router.delete("/watchlists/{watchlist_id}/items/{symbol}")
def remove_watchlist_item(watchlist_id: int, symbol: str, db: Session = Depends(get_db)):
    sym = symbol.strip().upper()
    item = (
        db.query(WatchlistItem)
        .filter(WatchlistItem.watchlist_id == watchlist_id, WatchlistItem.symbol == sym)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Watchlist item not found")
    db.delete(item)
    db.commit()
    return {"status": "removed", "watchlist_id": watchlist_id, "symbol": sym}
