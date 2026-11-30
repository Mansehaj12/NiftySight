import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { StockRow } from "../types/market";
import { directionStyles, formatINR, formatMarketCap, formatPct } from "../utils/format";

export function StockExplorerPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<StockRow[]>([]);
  const [sectors, setSectors] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [sector, setSector] = useState("ALL");
  const [indexFilter, setIndexFilter] = useState("ALL");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const pageSize = 40;

  useEffect(() => {
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getDirectory({
          page,
          page_size: pageSize,
          sector,
          index_filter: indexFilter,
          q: query,
        });
        setItems(res.items);
        setTotal(res.total);
        if (res.sectors.length > 0) setSectors(res.sectors);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load NIFTY 500 directory");
      } finally {
        setLoading(false);
      }
    }, 180);
    return () => clearTimeout(timer);
  }, [page, sector, indexFilter, query]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">NIFTY 500 Stock Explorer</h1>
          <p className="text-[12px] text-[#64748B]">
            Browse all {total} indexed NSE NIFTY 500 equities. Select any stock for live candlestick charts and ML forecasts.
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="panel-card p-3 flex flex-wrap items-center gap-3">
        <div className="flex items-center bg-[#F7F9FC] border border-[#E5EAF1] rounded px-2.5 h-9 flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-[#64748B]" />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
            placeholder="Filter by NSE symbol, company name or sector..."
            className="w-full bg-transparent px-2 text-[13px] focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded text-[12px]">
          {[
            { k: "ALL", label: "NIFTY 500" },
            { k: "NIFTY50", label: "NIFTY 50" },
            { k: "NIFTY_NEXT_50", label: "NIFTY Next 50" },
          ].map((tab) => (
            <button
              key={tab.k}
              type="button"
              onClick={() => {
                setIndexFilter(tab.k);
                setPage(1);
              }}
              className={`px-2.5 py-1 rounded font-medium ${
                indexFilter === tab.k
                  ? "bg-white text-[#2563EB] shadow-xs"
                  : "text-[#64748B] hover:text-[#172B4D]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <select
          value={sector}
          onChange={(e) => {
            setSector(e.target.value);
            setPage(1);
          }}
          className="h-9 px-2.5 rounded border border-[#E5EAF1] bg-white text-[12px] text-[#172B4D]"
        >
          <option value="ALL">All Sectors</option>
          {sectors.map((sec) => (
            <option key={sec} value={sec}>
              {sec}
            </option>
          ))}
        </select>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <CardSkeleton rows={8} />
      ) : (
        <div className="panel-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                  <th className="py-2.5 px-4">NSE Symbol</th>
                  <th className="py-2.5 px-4">Company Name</th>
                  <th className="py-2.5 px-4">Sector</th>
                  <th className="py-2.5 px-4">Cap Tier</th>
                  <th className="py-2.5 px-4 text-right">Est. Market Cap</th>
                  <th className="py-2.5 px-4 text-right">Latest Price</th>
                  <th className="py-2.5 px-4 text-right">Change %</th>
                  <th className="py-2.5 px-4 text-right">ML Signal</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] text-[12px]">
                {items.map((st) => {
                  const pos = (st.pct_change || 0) >= 0;
                  const ds = directionStyles(st.prediction_direction);
                  return (
                    <tr
                      key={st.symbol}
                      onClick={() => navigate(`/stocks/${st.symbol}`)}
                      className="hover:bg-[#F7F9FC] cursor-pointer transition-colors"
                    >
                      <td className="py-2.5 px-4">
                        <span className="font-semibold text-[#172B4D]">{st.symbol}</span>
                        {st.is_nifty50 && (
                          <span className="ml-1.5 text-[9px] font-semibold px-1 py-0.5 rounded bg-[#EFF6FF] text-[#2563EB]">
                            N50
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-4 text-[#172B4D] max-w-[240px] truncate">
                        {st.company_name}
                      </td>
                      <td className="py-2.5 px-4 text-[#64748B]">{st.sector}</td>
                      <td className="py-2.5 px-4 text-[#64748B]">{st.cap_tier}</td>
                      <td className="py-2.5 px-4 text-right text-[#64748B] tabular-nums">
                        {formatMarketCap(st.market_cap_cr)}
                      </td>
                      <td className="py-2.5 px-4 text-right font-semibold text-[#172B4D] tabular-nums">
                        {st.last_price ? formatINR(st.last_price) : "On Demand"}
                      </td>
                      <td className="py-2.5 px-4 text-right tabular-nums">
                        {st.pct_change !== null ? (
                          <span
                            className={`font-semibold ${
                              pos ? "text-[#16A34A]" : "text-[#DC2626]"
                            }`}
                          >
                            {formatPct(st.pct_change)}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        {st.prediction_direction ? (
                          <span
                            className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
                          >
                            {st.prediction_direction}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#2563EB]">
                          Analyze <ArrowRight className="w-3 h-3" />
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="px-4 py-3 border-t border-[#E5EAF1] bg-[#F7F9FC] flex items-center justify-between text-[12px] text-[#64748B]">
            <span>
              Page <strong className="text-[#172B4D]">{page}</strong> of{" "}
              <strong className="text-[#172B4D]">{totalPages}</strong> ({total} equities)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E5EAF1] bg-white disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Prev
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E5EAF1] bg-white disabled:opacity-40"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
