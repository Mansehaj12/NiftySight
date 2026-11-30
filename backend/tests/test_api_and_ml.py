import pytest
from fastapi.testclient import TestClient

from app.core.market_clock import get_market_status
from app.main import app
from app.ml.features import FEATURE_COLUMNS, build_feature_dataframe
from app.services.market_data.demo_provider import DemoMarketProvider
import pandas as pd


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_market_clock_structure():
    status = get_market_status()
    assert status["exchange"] == "NSE"
    assert status["status"] in ("OPEN", "CLOSED", "PRE_OPEN")
    assert "IST" in status["ist_display"]


def test_feature_engineering_causal_no_nans_on_tail():
    demo = DemoMarketProvider()
    bars = demo.fetch_ohlcv("RELIANCE", "1d", limit=120)
    idx_bars = demo.fetch_ohlcv("^NSEI", "1d", limit=120)
    df = pd.DataFrame([vars(b) for b in bars])
    idx_df = pd.DataFrame([vars(b) for b in idx_bars])

    feat_df = build_feature_dataframe(df, idx_df, include_targets=False)
    for col in FEATURE_COLUMNS:
        assert col in feat_df.columns
        assert pd.notna(feat_df[col].iloc[-1]), f"Unexpected NaN in {col}"


def test_health_and_nifty500_seeded(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["stocks_indexed"] >= 490


def test_search_stocks(client):
    resp = client.get("/api/stocks/search?q=RELIANCE")
    assert resp.status_code == 200
    data = resp.json()
    assert any(item["symbol"] == "RELIANCE" for item in data["results"])


def test_market_overview_and_indices(client):
    resp = client.get("/api/market/overview?nifty_timeframe=1d")
    assert resp.status_code == 200
    data = resp.json()
    names = {i["name"] for i in data["indices"]}
    assert {"NIFTY 50", "NIFTY BANK", "SENSEX", "NIFTY IT", "NIFTY NEXT 50"}.issubset(names)
    assert len(data["nifty50_chart"]) > 20
    assert len(data["sector_heatmap"]) >= 5


def test_stock_analysis_and_prediction_timeframes(client):
    for tf in ("5m", "15m", "1h", "1d"):
        resp = client.get(f"/api/stocks/RELIANCE?timeframe={tf}")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["stock"]["symbol"] == "RELIANCE"
        assert len(payload["candles"]) > 20
        pred = payload["prediction"]
        assert pred["predicted_direction"] in ("Bullish", "Bearish", "Neutral")
        assert 0 < pred["confidence"] <= 100
        assert len(pred["top_drivers"]) >= 3


def test_prediction_performance_summary(client):
    resp = client.get("/api/predictions/performance/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data["timeframes"]) == {"5m", "15m", "1h", "1d"}
    for tf in ("5m", "15m", "1h", "1d"):
        m = data["models"][tf]
        assert m["test_size"] > 0
        assert len(m["walk_forward_folds"]) >= 2
        assert len(m["test_metrics"]["confusion_matrix"]) == 2


def test_screener_presets(client):
    resp = client.get("/api/screener?preset=top_gainers")
    assert resp.status_code == 200
    assert "results" in resp.json()


def test_watchlist_crud(client):
    res = client.get("/api/watchlists?profile_name=pytest_profile")
    assert res.status_code == 200
    wl_id = res.json()["watchlists"][0]["id"]

    add_res = client.post(f"/api/watchlists/{wl_id}/items", json={"symbol": "TCS"})
    assert add_res.status_code == 200

    check_res = client.get("/api/watchlists?profile_name=pytest_profile")
    items = check_res.json()["watchlists"][0]["items"]
    assert any(x["symbol"] == "TCS" for x in items)

    del_res = client.delete(f"/api/watchlists/{wl_id}/items/TCS")
    assert del_res.status_code == 200


def test_live_ticks_and_root_endpoint(client):
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "running"

    tick_res = client.get("/api/market/ticks?symbols=RELIANCE")
    assert tick_res.status_code == 200
    body = tick_res.json()
    assert body["status"] == "ok"
    assert body["indices_ticked"] >= 1
    assert body["stocks_ticked"] >= 1
    assert body["updated_at"].endswith("+00:00") or body["updated_at"].endswith("Z")


def test_when_and_what_to_buy_strategy(client):
    strat = client.get("/api/stocks/RELIANCE/strategy")
    assert strat.status_code == 200
    payload = strat.json()
    assert payload["symbol"] == "RELIANCE"
    tfs = {r["timeframe"] for r in payload["when_to_buy_matrix"]}
    assert tfs == {"5m", "15m", "1h", "1d"}
    assert "checks" in payload["what_to_buy"]
    assert len(payload["what_to_buy"]["checks"]) >= 8

    radar = client.get("/api/strategy/buy-radar?limit=6")
    assert radar.status_code == 200
    assert radar.json()["count"] >= 1
