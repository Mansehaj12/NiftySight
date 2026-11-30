import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, Clock, ShieldCheck, TrendingUp } from "lucide-react";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { BuyRadarItem } from "../types/market";
import { directionStyles, formatINR, formatPct } from "../utils/format";

export function BuyRadarPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<BuyRadarItem[]>([]);
  const [filterMode, setFilterMode] = useState<"ALL" | "QUALITY" | "TIMING" | "BOTH">("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await api.getBuyRadar(20);
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Buy Radar");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading && items.length === 0) return <CardSkeleton rows={10} />;
  if (error && items.length === 0) return <ErrorBanner message={error} onRetry={load} />;

  const qualityCount = items.filter((i) => i.quality_score >= 60).length;
  const timingCount = items.filter(
    (i) => i.short_term_trend === "Bullish" && i.volume_confirmed
  ).length;
  const bothCount = items.filter(
    (i) => i.quality_score >= 60 && i.short_term_trend === "Bullish" && i.volume_confirmed
  ).length;

  const filtered = items.filter((it) => {
    if (filterMode === "QUALITY") return it.quality_score >= 60;
    if (filterMode === "TIMING") return it.short_term_trend === "Bullish" && it.volume_confirmed;
    if (filterMode === "BOTH") {
      return it.quality_score >= 60 && it.short_term_trend === "Bullish" && it.volume_confirmed;
    }
    return true;
  });

  const actionTone = (tag: string) => {
    if (tag.startsWith("BUY")) return "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]";
    if (tag.startsWith("ACCUMULATE") || tag.startsWith("MOMENTUM")) {
      return "bg-[#EFF6FF] text-[#2563EB] border-[#BFDBFE]";
    }
    if (tag.startsWith("AVOID")) return "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]";
    return "bg-[#F1F5F9] text-[#64748B] border-[#E5EAF1]";
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">
            Buy Radar — &ldquo;What to Buy&rdquo; &amp; &ldquo;When to Buy&rdquo;
          </h1>
          <p className="text-[12px] text-[#64748B]">
            Combines Fundamental Quality Checks (ROE, ROCE, Growth, Debt, FCF, Valuation) with Live SMA Crossover (5/20 &amp; 50/200) + Volume Confirmation
          </p>
        </div>
      </div>

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="panel-card p-3.5 flex items-center justify-between">
          <div>
            <div className="text-[11px] font-medium text-[#64748B]">
              Point 2: &ldquo;What to Buy&rdquo; (Quality Score ≥ 60)
            </div>
            <div className="text-[20px] font-bold text-[#172B4D] tabular-nums mt-0.5">
              {qualityCount} / {items.length} stocks
            </div>
          </div>
          <ShieldCheck className="w-6 h-6 text-[#2563EB]" />
        </div>

        <div className="panel-card p-3.5 flex items-center justify-between">
          <div>
            <div className="text-[11px] font-medium text-[#64748B]">
              Point 1: &ldquo;When to Buy&rdquo; (5/20 SMA Bullish + Vol)
            </div>
            <div className="text-[20px] font-bold text-[#16A34A] tabular-nums mt-0.5">
              {timingCount} / {items.length} stocks
            </div>
          </div>
          <Clock className="w-6 h-6 text-[#16A34A]" />
        </div>

        <div className="panel-card p-3.5 flex items-center justify-between">
          <div>
            <div className="text-[11px] font-medium text-[#64748B]">
              High-Conviction Overlap (Quality + Timing)
            </div>
            <div className="text-[20px] font-bold text-[#172B4D] tabular-nums mt-0.5">
              {bothCount} stocks
            </div>
          </div>
          <CheckCircle2 className="w-6 h-6 text-[#16A34A]" />
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded text-[12px]">
          {[
            { k: "ALL", label: `All Ranked (${items.length})` },
            { k: "BOTH", label: `What + When Confirmed (${bothCount})` },
            { k: "QUALITY", label: `Fundamental Quality (${qualityCount})` },
            { k: "TIMING", label: `SMA + Volume Timing (${timingCount})` },
          ].map((tab) => (
            <button
              key={tab.k}
              type="button"
              onClick={() => setFilterMode(tab.k as typeof filterMode)}
              className={`px-3 py-1.5 rounded font-medium ${
                filterMode === tab.k
                  ? "bg-white text-[#2563EB] shadow-xs"
                  : "text-[#64748B] hover:text-[#172B4D]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="text-[11px] text-[#64748B] flex items-center gap-1">
          <TrendingUp className="w-3.5 h-3.5 text-[#2563EB]" />
          Click any stock for 5m / 15m / 1h / 1d SMA matrix &amp; 5-year financials
        </div>
      </div>

      {/* Ranked Table */}
      <div className="panel-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                <th className="py-2.5 px-3">Stock</th>
                <th className="py-2.5 px-3 text-right">Price</th>
                <th className="py-2.5 px-3 text-center">What to Buy (Fund.)</th>
                <th className="py-2.5 px-3 text-right">ROE / ROCE</th>
                <th className="py-2.5 px-3 text-right">D/E &amp; P/E</th>
                <th className="py-2.5 px-3 text-center">ST Trend (5/20 SMA)</th>
                <th className="py-2.5 px-3 text-center">LT Trend (50/200 SMA)</th>
                <th className="py-2.5 px-3 text-right">Volume Conf.</th>
                <th className="py-2.5 px-3 text-right">ML Signal</th>
                <th className="py-2.5 px-3 text-right">Combined Verdict</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
              {filtered.map((row) => {
                const pos = row.pct_change >= 0;
                const stDs = directionStyles(row.short_term_trend);
                const ltDs = directionStyles(row.long_term_trend);
                const mlDs = directionStyles(row.prediction_direction);
                return (
                  <tr
                    key={row.symbol}
                    onClick={() => navigate(`/stocks/${row.symbol}`)}
                    className="hover:bg-[#F7F9FC] cursor-pointer"
                  >
                    <td className="py-2.5 px-3">
                      <div className="font-semibold text-[#172B4D]">{row.symbol}</div>
                      <div className="text-[10px] text-[#64748B] truncate max-w-[140px]">
                        {row.sector}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="font-semibold text-[#172B4D]">{formatINR(row.last_price)}</div>
                      <div className={`text-[10px] font-medium ${pos ? "text-[#16A34A]" : "text-[#DC2626]"}`}>
                        {formatPct(row.pct_change)}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span
                        className={`inline-block px-2 py-0.5 rounded border text-[11px] font-semibold ${
                          row.quality_score >= 70
                            ? "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]"
                            : row.quality_score >= 48
                            ? "bg-[#EFF6FF] text-[#2563EB] border-[#BFDBFE]"
                            : "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]"
                        }`}
                      >
                        {row.quality_score}/100
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right text-[#172B4D]">
                      {row.roe_pct !== null ? `${row.roe_pct.toFixed(1)}%` : "—"} /{" "}
                      {row.roce_pct !== null ? `${row.roce_pct.toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-2.5 px-3 text-right text-[#64748B]">
                      {row.debt_to_equity !== null ? `${row.debt_to_equity.toFixed(2)}x` : "—"} ·{" "}
                      {row.trailing_pe !== null ? `${row.trailing_pe.toFixed(1)}` : "—"}
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${stDs.bg} ${stDs.text} ${stDs.border}`}>
                        {row.short_term_trend ?? "—"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${ltDs.bg} ${ltDs.text} ${ltDs.border}`}>
                        {row.long_term_trend ?? "—"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <span
                        className={`font-semibold ${
                          row.volume_confirmed ? "text-[#16A34A]" : "text-[#64748B]"
                        }`}
                      >
                        {row.volume_ratio !== null ? `${row.volume_ratio.toFixed(2)}x` : "—"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      {row.prediction_direction ? (
                        <span className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${mlDs.bg} ${mlDs.text} ${mlDs.border}`}>
                          {row.prediction_direction} {row.prediction_confidence}%
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <span className={`inline-block px-2 py-0.5 rounded border text-[10px] font-semibold ${actionTone(row.action_tag)}`}>
                        {row.action_tag}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
