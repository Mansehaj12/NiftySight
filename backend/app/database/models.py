from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utc_now():
    return datetime.now(timezone.utc)


class Stock(Base):
    __tablename__ = "stocks"

    symbol = Column(String(32), primary_key=True, index=True)
    company_name = Column(String(200), nullable=False, index=True)
    sector = Column(String(80), nullable=False, index=True)
    industry = Column(String(120), nullable=False, default="Diversified")
    market_cap_cr = Column(Float, nullable=False, default=0.0)
    cap_tier = Column(String(24), nullable=False, default="Large Cap")
    isin = Column(String(24), nullable=True)
    is_nifty50 = Column(Boolean, nullable=False, default=False)
    is_nifty_next50 = Column(Boolean, nullable=False, default=False)
    is_nifty500 = Column(Boolean, nullable=False, default=True)

    quote = relationship("QuoteSnapshot", back_populates="stock", uselist=False)


class QuoteSnapshot(Base):
    __tablename__ = "quote_snapshots"

    symbol = Column(String(32), ForeignKey("stocks.symbol", ondelete="CASCADE"), primary_key=True)
    last_price = Column(Float, nullable=False)
    prev_close = Column(Float, nullable=False)
    open_price = Column(Float, nullable=False)
    day_high = Column(Float, nullable=False)
    day_low = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False, default=0)
    week_52_high = Column(Float, nullable=False)
    week_52_low = Column(Float, nullable=False)
    change = Column(Float, nullable=False, default=0.0)
    pct_change = Column(Float, nullable=False, default=0.0)
    rsi_14 = Column(Float, nullable=True)
    sma_5 = Column(Float, nullable=True)
    sma_20 = Column(Float, nullable=True)
    sma_50 = Column(Float, nullable=True)
    sma_200 = Column(Float, nullable=True)
    ema_20 = Column(Float, nullable=True)
    volume_ratio = Column(Float, nullable=True)
    short_term_trend = Column(String(32), nullable=True)
    long_term_trend = Column(String(32), nullable=True)
    volume_confirmed = Column(Boolean, nullable=True)
    prediction_direction = Column(String(16), nullable=True)
    prediction_confidence = Column(Float, nullable=True)
    predicted_change_pct = Column(Float, nullable=True)
    data_source = Column(String(40), nullable=False, default="yfinance")
    freshness_mode = Column(String(24), nullable=False, default="DELAYED_15M")
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    stock = relationship("Stock", back_populates="quote")


class FundamentalSnapshot(Base):
    __tablename__ = "fundamental_snapshots"

    symbol = Column(String(32), ForeignKey("stocks.symbol", ondelete="CASCADE"), primary_key=True)
    roe_pct = Column(Float, nullable=True)
    roce_pct = Column(Float, nullable=True)
    op_margin_pct = Column(Float, nullable=True)
    net_margin_pct = Column(Float, nullable=True)
    revenue_cagr_pct = Column(Float, nullable=True)
    eps_growth_pct = Column(Float, nullable=True)
    debt_to_equity = Column(Float, nullable=True)
    interest_coverage = Column(Float, nullable=True)
    operating_cashflow_cr = Column(Float, nullable=True)
    free_cashflow_cr = Column(Float, nullable=True)
    trailing_pe = Column(Float, nullable=True)
    forward_pe = Column(Float, nullable=True)
    peg_ratio = Column(Float, nullable=True)
    promoter_holding_pct = Column(Float, nullable=True)
    institutional_holding_pct = Column(Float, nullable=True)
    margin_history_json = Column(Text, nullable=False, default="[]")
    checks_json = Column(Text, nullable=False, default="[]")
    quality_score = Column(Integer, nullable=False, default=0)
    quality_verdict = Column(String(32), nullable=False, default="Watch")
    data_source = Column(String(40), nullable=False, default="yfinance")
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class OHLCVBar(Base):
    __tablename__ = "ohlcv_bars"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False, index=True)
    timeframe = Column(String(8), nullable=False, index=True)
    timestamp = Column(Integer, nullable=False)  # Unix epoch seconds
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "timestamp", name="uq_ohlcv_sym_tf_ts"),
        Index("ix_ohlcv_sym_tf_ts", "symbol", "timeframe", "timestamp"),
    )


class MarketIndexSnapshot(Base):
    __tablename__ = "market_index_snapshots"

    symbol = Column(String(32), primary_key=True)
    display_name = Column(String(64), nullable=False)
    last_price = Column(Float, nullable=False)
    prev_close = Column(Float, nullable=False)
    change = Column(Float, nullable=False)
    pct_change = Column(Float, nullable=False)
    sparkline_json = Column(Text, nullable=False, default="[]")
    data_source = Column(String(40), nullable=False, default="yfinance")
    freshness_mode = Column(String(24), nullable=False, default="DELAYED_15M")
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timeframe = Column(String(8), nullable=False, index=True)
    model_name = Column(String(64), nullable=False)
    model_version = Column(String(32), nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    train_size = Column(Integer, nullable=False)
    val_size = Column(Integer, nullable=False)
    test_size = Column(Integer, nullable=False)
    date_range_start = Column(String(32), nullable=False)
    date_range_end = Column(String(32), nullable=False)
    accuracy = Column(Float, nullable=False)
    precision_score = Column(Float, nullable=False)
    recall_score = Column(Float, nullable=False)
    f1_score = Column(Float, nullable=False)
    directional_accuracy = Column(Float, nullable=False)
    mae = Column(Float, nullable=False)
    rmse = Column(Float, nullable=False)
    confusion_matrix_json = Column(Text, nullable=False)
    feature_importance_json = Column(Text, nullable=False)
    actual_vs_predicted_json = Column(Text, nullable=False)
    walk_forward_folds_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class PredictionLog(Base):
    __tablename__ = "prediction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False, index=True)
    timeframe = Column(String(8), nullable=False, index=True)
    current_price = Column(Float, nullable=False)
    predicted_direction = Column(String(16), nullable=False)
    estimated_price = Column(Float, nullable=False)
    price_range_low = Column(Float, nullable=False)
    price_range_high = Column(Float, nullable=False)
    expected_move_pct = Column(Float, nullable=False)
    confidence = Column(Float, nullable=False)
    top_drivers_json = Column(Text, nullable=False)
    model_version = Column(String(32), nullable=False)
    freshness_mode = Column(String(24), nullable=False)
    generated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class Watchlist(Base):
    __tablename__ = "watchlists"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(80), nullable=False, default="Core Watchlist")
    profile_name = Column(String(64), nullable=False, default="default", index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    items = relationship("WatchlistItem", back_populates="watchlist", cascade="all, delete-orphan")


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    watchlist_id = Column(Integer, ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False)
    symbol = Column(String(32), ForeignKey("stocks.symbol", ondelete="CASCADE"), nullable=False)
    added_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    watchlist = relationship("Watchlist", back_populates="items")

    __table_args__ = (
        UniqueConstraint("watchlist_id", "symbol", name="uq_watchlist_symbol"),
    )
