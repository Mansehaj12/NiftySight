from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional


@dataclass
class NormalizedBar:
    timestamp: int  # Unix epoch seconds
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass
class NormalizedQuote:
    symbol: str
    last_price: float
    prev_close: float
    open_price: float
    day_high: float
    day_low: float
    volume: int
    week_52_high: float
    week_52_low: float
    change: float
    pct_change: float
    market_cap_cr: float = 0.0
    data_source: str = "yfinance"
    freshness_mode: str = "DELAYED_15M"  # LIVE | DELAYED_15M | HISTORICAL | DEMO_MODE
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    history_bars: List[NormalizedBar] = field(default_factory=list)


@dataclass
class NormalizedIndex:
    symbol: str
    display_name: str
    last_price: float
    prev_close: float
    change: float
    pct_change: float
    sparkline: List[float] = field(default_factory=list)
    data_source: str = "yfinance"
    freshness_mode: str = "DELAYED_15M"
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class MarketDataProvider(ABC):
    name: str = "base"
    freshness_mode: str = "HISTORICAL"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if required credentials/dependencies are available."""

    @abstractmethod
    def fetch_ohlcv(
        self, symbol: str, timeframe: str = "1d", limit: int = 300
    ) -> List[NormalizedBar]:
        """Fetch historical/intraday OHLCV bars for an NSE symbol or index."""

    @abstractmethod
    def fetch_batch_quotes(self, symbols: List[str]) -> Dict[str, NormalizedQuote]:
        """Fetch latest available quotes for a batch of NSE symbols."""

    @abstractmethod
    def fetch_indices(self) -> List[NormalizedIndex]:
        """Fetch core Indian market indices (NIFTY 50, NIFTY BANK, SENSEX, NIFTY IT, NIFTY NEXT 50)."""

    @abstractmethod
    def fetch_sector_indices(self) -> List[NormalizedIndex]:
        """Fetch NSE sectoral index performance."""
