import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import settings
from app.database.session import SessionLocal, init_db
from app.services.market_service import seed_nifty500_universe

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        count = seed_nifty500_universe(db)
        logging.getLogger(__name__).info("NiftySight initialized with %d NIFTY 500 constituents.", count)
    finally:
        db.close()
    yield


app = FastAPI(
    title="NiftySight Intelligence API",
    description="Indian Stock Market Analytics & Probabilistic ML Prediction Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
def root():
    return {
        "service": "NiftySight Intelligence API",
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }
