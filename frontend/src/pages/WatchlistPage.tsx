import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Trash2 } from "lucide-react";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { StockRow, WatchlistData } from "../types/market";
import { directionStyles, formatINR, formatPct, formatVolume } from "../utils/format";

interface Props {
  profile: string;
}

export function WatchlistPage({ profile }: Props) {
  const navigate = useNavigate();
  const [watchlists, setWatchlists] = useState<WatchlistData[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [newListName, setNewListName] = useState("");
  const [addSymbolQuery, setAddSymbolQuery] = useState("");
  const [suggestions, setSuggestions] = useState<StockRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setError(null);
      setLoading(true);
      const res = await api.getWatchlists(profile);
      setWatchlists(res.watchlists);
      if (res.watchlists.length > 0) {
        setActiveId((prev) =>
          res.watchlists.some((w) => w.id === prev) ? prev : res.watchlists[0].id
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load watchlists");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [profile]);

  useEffect(() => {
    if (!addSymbolQuery.trim()) {
      setSuggestions([]);
      return;
    }
    const t = setTimeout(async () => {
      try {
        const res = await api.searchStocks(addSymbolQuery, 6);
        setSuggestions(res.results);
      } catch {
        setSuggestions([]);
      }
    }, 150);
    return () => clearTimeout(t);
  }, [addSymbolQuery]);

  const activeList = watchlists.find((w) => w.id === activeId) ?? watchlists[0];

  const handleCreateList = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newListName.trim()) return;
    const created = await api.createWatchlist(newListName.trim(), profile);
    setNewListName("");
    await load();
    setActiveId(created.id);
  };

  const handleAddSymbol = async (sym: string) => {
    if (!activeList) return;
    await api.addWatchlistItem(activeList.id, sym);
    setAddSymbolQuery("");
    setSuggestions([]);
    await load();
  };

  const handleRemoveSymbol = async (sym: string) => {
    if (!activeList) return;
    await api.removeWatchlistItem(activeList.id, sym);
    await load();
  };

  if (loading && watchlists.length === 0) return <CardSkeleton rows={6} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">Personal Watchlists</h1>
          <p className="text-[12px] text-[#64748B]">
            Persisted across sessions in database for workspace <strong className="text-[#172B4D]">{profile}</strong>
          </p>
        </div>

        <form onSubmit={handleCreateList} className="flex items-center gap-2">
          <input
            type="text"
            value={newListName}
            onChange={(e) => setNewListName(e.target.value)}
            placeholder="New watchlist name..."
            className="h-9 px-3 rounded border border-[#E5EAF1] bg-white text-[12px]"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 h-9 px-3 rounded bg-[#2563EB] text-white text-[12px] font-semibold hover:bg-[#1D4ED8]"
          >
            <Plus className="w-3.5 h-3.5" /> Create List
          </button>
        </form>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* Watchlist Tabs + Quick Add Symbol */}
      <div className="panel-card p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {watchlists.map((wl) => (
            <button
              key={wl.id}
              type="button"
              onClick={() => setActiveId(wl.id)}
              className={`px-3 py-1.5 rounded border text-[12px] font-semibold ${
                activeList?.id === wl.id
                  ? "bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]"
                  : "bg-white border-[#E5EAF1] text-[#64748B] hover:text-[#172B4D]"
              }`}
            >
              {wl.name} ({wl.items.length})
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-72">
          <input
            type="text"
            value={addSymbolQuery}
            onChange={(e) => setAddSymbolQuery(e.target.value)}
            placeholder="Add NSE stock (e.g. TATASTEEL)..."
            className="w-full h-9 px-3 rounded border border-[#E5EAF1] bg-[#F7F9FC] text-[12px]"
          />
          {suggestions.length > 0 && (
            <div className="absolute left-0 right-0 mt-1 bg-white border border-[#E5EAF1] rounded shadow-lg z-30 divide-y divide-[#F1F5F9]">
              {suggestions.map((s) => (
                <button
                  key={s.symbol}
                  type="button"
                  onClick={() => handleAddSymbol(s.symbol)}
                  className="w-full px-3 py-2 text-left hover:bg-[#F7F9FC] flex items-center justify-between text-[12px]"
                >
                  <span>
                    <strong className="text-[#172B4D]">{s.symbol}</strong>{" "}
                    <span className="text-[#64748B] text-[11px]">{s.company_name}</span>
                  </span>
                  <span className="text-[#2563EB] text-[11px] font-semibold">+ Add</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Watchlist Table */}
      <div className="panel-card overflow-hidden">
        {!activeList || activeList.items.length === 0 ? (
          <div className="p-8 text-center text-[13px] text-[#64748B]">
            This watchlist is empty. Use the search box above to add NIFTY 500 equities.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                  <th className="py-2.5 px-4">Symbol</th>
                  <th className="py-2.5 px-4">Sector</th>
                  <th className="py-2.5 px-4 text-right">Latest Price</th>
                  <th className="py-2.5 px-4 text-right">Daily Change %</th>
                  <th className="py-2.5 px-4 text-right">Volume</th>
                  <th className="py-2.5 px-4 text-right">ML Prediction</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                {activeList.items.map((item) => {
                  const pos = (item.pct_change || 0) >= 0;
                  const ds = directionStyles(item.prediction_direction);
                  return (
                    <tr
                      key={item.symbol}
                      onClick={() => navigate(`/stocks/${item.symbol}`)}
                      className="hover:bg-[#F7F9FC] cursor-pointer"
                    >
                      <td className="py-2.5 px-4">
                        <div className="font-semibold text-[#172B4D]">{item.symbol}</div>
                        <div className="text-[10px] text-[#64748B] truncate max-w-[200px]">
                          {item.company_name}
                        </div>
                      </td>
                      <td className="py-2.5 px-4 text-[#64748B]">{item.sector}</td>
                      <td className="py-2.5 px-4 text-right font-semibold text-[#172B4D]">
                        {formatINR(item.last_price)}
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded text-[11px] font-semibold ${
                            pos ? "bg-[#F0FDF4] text-[#16A34A]" : "bg-[#FEF2F2] text-[#DC2626]"
                          }`}
                        >
                          {formatPct(item.pct_change)}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 text-right text-[#64748B]">
                        {formatVolume(item.volume)}
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        {item.prediction_direction ? (
                          <span
                            className={`inline-block px-2 py-0.5 rounded border text-[11px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
                          >
                            {item.prediction_direction} ({item.prediction_confidence}%)
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td
                        className="py-2.5 px-4 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          onClick={() => handleRemoveSymbol(item.symbol)}
                          className="p-1.5 rounded text-[#64748B] hover:text-[#DC2626] hover:bg-[#FEF2F2]"
                          title="Remove from watchlist"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
