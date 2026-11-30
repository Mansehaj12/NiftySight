import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { RefreshCw, TrendingDown, TrendingUp } from "lucide-react";
import { CandlestickChart, type OscillatorKey, type OverlayKey } from "../charts/CandlestickChart";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { LivePrice } from "../components/LivePrice";
import { MoversTable } from "../components/MoversTable";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { Sparkline } from "../components/Sparkline";
import { api } from "../services/api";
import type { MarketOverviewResponse, Timeframe } from "../types/market";
import { formatISTTime, formatNumber, formatPct } from "../utils/format";

const DEFAULT_OVERLAYS: Record<OverlayKey, boolean> = {
  sma_5: false,
  sma_20: false,
  sma_50: false,
  sma_200: false,
  ema_20: false,
  bb: false,
  vwap: false,
};

export function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState<MarketOverviewResponse | null>(null);
  const [timeframe, setTimeframe] = useState<Timeframe>("1d");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [autoStream, setAutoStream] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const tickingRef = useRef(false);

  const loadData = async (tf: Timeframe, silent = false) => {
    try {
      if (!silent) setError(null);
      const res = await api.getMarketOverview(tf);
      setData(res);
    } catch (err) {
      if (!silent) {
        setError(err instanceof Error ? err.message : "Failed to load market overview");
      }
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadData(timeframe);
  }, [timeframe]);

  // Live intraday polling every 8 seconds with in-flight guard when NSE is open
  useEffect(() => {
    if (!autoStream || !data?.market_status?.is_open) return;
    const interval = setInterval(async () => {
      if (tickingRef.current) return;
      tickingRef.current = true;
      try {
        await api.pollLiveTicks();
        await loadData(timeframe, true);
      } catch {
        // silent background tick error
      } finally {
        tickingRef.current = false;
      }
    }, 8000);
    return () => clearInterval(interval);
  }, [autoStream, data?.market_status?.is_open, timeframe]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await api.pollLiveTicks();
      await api.refreshMarket();
      await loadData(timeframe, true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refresh failed");
    } finally {
      setRefreshing(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <CardSkeleton key={i} rows={1} />
          ))}
        </div>
        <CardSkeleton rows={8} />
      </div>
    );
  }

  if (error && !data) {
    return <ErrorBanner message={error} onRetry={() => loadData(timeframe)} />;
  }

  if (!data) return null;

  const { breadth } = data;
  const advPct = breadth.total_tracked > 0 ? (breadth.advances / breadth.total_tracked) * 100 : 50;
  const decPct = breadth.total_tracked > 0 ? (breadth.declines / breadth.total_tracked) * 100 : 50;

  return (
    <div className="space-y-5">
      {/* Header / Market Status Strip */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D] tracking-tight">
            Indian Market Pulse
          </h1>
          <p className="text-[12px] text-[#64748B]">
            NSE / BSE Benchmark Overview, Sector Breadth &amp; ML Directional Signals
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <FreshnessBadge mode={data.data_freshness.mode} marketStatus={data.market_status} />
          {data.market_status.is_open && (
            <button
              type="button"
              onClick={() => setAutoStream((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded border text-[11px] font-medium ${
                autoStream
                  ? "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]"
                  : "bg-[#F1F5F9] text-[#64748B] border-[#E5EAF1]"
              }`}
              title="Toggle automatic 10-second intraday tick updates"
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  autoStream ? "bg-[#16A34A] animate-pulse" : "bg-[#94A3B8]"
                }`}
              />
              {autoStream ? "Live Ticks: ON (8s)" : "Live Ticks: Paused"}
            </button>
          )}
          <span className="text-[11px] text-[#64748B] tabular-nums">
            Updated: {formatISTTime(data.data_freshness.last_updated)}
          </span>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border border-[#E5EAF1] bg-white hover:bg-[#F1F5F9] text-[12px] font-medium text-[#172B4D] disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => loadData(timeframe)} />}

      {/* 5 Core Benchmark Indices Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {data.indices.map((idx) => {
          const pos = idx.change >= 0;
          return (
            <div key={idx.symbol} className="panel-card p-3.5 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[11px] font-semibold text-[#64748B] truncate">
                  {idx.name}
                </div>
                <div className="text-[17px] font-bold text-[#172B4D] tabular-nums mt-0.5">
                  <LivePrice value={idx.last_price} formatted={formatNumber(idx.last_price)} />
                </div>
                <div
                  className={`text-[11px] font-semibold tabular-nums mt-0.5 ${
                    pos ? "text-[#16A34A]" : "text-[#DC2626]"
                  }`}
                >
                  {idx.change >= 0 ? "+" : ""}
                  {formatNumber(idx.change)} ({formatPct(idx.pct_change)})
                </div>
              </div>
              <div className="shrink-0">
                <Sparkline data={idx.sparkline} positive={pos} />
              </div>
            </div>
          );
        })}
      </section>

      {/* Main Analytics Row: NIFTY 50 Chart + Breadth & Sector Heatmap */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* NIFTY 50 Interactive Chart */}
        <div className="lg:col-span-7 panel-card overflow-hidden">
          <div className="px-4 py-3 border-b border-[#E5EAF1] flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-semibold text-[#172B4D]">
                NIFTY 50 Index Performance
              </h2>
              <p className="text-[11px] text-[#64748B]">
                Interactive OHLCV benchmark chart (^NSEI)
              </p>
            </div>
            <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded">
              {(["5m", "15m", "1h", "1d"] as Timeframe[]).map((tf) => (
                <button
                  key={tf}
                  type="button"
                  onClick={() => setTimeframe(tf)}
                  className={`px-2.5 py-1 rounded text-[11px] font-semibold transition-colors ${
                    timeframe === tf
                      ? "bg-white text-[#2563EB] shadow-xs"
                      : "text-[#64748B] hover:text-[#172B4D]"
                  }`}
                >
                  {tf.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
          <CandlestickChart
            candles={data.nifty50_chart}
            overlays={DEFAULT_OVERLAYS}
            oscillator={"none" as OscillatorKey}
            height={340}
            isIndex
          />
        </div>

        {/* Market Breadth & Sector Heatmap */}
        <div className="lg:col-span-5 flex flex-col gap-4">
          {/* Advances vs Declines */}
          <div className="panel-card p-4">
            <div className="flex items-center justify-between mb-2">
              <h2 className="text-[13px] font-semibold text-[#172B4D]">
                Market Breadth (NIFTY 50 Bellwethers)
              </h2>
              <span className="text-[11px] text-[#64748B] tabular-nums">
                A/D Ratio: <strong className="text-[#172B4D]">{breadth.ad_ratio}</strong>
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-[#F1F5F9] overflow-hidden flex">
              <div className="bg-[#16A34A] h-full" style={{ width: `${advPct}%` }} />
              <div className="bg-[#DC2626] h-full" style={{ width: `${decPct}%` }} />
            </div>
            <div className="flex items-center justify-between text-[12px] mt-2 tabular-nums">
              <span className="text-[#16A34A] font-semibold">
                Advances: {breadth.advances} ({advPct.toFixed(0)}%)
              </span>
              <span className="text-[#64748B] text-[11px]">Unchanged: {breadth.unchanged}</span>
              <span className="text-[#DC2626] font-semibold">
                Declines: {breadth.declines} ({decPct.toFixed(0)}%)
              </span>
            </div>
          </div>

          {/* Sector Performance Heatmap */}
          <div className="panel-card p-4 flex-1">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-[13px] font-semibold text-[#172B4D]">
                Sector Performance Heatmap
              </h2>
              <button
                type="button"
                onClick={() => navigate("/market")}
                className="text-[11px] font-medium text-[#2563EB] hover:underline"
              >
                Full Market View
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {data.sector_heatmap.map((sec) => {
                const pos = sec.pct_change >= 0;
                const intensity = Math.min(1, Math.abs(sec.pct_change) / 2.5);
                const bg = pos
                  ? `rgba(22, 163, 74, ${0.07 + intensity * 0.14})`
                  : `rgba(220, 38, 38, ${0.07 + intensity * 0.14})`;
                const border = pos ? "rgba(22, 163, 74, 0.25)" : "rgba(220, 38, 38, 0.25)";
                return (
                  <div
                    key={sec.symbol}
                    style={{ backgroundColor: bg, borderColor: border }}
                    className="rounded border p-2.5"
                  >
                    <div className="text-[11px] font-semibold text-[#172B4D] truncate">
                      {sec.name}
                    </div>
                    <div
                      className={`text-[13px] font-bold tabular-nums mt-0.5 ${
                        pos ? "text-[#16A34A]" : "text-[#DC2626]"
                      }`}
                    >
                      {formatPct(sec.pct_change)}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="grid grid-cols-2 gap-3 mt-3 pt-3 border-t border-[#E5EAF1] text-[11px]">
              <div>
                <div className="flex items-center gap-1 font-semibold text-[#16A34A] mb-1">
                  <TrendingUp className="w-3.5 h-3.5" /> Top Gaining Sectors
                </div>
                {data.top_gaining_sectors.slice(0, 3).map((s) => (
                  <div key={s.symbol} className="flex justify-between py-0.5 text-[#172B4D] tabular-nums">
                    <span className="truncate">{s.name}</span>
                    <span className="font-semibold text-[#16A34A]">{formatPct(s.pct_change)}</span>
                  </div>
                ))}
              </div>
              <div>
                <div className="flex items-center gap-1 font-semibold text-[#DC2626] mb-1">
                  <TrendingDown className="w-3.5 h-3.5" /> Top Declining Sectors
                </div>
                {data.top_declining_sectors.slice(0, 3).map((s) => (
                  <div key={s.symbol} className="flex justify-between py-0.5 text-[#172B4D] tabular-nums">
                    <span className="truncate">{s.name}</span>
                    <span className="font-semibold text-[#DC2626]">{formatPct(s.pct_change)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Movers & High-Conviction ML Signals */}
      <section className="grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-4 gap-4">
        <MoversTable title="Top Gainers" subtitle="Intraday / Latest Session" rows={data.top_gainers} />
        <MoversTable title="Top Losers" subtitle="Intraday / Latest Session" rows={data.top_losers} />
        <MoversTable
          title="Most Active Stocks"
          subtitle="By Trading Volume"
          rows={data.most_active}
          showVolume
        />
        <MoversTable
          title="High-Conviction ML Signals"
          subtitle="Next-Day Probabilistic Bias"
          rows={data.ml_signals.slice(0, 7)}
          showPrediction
        />
      </section>
    </div>
  );
}
