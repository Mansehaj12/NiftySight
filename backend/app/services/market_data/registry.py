from typing import Dict

from app.core.config import settings
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.broker_providers import (
    AngelSmartAPIProvider,
    KiteConnectProvider,
    UpstoxProvider,
)
from app.services.market_data.demo_provider import DemoMarketProvider
from app.services.market_data.yfinance_provider import YFinanceMarketProvider


class MarketProviderRegistry:
    def __init__(self) -> None:
        self.upstox = UpstoxProvider()
        self.kite = KiteConnectProvider()
        self.angel = AngelSmartAPIProvider()
        self.yfinance = YFinanceMarketProvider()
        self.demo = DemoMarketProvider()

    def get_primary_provider(self) -> MarketDataProvider:
        mode = settings.MARKET_DATA_PROVIDER.lower().strip()
        if mode == "demo":
            return self.demo
        if mode == "upstox" and self.upstox.is_configured():
            return self.upstox
        if mode == "kite" and self.kite.is_configured():
            return self.kite
        if mode == "angel" and self.angel.is_configured():
            return self.angel
        if mode == "yfinance":
            return self.yfinance

        # Auto priority: configured live broker -> legitimate delayed Yahoo Finance -> demo fallback
        for broker in (self.upstox, self.kite, self.angel):
            if broker.is_configured():
                return broker
        return self.yfinance

    def get_provider_status(self) -> Dict:
        active = self.get_primary_provider()
        return {
            "active_provider": active.name,
            "freshness_mode": active.freshness_mode,
            "providers": {
                "upstox": {"configured": self.upstox.is_configured(), "mode": "LIVE"},
                "kite_connect": {"configured": self.kite.is_configured(), "mode": "LIVE"},
                "angel_smartapi": {"configured": self.angel.is_configured(), "mode": "LIVE"},
                "yfinance": {"configured": True, "mode": "DELAYED_15M"},
                "demo": {"configured": True, "mode": "DEMO_MODE"},
            },
        }


provider_registry = MarketProviderRegistry()
