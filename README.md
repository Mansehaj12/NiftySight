# NiftySight — Indian Stock Market Intelligence & ML Prediction Platform

NiftySight is a full-stack Indian equities analytics and probabilistic machine-learning platform focused on **NSE/BSE** and the **NIFTY 500** universe.

> **Disclaimer**: All ML price targets, directional biases, and probabilities are statistical estimates derived from historical market patterns. They are **not** guaranteed future prices or investment advice.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS v4, TradingView Lightweight Charts (interactive OHLCV candlesticks, volume, zoom/pan, crosshair, toggleable SMA/EMA/Bollinger Bands/VWAP/RSI/MACD), and Recharts analytics.
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0, Pydantic v2, IST market calendar (`Asia/Kolkata`), and modular market data providers.
- **Database**: PostgreSQL primary (`DATABASE_URL` via `.env` or `docker-compose.yml`), with automatic local SQLite development fallback (`ALLOW_SQLITE_FALLBACK=true`) when PostgreSQL is not running.
- **ML Engine (`backend/app/ml/`)**:
  - Technical indicators & leakage-free causal feature engineering (`ret_1..10`, SMA/EMA/VWAP ratios, RSI, MACD, Bollinger %B & bandwidth, ATR, volume z-score, candle body/wick ratios, NIFTY 50 relative strength).
  - Benchmarks **LightGBM**, **XGBoost**, and **Random Forest** across `5m`, `15m`, `1h`, and `1d` timeframes using chronological Train (70%) / Validation (15%) / Test (15%) splits + expanding-window walk-forward validation.

---

## Market Data Providers & Compliance

NiftySight **never scrapes** broker websites and **never exposes API keys** to the browser:

1. **Upstox API v2** (`UPSTOX_ACCESS_TOKEN`) — `LIVE`
2. **Zerodha Kite Connect v3** (`KITE_API_KEY`, `KITE_ACCESS_TOKEN`) — `LIVE`
3. **Angel One SmartAPI** (`ANGEL_API_KEY`, `ANGEL_ACCESS_TOKEN`) — `LIVE`
4. **Yahoo Finance (`yfinance`)** — Legitimate `DELAYED_15M` / `HISTORICAL` NSE & BSE feed (`.NS`, `^NSEI`, `^NSEBANK`, `^BSESN`, `^CNXIT`, `^NSMIDCP`)
5. **Demo Snapshot Mode** — Explicit `DEMO_MODE` fallback when offline or rate-limited (clearly badged in the UI)

---

## Setup & Running Instructions

### 1. Database (PostgreSQL via Docker or Local Instance)

```bash
docker compose up -d
```

Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` and any optional broker API credentials.

### 2. Backend Setup & ML Training

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Train & evaluate ML models across 5m, 15m, 1h, and 1d timeframes
python -m app.ml.trainer

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.

### 4. Running Tests

```bash
cd backend
.venv\Scripts\pytest.exe -v
```
