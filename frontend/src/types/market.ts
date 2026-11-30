export type Timeframe = "5m" | "15m" | "1h" | "1d";
export type FreshnessMode = "LIVE" | "DELAYED_15M" | "HISTORICAL" | "DEMO_MODE";
export type Direction = "Bullish" | "Bearish" | "Neutral";

export interface MarketStatus {
  exchange: string;
  status: "OPEN" | "CLOSED" | "PRE_OPEN";
  session: string;
  is_open: boolean;
  ist_timestamp: string;
  ist_display: string;
  trading_hours: string;
}

export interface IndexSnapshot {
  symbol: string;
  name: string;
  last_price: number;
  prev_close: number;
  change: number;
  pct_change: number;
  sparkline: number[];
  data_source: string;
  freshness_mode: FreshnessMode;
  updated_at: string;
}

export interface StockRow {
  symbol: string;
  company_name: string;
  sector: string;
  cap_tier: string;
  market_cap_cr: number;
  is_nifty50: boolean;
  is_nifty_next50: boolean;
  last_price: number | null;
  prev_close: number | null;
  change: number | null;
  pct_change: number | null;
  volume: number | null;
  day_high: number | null;
  day_low: number | null;
  week_52_high: number | null;
  week_52_low: number | null;
  rsi_14: number | null;
  sma_5?: number | null;
  sma_20: number | null;
  sma_50: number | null;
  sma_200?: number | null;
  ema_20: number | null;
  volume_ratio?: number | null;
  short_term_trend?: Direction | null;
  long_term_trend?: Direction | null;
  volume_confirmed?: boolean | null;
  roe_pct?: number | null;
  roce_pct?: number | null;
  debt_to_equity?: number | null;
  free_cashflow_cr?: number | null;
  trailing_pe?: number | null;
  quality_score?: number | null;
  prediction_direction: Direction | null;
  prediction_confidence: number | null;
  predicted_change_pct: number | null;
  data_source: string | null;
  freshness_mode: FreshnessMode | null;
  updated_at: string | null;
}

export interface OHLCVBar {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface IndicatorPoint {
  time: number;
  value: number;
}

export interface IndicatorSeries {
  sma_5: IndicatorPoint[];
  sma_20: IndicatorPoint[];
  sma_50: IndicatorPoint[];
  sma_200: IndicatorPoint[];
  ema_20: IndicatorPoint[];
  bb_upper: IndicatorPoint[];
  bb_mid: IndicatorPoint[];
  bb_lower: IndicatorPoint[];
  vwap: IndicatorPoint[];
  rsi_14: IndicatorPoint[];
  macd: IndicatorPoint[];
  macd_signal: IndicatorPoint[];
  macd_hist: IndicatorPoint[];
}

export interface TrendVolumeSummary {
  short_term: {
    trend: Direction;
    signal: string;
    sma_5: number | null;
    sma_20: number | null;
    spread_pct: number;
  };
  long_term: {
    trend: Direction;
    signal: string;
    sma_50: number | null;
    sma_200: number | null;
    spread_pct: number;
  };
  volume: {
    latest: number;
    avg_20: number;
    ratio: number;
    confirmed: boolean;
    status: string;
  };
  when_to_buy_verdict: string;
}

export interface FundamentalCheck {
  category: string;
  label: string;
  value: string;
  target: string;
  status: "PASS" | "FAIL" | "N/A";
  weight: number;
}

export interface MarginHistoryPoint {
  year: string;
  revenue_cr: number | null;
  operating_margin_pct: number | null;
  net_margin_pct: number | null;
  eps: number | null;
}

export interface FundamentalSnapshot {
  symbol: string;
  roe_pct: number | null;
  roce_pct: number | null;
  op_margin_pct: number | null;
  net_margin_pct: number | null;
  revenue_cagr_pct: number | null;
  eps_growth_pct: number | null;
  debt_to_equity: number | null;
  interest_coverage: number | null;
  operating_cashflow_cr: number | null;
  free_cashflow_cr: number | null;
  trailing_pe: number | null;
  forward_pe: number | null;
  peg_ratio: number | null;
  promoter_holding_pct: number | null;
  institutional_holding_pct: number | null;
  margin_history: MarginHistoryPoint[];
  checks: FundamentalCheck[];
  quality_score: number;
  quality_verdict: string;
  data_source: string;
  updated_at: string;
}

export interface StockStrategyResponse {
  symbol: string;
  what_to_buy: FundamentalSnapshot;
  when_to_buy_matrix: Array<
    TrendVolumeSummary & {
      timeframe: Timeframe;
      verdict: string;
      ml_direction: Direction;
      ml_confidence: number;
    }
  >;
}

export interface BuyRadarItem {
  symbol: string;
  company_name: string;
  sector: string;
  last_price: number;
  pct_change: number;
  volume: number;
  volume_ratio: number | null;
  volume_confirmed: boolean | null;
  sma_5: number | null;
  sma_20: number | null;
  sma_50: number | null;
  sma_200: number | null;
  short_term_trend: Direction | null;
  long_term_trend: Direction | null;
  prediction_direction: Direction | null;
  prediction_confidence: number | null;
  quality_score: number;
  quality_verdict: string;
  roe_pct: number | null;
  roce_pct: number | null;
  debt_to_equity: number | null;
  free_cashflow_cr: number | null;
  trailing_pe: number | null;
  promoter_holding_pct: number | null;
  timing_score: number;
  combined_score: number;
  action_tag: string;
}

export interface PredictionDriver {
  feature: string;
  indicator: string;
  raw_value: number;
  importance: number;
  z_score: number;
  impact_score: number;
  signal: Direction;
}

export interface ActualVsPredictedPoint {
  timestamp: number;
  label: string;
  actual_price: number;
  predicted_price: number;
}

export interface ModelMetrics {
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  directional_accuracy: number;
  mae: number;
  rmse: number;
  confusion_matrix: number[][];
}

export interface StockPrediction {
  symbol: string;
  timeframe: Timeframe;
  current_price: number;
  predicted_direction: Direction;
  estimated_price: number;
  price_range_low: number;
  price_range_high: number;
  expected_move_pct: number;
  confidence: number;
  prob_up: number;
  top_drivers: PredictionDriver[];
  historical_comparison: ActualVsPredictedPoint[];
  model_name: string;
  model_version: string;
  historical_performance: ModelMetrics;
  evaluation_window: string;
  dataset_size: number;
  freshness_mode: FreshnessMode;
  generated_at: string;
  disclaimer: string;
}

export interface StockAnalysisResponse {
  stock: {
    symbol: string;
    company_name: string;
    sector: string;
    industry: string;
    cap_tier: string;
    market_cap_cr: number;
    isin: string | null;
    is_nifty50: boolean;
    is_nifty_next50: boolean;
  };
  quote: {
    last_price: number;
    prev_close: number;
    open_price: number;
    day_high: number;
    day_low: number;
    volume: number;
    week_52_high: number;
    week_52_low: number;
    change: number;
    pct_change: number;
    rsi_14: number | null;
    sma_20: number | null;
    sma_50: number | null;
    ema_20: number | null;
    data_source: string;
    freshness_mode: FreshnessMode;
    updated_at: string;
  };
  timeframe: Timeframe;
  candles: OHLCVBar[];
  indicators: IndicatorSeries;
  prediction: StockPrediction;
  market_status: MarketStatus;
}

export interface MarketOverviewResponse {
  market_status: MarketStatus;
  data_freshness: {
    mode: FreshnessMode;
    provider: string;
    last_updated: string;
  };
  indices: IndexSnapshot[];
  breadth: {
    advances: number;
    declines: number;
    unchanged: number;
    total_tracked: number;
    ad_ratio: number;
  };
  nifty50_chart: OHLCVBar[];
  nifty50_timeframe: Timeframe;
  sector_heatmap: IndexSnapshot[];
  top_gaining_sectors: IndexSnapshot[];
  top_declining_sectors: IndexSnapshot[];
  constituent_sectors: Array<{
    sector: string;
    avg_pct_change: number;
    advancers: number;
    decliners: number;
    count: number;
  }>;
  top_gainers: StockRow[];
  top_losers: StockRow[];
  most_active: StockRow[];
  ml_signals: StockRow[];
}

export interface TimeframeModelEvaluation {
  timeframe: Timeframe;
  model_name: string;
  model_version: string;
  feature_importance: Array<{ feature: string; label: string; importance: number }>;
  test_metrics: ModelMetrics;
  leaderboard: Array<{
    model_name: string;
    val_metrics: ModelMetrics;
    selection_score: number;
  }>;
  walk_forward_folds: Array<{
    fold: number;
    train_samples: number;
    test_samples: number;
    period: string;
    accuracy: number;
    f1_score: number;
    directional_accuracy: number;
    mae: number;
  }>;
  actual_vs_predicted: ActualVsPredictedPoint[];
  train_size: number;
  val_size: number;
  test_size: number;
  total_samples: number;
  date_range_start: string;
  date_range_end: string;
  data_source: string;
  trained_at: string;
}

export interface WatchlistData {
  id: number;
  name: string;
  profile_name: string;
  items: StockRow[];
}

export interface HealthResponse {
  status: string;
  database_backend: string;
  stocks_indexed: number;
  quotes_cached: number;
  market_status: MarketStatus;
  data_provider: {
    active_provider: string;
    freshness_mode: FreshnessMode;
    providers: Record<string, { configured: boolean; mode: string }>;
  };
}
