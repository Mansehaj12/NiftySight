import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Bookmark, BookmarkCheck, Layers } from "lucide-react";
import { CandlestickChart, type OscillatorKey, type OverlayKey } from "../charts/CandlestickChart";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { LivePrice } from "../components/LivePrice";
import { PredictionPanel } from "../components/PredictionPanel";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { StockAnalysisResponse, StockPrediction, Timeframe, WatchlistData } from "../types/market";
import { formatINR, formatISTTime, formatMarketCap, formatPct, formatVolume } from "../utils/format";

interface Props {
  profile: string;
}

const CHART_TIMEFRAMES: Array<{ key: Timeframe; label: string }> = [
  { key: "5m", label: "5 Min" },
  { key: "15m", label: "15 Min" },
  { key: "1h", label: "1 Hour" },
  { key: "1d", label: "1 Day" },
];

const OVERLAY_OPTIONS: Array<{ key: OverlayKey; label: string; color: string }> = [
  { key: "sma_20", label: "SMA 20", color: "#2563EB" },
  { key: "sma_50", label: "SMA 50", color: "#D97706" },
  { key: "ema_20", label: "EMA 20", color: "#0891B2" },
  { key: "bb", label: "Bollinger Bands", color: "#64748B" },
  { key: "vwap", label: "VWAP", color: "#7C3AED" },
];

export function StockAnalysisPage({ profile }: Props) {
  const { symbol = "RELIANCE" } = useParams<{ symbol: string }>();
  const navigate = useNavigate();

  const [chartTf, setChartTf] = useState<Timeframe>("1d");
  const [data, setData] = useState<StockAnalysisResponse | null>(null);
  const [prediction, setPrediction] = useState<StockPrediction | null>(null);
  const [predLoading, setPredLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [overlays, setOverlays] = useState<Record<OverlayKey, boolean>>({
    sma_20: false,
    sma_50: false,
    ema_20: false,
    bb: false,
    vwap: false,
  });
  const [oscillator, setOscillator] = useState<OscillatorKey>("none");
  const [watchlist, setWatchlist] = useState<WatchlistData | null>(null);
  const [watchSaving, setWatchSaving] = useState(false);

  const loadAnalysis = async (sym: string, tf: Timeframe, silent = false) => {
    try {
      if (!silent) {
        setLoading(true);
        setError(null);
      }
      const res = await api.getStockAnalysis(sym, tf);
      setData(res);
      setPrediction((prev) => (silent && prev && prev.timeframe !== tf ? prev : res.prediction));
    } catch (err) {
      if (!silent) {
        setError(err instanceof Error ? err.message : "Failed to load stock analysis");
      }
    } finally {
      if (!silent) setLoading(false);
    }
  };

  const loadWatchlist = async () => {
    try {
      const res = await api.getWatchlists(profile);
      setWatchlist(res.watchlists[0] ?? null);
    } catch {
      // ignore watchlist fetch failures here
    }
  };

  useEffect(() => {
    loadAnalysis(symbol, chartTf);
  }, [symbol, chartTf]);

  useEffect(() => {
    if (!data?.market_status?.is_open) return;
    const interval = setInterval(async () => {
      try {
        await api.pollLiveTicks([symbol]);
        await loadAnalysis(symbol, chartTf, true);
      } catch {
        // silent background tick
      }
    }, 12000);
    return () => clearInterval(interval);
  }, [symbol, chartTf, data?.market_status?.is_open]);

  useEffect(() => {
    loadWatchlist();
  }, [profile]);

  const handlePredictionTimeframe = async (tf: Timeframe) => {
    setPredLoading(true);
    try {
      const res = await api.getStockPrediction(symbol, tf);
      setPrediction(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction failed");
    } finally {
      setPredLoading(false);
    }
  };

  const isInWatchlist = watchlist?.items.some(
    (it) => it.symbol.toUpperCase() === symbol.toUpperCase()
  );

  const toggleWatchlist = async () => {
    if (!watchlist) return;
    setWatchSaving(true);
    try {
      if (isInWatchlist) {
        await api.removeWatchlistItem(watchlist.id, symbol);
      } else {
        await api.addWatchlistItem(watchlist.id, symbol);
      }
      await loadWatchlist();
    } finally {
      setWatchSaving(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <CardSkeleton rows={2} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8">
            <CardSkeleton rows={8} />
          </div>
          <div className="lg:col-span-4">
            <CardSkeleton rows={8} />
          </div>
        </div>
      </div>
    );
  }

  if (error && !data) {
    return <ErrorBanner message={error} onRetry={() => loadAnalysis(symbol, chartTf)} />;
  }

  if (!data) return null;

  const { stock, quote } = data;
  const pos = quote.change >= 0;
  const dayRangePct =
    quote.day_high > quote.day_low
      ? Math.min(100, Math.max(0, ((quote.last_price - quote.day_low) / (quote.day_high - quote.day_low)) * 100))
      : 50;
  const w52Pct =
    quote.week_52_high > quote.week_52_low
      ? Math.min(100, Math.max(0, ((quote.last_price - quote.week_52_low) / (quote.week_52_high - quote.week_52_low)) * 100))
      : 50;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => navigate("/stocks")}
          className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#64748B] hover:text-[#172B4D]"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Stock Explorer
        </button>
        <FreshnessBadge mode={quote.freshness_mode} marketStatus={data.market_status} />
      </div>

      {error && <ErrorBanner message={error} onRetry={() => loadAnalysis(symbol, chartTf)} />}

      {/* Stock Quote Header */}
      <section className="panel-card p-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-4 border-b border-[#E5EAF1]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-[20px] font-bold text-[#172B4D] tracking-tight">
                {stock.company_name}
              </h1>
              <span className="px-2 py-0.5 rounded bg-[#F1F5F9] text-[#172B4D] text-[12px] font-semibold">
                NSE: {stock.symbol}
              </span>
              <span className="px-2 py-0.5 rounded bg-[#EFF6FF] text-[#2563EB] text-[11px] font-medium">
                {stock.sector}
              </span>
              {stock.is_nifty50 && (
                <span className="px-2 py-0.5 rounded border border-[#E5EAF1] text-[#64748B] text-[11px] font-medium">
                  NIFTY 50
                </span>
              )}
            </div>
            <div className="text-[11px] text-[#64748B] mt-1 flex flex-wrap gap-3">
              <span>Cap Tier: <strong className="text-[#172B4D]">{stock.cap_tier}</strong></span>
              {stock.isin && <span>ISIN: <strong className="text-[#172B4D]">{stock.isin}</strong></span>}
              <span>Updated: <strong className="text-[#172B4D]">{formatISTTime(quote.updated_at)}</strong></span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <div className="text-left lg:text-right tabular-nums">
              <div className="text-[24px] font-bold text-[#172B4D] leading-tight">
                <LivePrice value={quote.last_price} formatted={formatINR(quote.last_price)} />
              </div>
              <div
                className={`text-[13px] font-semibold ${
                  pos ? "text-[#16A34A]" : "text-[#DC2626]"
                }`}
              >
                {quote.change >= 0 ? "+" : ""}
                {formatINR(quote.change)} ({formatPct(quote.pct_change)})
              </div>
            </div>

            <button
              type="button"
              disabled={watchSaving || !watchlist}
              onClick={toggleWatchlist}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded border text-[12px] font-semibold transition-colors ${
                isInWatchlist
                  ? "bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]"
                  : "bg-white border-[#E5EAF1] text-[#172B4D] hover:bg-[#F7F9FC]"
              }`}
            >
              {isInWatchlist ? (
                <>
                  <BookmarkCheck className="w-4 h-4" /> In Watchlist
                </>
              ) : (
                <>
                  <Bookmark className="w-4 h-4" /> Add to Watchlist
                </>
              )}
            </button>
          </div>
        </div>

        {/* Key Market Metrics Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 pt-4 text-[12px] tabular-nums">
          <div>
            <div className="text-[11px] text-[#64748B]">Prev. Close</div>
            <div className="font-semibold text-[#172B4D] mt-0.5">{formatINR(quote.prev_close)}</div>
          </div>
          <div>
            <div className="text-[11px] text-[#64748B]">Open Price</div>
            <div className="font-semibold text-[#172B4D] mt-0.5">{formatINR(quote.open_price)}</div>
          </div>
          <div>
            <div className="text-[11px] text-[#64748B]">Volume</div>
            <div className="font-semibold text-[#172B4D] mt-0.5">{formatVolume(quote.volume)}</div>
          </div>
          <div>
            <div className="text-[11px] text-[#64748B]">Market Cap</div>
            <div className="font-semibold text-[#172B4D] mt-0.5">{formatMarketCap(stock.market_cap_cr)}</div>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-[#64748B]">
              <span>Day Low/High</span>
            </div>
            <div className="font-semibold text-[#172B4D] text-[11px] mt-0.5">
              {formatINR(quote.day_low)} – {formatINR(quote.day_high)}
            </div>
            <div className="h-1.5 w-full bg-[#F1F5F9] rounded-full mt-1 relative">
              <div
                className="w-2 h-2 rounded-full bg-[#2563EB] absolute -top-[1px]"
                style={{ left: `calc(${dayRangePct}% - 4px)` }}
              />
            </div>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-[#64748B]">
              <span>52W Low/High</span>
            </div>
            <div className="font-semibold text-[#172B4D] text-[11px] mt-0.5">
              {formatINR(quote.week_52_low)} – {formatINR(quote.week_52_high)}
            </div>
            <div className="h-1.5 w-full bg-[#F1F5F9] rounded-full mt-1 relative">
              <div
                className="w-2 h-2 rounded-full bg-[#172B4D] absolute -top-[1px]"
                style={{ left: `calc(${w52Pct}% - 4px)` }}
              />
            </div>
          </div>
        </div>
      </section>

      {/* Main Split Layout: Candlestick Chart + ML Prediction Panel */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        <div className="lg:col-span-8 panel-card overflow-hidden">
          {/* Chart Controls Bar */}
          <div className="p-3 border-b border-[#E5EAF1] flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded overflow-x-auto">
              {CHART_TIMEFRAMES.map((tf) => (
                <button
                  key={tf.key}
                  type="button"
                  onClick={() => setChartTf(tf.key)}
                  className={`px-2.5 py-1 rounded text-[11px] font-semibold whitespace-nowrap transition-colors ${
                    chartTf === tf.key
                      ? "bg-white text-[#2563EB] shadow-xs"
                      : "text-[#64748B] hover:text-[#172B4D]"
                  }`}
                >
                  {tf.label}
                </button>
              ))}
            </div>

            {/* Optional Technical Indicators (Off by default) */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#64748B] mr-1">
                <Layers className="w-3.5 h-3.5" /> Indicators:
              </span>
              {OVERLAY_OPTIONS.map((opt) => {
                const active = overlays[opt.key];
                return (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() =>
                      setOverlays((prev) => ({ ...prev, [opt.key]: !prev[opt.key] }))
                    }
                    className={`px-2 py-1 rounded border text-[11px] font-medium transition-colors ${
                      active
                        ? "bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]"
                        : "bg-white border-[#E5EAF1] text-[#64748B] hover:text-[#172B4D]"
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}

              <select
                value={oscillator}
                onChange={(e) => setOscillator(e.target.value as OscillatorKey)}
                className="h-7 px-2 rounded border border-[#E5EAF1] bg-white text-[11px] font-medium text-[#172B4D]"
              >
                <option value="none">Oscillator: Off</option>
                <option value="rsi">RSI (14)</option>
                <option value="macd">MACD (12,26,9)</option>
              </select>
            </div>
          </div>

          <CandlestickChart
            candles={data.candles}
            indicators={data.indicators}
            overlays={overlays}
            oscillator={oscillator}
            height={440}
          />
        </div>

        <div className="lg:col-span-4">
          {prediction && (
            <PredictionPanel
              prediction={prediction}
              loading={predLoading}
              onTimeframeChange={handlePredictionTimeframe}
            />
          )}
        </div>
      </section>
    </div>
  );
}
