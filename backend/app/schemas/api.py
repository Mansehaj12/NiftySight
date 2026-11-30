from typing import List, Optional
from pydantic import BaseModel, Field


class WatchlistCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    profile_name: str = Field(default="default", max_length=64)


class WatchlistItemCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)


class ScreenerFilterParams(BaseModel):
    preset: Optional[str] = None
    sector: Optional[str] = None
    cap_tier: Optional[str] = None
    direction: Optional[str] = None
    min_rsi: Optional[float] = None
    max_rsi: Optional[float] = None
    min_pct_change: Optional[float] = None
    max_pct_change: Optional[float] = None
    min_volume: Optional[int] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    ma_crossover: Optional[str] = None
    sort_by: str = "market_cap_cr"
    sort_dir: str = "desc"
    limit: int = 100
    offset: int = 0
