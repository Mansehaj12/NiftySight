import type {
  BuyRadarItem,
  HealthResponse,
  MarketOverviewResponse,
  StockAnalysisResponse,
  StockPrediction,
  StockRow,
  StockStrategyResponse,
  Timeframe,
  TimeframeModelEvaluation,
  WatchlistData,
} from "../types/market";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) message = String(body.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthResponse>("/api/health"),

  getMarketOverview: (niftyTimeframe: Timeframe = "1d") =>
    request<MarketOverviewResponse>(`/api/market/overview?nifty_timeframe=${niftyTimeframe}`),

  refreshMarket: () => request<{ status: string }>("/api/market/refresh", { method: "POST" }),

  pollLiveTicks: (symbols?: string[]) => {
    const q = symbols && symbols.length > 0 ? `?symbols=${encodeURIComponent(symbols.join(","))}` : "";
    return request<{ status: string; updated_at: string; indices_ticked: number; stocks_ticked: number }>(
      `/api/market/ticks${q}`
    );
  },

  searchStocks: (q: string, limit = 15) =>
    request<{ count: number; results: StockRow[] }>(
      `/api/stocks/search?q=${encodeURIComponent(q)}&limit=${limit}`
    ),

  getDirectory: (params: {
    page?: number;
    page_size?: number;
    sector?: string;
    index_filter?: string;
    q?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params.page) sp.set("page", String(params.page));
    if (params.page_size) sp.set("page_size", String(params.page_size));
    if (params.sector && params.sector !== "ALL") sp.set("sector", params.sector);
    if (params.index_filter && params.index_filter !== "ALL") sp.set("index_filter", params.index_filter);
    if (params.q) sp.set("q", params.q);
    return request<{
      total: number;
      page: number;
      page_size: number;
      sectors: string[];
      items: StockRow[];
    }>(`/api/stocks/directory?${sp.toString()}`);
  },

  getStockAnalysis: (symbol: string, timeframe: Timeframe = "1d") =>
    request<StockAnalysisResponse>(`/api/stocks/${encodeURIComponent(symbol)}?timeframe=${timeframe}`),

  getStockStrategy: (symbol: string) =>
    request<StockStrategyResponse>(`/api/stocks/${encodeURIComponent(symbol)}/strategy`),

  getBuyRadar: (limit = 18) =>
    request<{ count: number; items: BuyRadarItem[] }>(`/api/strategy/buy-radar?limit=${limit}`),

  getStockPrediction: (symbol: string, timeframe: Timeframe = "5m") =>
    request<StockPrediction>(`/api/predictions/${encodeURIComponent(symbol)}?timeframe=${timeframe}`),

  getPredictionPerformance: () =>
    request<{ timeframes: Timeframe[]; models: Record<Timeframe, TimeframeModelEvaluation> }>(
      "/api/predictions/performance/summary"
    ),

  getPredictionSignals: (direction?: string, limit = 40) => {
    const sp = new URLSearchParams({ limit: String(limit) });
    if (direction && direction !== "ALL") sp.set("direction", direction);
    return request<{ count: number; signals: StockRow[] }>(`/api/predictions/signals?${sp.toString()}`);
  },

  getScreener: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== "ALL") sp.set(k, String(v));
    });
    return request<{ total: number; sectors: string[]; results: StockRow[] }>(
      `/api/screener?${sp.toString()}`
    );
  },

  getWatchlists: (profileName = "default") =>
    request<{ watchlists: WatchlistData[] }>(`/api/watchlists?profile_name=${encodeURIComponent(profileName)}`),

  createWatchlist: (name: string, profileName = "default") =>
    request<WatchlistData>("/api/watchlists", {
      method: "POST",
      body: JSON.stringify({ name, profile_name: profileName }),
    }),

  addWatchlistItem: (watchlistId: number, symbol: string) =>
    request<{ status: string }>(`/api/watchlists/${watchlistId}/items`, {
      method: "POST",
      body: JSON.stringify({ symbol }),
    }),

  removeWatchlistItem: (watchlistId: number, symbol: string) =>
    request<{ status: string }>(`/api/watchlists/${watchlistId}/items/${encodeURIComponent(symbol)}`, {
      method: "DELETE",
    }),
};
