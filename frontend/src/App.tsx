import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { TopNav } from "./components/TopNav";
import { BuyRadarPage } from "./pages/BuyRadarPage";
import { DashboardPage } from "./pages/DashboardPage";
import { MarketOverviewPage } from "./pages/MarketOverviewPage";
import { PredictionsPage } from "./pages/PredictionsPage";
import { ScreenerPage } from "./pages/ScreenerPage";
import { StockAnalysisPage } from "./pages/StockAnalysisPage";
import { StockExplorerPage } from "./pages/StockExplorerPage";
import { WatchlistPage } from "./pages/WatchlistPage";
import { api } from "./services/api";
import type { HealthResponse } from "./types/market";

export function App() {
  const [profile, setProfile] = useState<string>(
    () => localStorage.getItem("niftysight_profile") || "default"
  );
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    localStorage.setItem("niftysight_profile", profile);
  }, [profile]);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {});
  }, []);

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col bg-[#F7F9FC] text-[#172B4D]">
        <TopNav profile={profile} onProfileChange={setProfile} health={health} />

        <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 lg:px-6 py-5">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/buy-radar" element={<BuyRadarPage />} />
            <Route path="/market" element={<MarketOverviewPage />} />
            <Route path="/stocks" element={<StockExplorerPage />} />
            <Route path="/stocks/:symbol" element={<StockAnalysisPage profile={profile} />} />
            <Route path="/predictions" element={<PredictionsPage />} />
            <Route path="/screener" element={<ScreenerPage />} />
            <Route path="/watchlist" element={<WatchlistPage profile={profile} />} />
          </Routes>
        </main>

        <footer className="border-t border-[#E5EAF1] bg-white mt-8">
          <div className="max-w-[1440px] mx-auto px-4 lg:px-6 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] text-[#64748B]">
            <span>
              <strong className="text-[#172B4D]">NiftySight</strong> · Built by{" "}
              <strong className="text-[#172B4D]">Mansehaj Preet Singh</strong> · Indian Equities Intelligence &amp; Probabilistic ML Analytics
            </span>
            <span>
              Predictions are statistical estimates based on historical market data and are not investment advice.
            </span>
          </div>
        </footer>
      </div>
    </BrowserRouter>
  );
}

export default App;
