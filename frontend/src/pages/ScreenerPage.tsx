import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowDown, ArrowUp, RotateCcw } from "lucide-react";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { StockRow } from "../types/market";
import {
  directionStyles,
  formatINR,
  formatMarketCap,
  formatPct,
  formatVolume,
} from "../utils/format";

const PRESETS = [
  { key: "", label: "All Tracked" },
  { key: "quality_fundamentals", label: "Quality Fundamentals (What to Buy)" },
  { key: "sma_5_20_bullish", label: "5 & 20 SMA Bullish + Vol" },
  { key: "sma_50_200_golden", label: "50 & 200 SMA Bullish + Vol" },
  { key: "volume_breakout", label: "Volume Surge (≥1.25x)" },
  { key: "top_gainers", label: "Top Gainers" },
  { key: "top_losers", label: "Top Losers" },
  { key: "high_volume", label: "High Volume Stocks" },
  { key: "rsi_oversold", label: "RSI Oversold (≤35)" },
  { key: "rsi_overbought", label: "RSI Overbought (≥65)" },
  { key: "bullish_momentum", label: "Bullish Momentum" },
  { key: "bearish_momentum", label: "Bearish Momentum" },
];

export function ScreenerPage() {
  const navigate = useNavigate();
  const [preset, setPreset] = useState("");
  const [sector, setSector] = useState("ALL");
  const [direction, setDirection] = useState("ALL");
  const [maCrossover, setMaCrossover] = useState("ALL");
  const [minRsi, setMinRsi] = useState("");
  const [maxRsi, setMaxRsi] = useState("");
  const [minPct, setMinPct] = useState("");
  const [maxPct, setMaxPct] = useState("");
  const [minVol, setMinVol] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [minRoe, setMinRoe] = useState("");
  const [maxDe, setMaxDe] = useState("");
  const [positiveFcf, setPositiveFcf] = useState(false);
  const [sortBy, setSortBy] = useState("pct_change");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const [results, setResults] = useState<StockRow[]>([]);
  const [sectors, setSectors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getScreener({
          preset: preset || undefined,
          sector,
          direction,
          ma_crossover: maCrossover !== "ALL" ? maCrossover : undefined,
          min_rsi: minRsi ? Number(minRsi) : undefined,
          max_rsi: maxRsi ? Number(maxRsi) : undefined,
          min_pct_change: minPct ? Number(minPct) : undefined,
          max_pct_change: maxPct ? Number(maxPct) : undefined,
          min_volume: minVol ? Number(minVol) : undefined,
          min_price: minPrice ? Number(minPrice) : undefined,
          max_price: maxPrice ? Number(maxPrice) : undefined,
          min_roe: minRoe ? Number(minRoe) : undefined,
          max_de: maxDe ? Number(maxDe) : undefined,
          positive_fcf: positiveFcf ? "true" : undefined,
          sort_by: sortBy,
          sort_dir: sortDir,
        });
        setResults(res.results);
        if (res.sectors.length > 0) setSectors(res.sectors);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to run screener");
      } finally {
        setLoading(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [
    preset,
    sector,
    direction,
    maCrossover,
    minRsi,
    maxRsi,
    minPct,
    maxPct,
    minVol,
    minPrice,
    maxPrice,
    minRoe,
    maxDe,
    positiveFcf,
    sortBy,
    sortDir,
  ]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortDir("desc");
    }
  };

  const resetFilters = () => {
    setPreset("");
    setSector("ALL");
    setDirection("ALL");
    setMaCrossover("ALL");
    setMinRsi("");
    setMaxRsi("");
    setMinPct("");
    setMaxPct("");
    setMinVol("");
    setMinPrice("");
    setMaxPrice("");
    setMinRoe("");
    setMaxDe("");
    setPositiveFcf(false);
    setSortBy("pct_change");
    setSortDir("desc");
  };

  const SortIcon = ({ col }: { col: string }) => {
    if (sortBy !== col) return null;
    return sortDir === "desc" ? (
      <ArrowDown className="w-3 h-3 inline ml-0.5" />
    ) : (
      <ArrowUp className="w-3 h-3 inline ml-0.5" />
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">Stock Screener</h1>
          <p className="text-[12px] text-[#64748B]">
            Screen NSE equities by technical momentum, RSI extremes, moving-average crossovers, volume &amp; ML bias
          </p>
        </div>
        <button
          type="button"
          onClick={resetFilters}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[#E5EAF1] bg-white hover:bg-[#F7F9FC] text-[12px] font-medium text-[#172B4D] self-start"
        >
          <RotateCcw className="w-3.5 h-3.5" /> Reset Filters
        </button>
      </div>

      {/* Predefined Presets */}
      <div className="flex flex-wrap gap-1.5">
        {PRESETS.map((p) => (
          <button
            key={p.key}
            type="button"
            onClick={() => setPreset(p.key)}
            className={`px-3 py-1.5 rounded border text-[12px] font-medium transition-colors ${
              preset === p.key
                ? "bg-[#2563EB] border-[#2563EB] text-white"
                : "bg-white border-[#E5EAF1] text-[#64748B] hover:text-[#172B4D]"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {/* Multi-Attribute Filters */}
      <div className="panel-card p-3.5 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-[12px]">
        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">Sector</label>
          <select
            value={sector}
            onChange={(e) => setSector(e.target.value)}
            className="w-full h-8 px-2 rounded border border-[#E5EAF1] bg-white text-[#172B4D]"
          >
            <option value="ALL">All Sectors</option>
            {sectors.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">ML Direction</label>
          <select
            value={direction}
            onChange={(e) => setDirection(e.target.value)}
            className="w-full h-8 px-2 rounded border border-[#E5EAF1] bg-white text-[#172B4D]"
          >
            <option value="ALL">All Signals</option>
            <option value="Bullish">Bullish</option>
            <option value="Bearish">Bearish</option>
            <option value="Neutral">Neutral</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">MA Crossover</label>
          <select
            value={maCrossover}
            onChange={(e) => setMaCrossover(e.target.value)}
            className="w-full h-8 px-2 rounded border border-[#E5EAF1] bg-white text-[#172B4D]"
          >
            <option value="ALL">Any</option>
            <option value="sma_5_20_bull">Short-Term (5 &gt; 20 SMA)</option>
            <option value="sma_50_200_bull">Long-Term (50 &gt; 200 SMA)</option>
            <option value="above_sma20">Price &gt; SMA 20</option>
            <option value="golden_cross">SMA 20 &gt; SMA 50</option>
            <option value="below_sma50">Price &lt; SMA 50</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">RSI (Min / Max)</label>
          <div className="flex gap-1">
            <input
              type="number"
              placeholder="0"
              value={minRsi}
              onChange={(e) => setMinRsi(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
            <input
              type="number"
              placeholder="100"
              value={maxRsi}
              onChange={(e) => setMaxRsi(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
          </div>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">Change % (Min / Max)</label>
          <div className="flex gap-1">
            <input
              type="number"
              step="0.5"
              placeholder="-10"
              value={minPct}
              onChange={(e) => setMinPct(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
            <input
              type="number"
              step="0.5"
              placeholder="+10"
              value={maxPct}
              onChange={(e) => setMaxPct(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
          </div>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">Price ₹ (Min / Max)</label>
          <div className="flex gap-1">
            <input
              type="number"
              placeholder="Min"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
            <input
              type="number"
              placeholder="Max"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
          </div>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-[#64748B] mb-1">Min ROE % / Max D/E</label>
          <div className="flex gap-1">
            <input
              type="number"
              placeholder="ROE≥15"
              value={minRoe}
              onChange={(e) => setMinRoe(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
            <input
              type="number"
              step="0.1"
              placeholder="D/E≤1"
              value={maxDe}
              onChange={(e) => setMaxDe(e.target.value)}
              className="w-1/2 h-8 px-2 rounded border border-[#E5EAF1] bg-[#F7F9FC]"
            />
          </div>
        </div>

        <div className="flex items-end">
          <label className="flex items-center gap-2 h-8 px-2.5 rounded border border-[#E5EAF1] bg-[#F7F9FC] w-full cursor-pointer text-[11px] font-medium text-[#172B4D]">
            <input
              type="checkbox"
              checked={positiveFcf}
              onChange={(e) => setPositiveFcf(e.target.checked)}
              className="accent-[#2563EB]"
            />
            Positive FCF
          </label>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <CardSkeleton rows={8} />
      ) : results.length === 0 ? (
        <div className="panel-card p-8 text-center text-[13px] text-[#64748B]">
          No stocks matched the selected screening criteria. Try widening your filters.
        </div>
      ) : (
        <div className="panel-card overflow-hidden">
          <div className="px-4 py-2.5 border-b border-[#E5EAF1] bg-[#F7F9FC] text-[12px] text-[#64748B]">
            Showing <strong className="text-[#172B4D]">{results.length}</strong> matching NSE stocks
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                  <th className="py-2.5 px-3 cursor-pointer" onClick={() => toggleSort("symbol")}>
                    Symbol <SortIcon col="symbol" />
                  </th>
                  <th className="py-2.5 px-3">Sector</th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("last_price")}>
                    Price <SortIcon col="last_price" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("pct_change")}>
                    Change % <SortIcon col="pct_change" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("volume")}>
                    Volume <SortIcon col="volume" />
                  </th>
                  <th className="py-2.5 px-3 text-center">5/20 SMA</th>
                  <th className="py-2.5 px-3 text-center">50/200 SMA</th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("rsi_14")}>
                    RSI (14) <SortIcon col="rsi_14" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("roe_pct")}>
                    ROE % <SortIcon col="roe_pct" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("quality_score")}>
                    Fund. Score <SortIcon col="quality_score" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("market_cap_cr")}>
                    Market Cap <SortIcon col="market_cap_cr" />
                  </th>
                  <th className="py-2.5 px-3 text-right cursor-pointer" onClick={() => toggleSort("prediction_confidence")}>
                    ML Signal <SortIcon col="prediction_confidence" />
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                {results.map((r) => {
                  const pos = (r.pct_change || 0) >= 0;
                  const ds = directionStyles(r.prediction_direction);
                  return (
                    <tr
                      key={r.symbol}
                      onClick={() => navigate(`/stocks/${r.symbol}`)}
                      className="hover:bg-[#F7F9FC] cursor-pointer"
                    >
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-[#172B4D]">{r.symbol}</div>
                        <div className="text-[10px] text-[#64748B] truncate max-w-[160px]">
                          {r.company_name}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-[#64748B]">{r.sector}</td>
                      <td className="py-2.5 px-3 text-right font-semibold text-[#172B4D]">
                        {formatINR(r.last_price)}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded text-[11px] font-semibold ${
                            pos ? "bg-[#F0FDF4] text-[#16A34A]" : "bg-[#FEF2F2] text-[#DC2626]"
                          }`}
                        >
                          {formatPct(r.pct_change)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right text-[#64748B]">
                        {formatVolume(r.volume)}
                        {r.volume_ratio !== undefined && r.volume_ratio !== null && (
                          <div className={`text-[10px] font-medium ${r.volume_confirmed ? "text-[#16A34A]" : "text-[#94A3B8]"}`}>
                            {r.volume_ratio.toFixed(2)}x avg
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${
                            directionStyles(r.short_term_trend).bg
                          } ${directionStyles(r.short_term_trend).text} ${directionStyles(r.short_term_trend).border}`}
                        >
                          {r.short_term_trend ?? "—"}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${
                            directionStyles(r.long_term_trend).bg
                          } ${directionStyles(r.long_term_trend).text} ${directionStyles(r.long_term_trend).border}`}
                        >
                          {r.long_term_trend ?? "—"}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right font-medium text-[#172B4D]">
                        {r.rsi_14?.toFixed(1) ?? "—"}
                      </td>
                      <td className="py-2.5 px-3 text-right text-[#172B4D]">
                        {r.roe_pct !== null && r.roe_pct !== undefined ? `${r.roe_pct.toFixed(1)}%` : "—"}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {r.quality_score !== null && r.quality_score !== undefined ? (
                          <span
                            className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                              r.quality_score >= 60
                                ? "bg-[#F0FDF4] text-[#16A34A]"
                                : "bg-[#F1F5F9] text-[#64748B]"
                            }`}
                          >
                            {r.quality_score}/100
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right text-[#64748B]">
                        {formatMarketCap(r.market_cap_cr)}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {r.prediction_direction ? (
                          <span
                            className={`inline-block px-2 py-0.5 rounded border text-[11px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
                          >
                            {r.prediction_direction} · {r.prediction_confidence}%
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
