import { useEffect, useRef, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bookmark,
  ChevronDown,
  Compass,
  Filter,
  LayoutDashboard,
  Menu,
  Radar,
  Search,
  TrendingUp,
  User,
  X,
} from "lucide-react";
import { api } from "../services/api";
import type { HealthResponse, StockRow } from "../types/market";
import { formatINR, formatPct } from "../utils/format";

interface TopNavProps {
  profile: string;
  onProfileChange: (p: string) => void;
  health: HealthResponse | null;
}

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/buy-radar", label: "Buy Radar", icon: Radar },
  { to: "/market", label: "Market", icon: Compass },
  { to: "/stocks", label: "Explorer", icon: BarChart3 },
  { to: "/predictions", label: "Predictions", icon: TrendingUp },
  { to: "/screener", label: "Screener", icon: Filter },
  { to: "/watchlist", label: "Watchlist", icon: Bookmark },
];

export function TopNav({ profile, onProfileChange, health }: TopNavProps) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<StockRow[]>([]);
  const [searching, setSearching] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (e.key === "Escape") {
        setDropdownOpen(false);
        setProfileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  useEffect(() => {
    if (!dropdownOpen) return;
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await api.searchStocks(query, 10);
        setResults(res.results);
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query, dropdownOpen]);

  const handleSelectStock = (symbol: string) => {
    setDropdownOpen(false);
    setQuery("");
    navigate(`/stocks/${symbol}`);
  };

  return (
    <header className="sticky top-0 z-40 bg-white border-b border-[#E5EAF1]">
      <div className="max-w-[1440px] mx-auto px-4 lg:px-6 h-14 flex items-center justify-between gap-3">
        {/* Brand + Nav */}
        <div className="flex items-center gap-6">
          <NavLink to="/" className="flex items-center gap-2 shrink-0">
            <div className="w-7 h-7 rounded bg-[#2563EB] flex items-center justify-center text-white">
              <Activity className="w-4 h-4" />
            </div>
            <div className="leading-tight">
              <span className="text-[15px] font-bold tracking-tight text-[#172B4D]">
                NiftySight
              </span>
              <span className="hidden xl:inline-block ml-1.5 text-[10px] font-semibold uppercase tracking-wider px-1.5 py-0.5 rounded bg-[#F1F5F9] text-[#64748B]">
                NSE/BSE
              </span>
            </div>
          </NavLink>

          <nav className="hidden lg:flex items-center gap-0.5 shrink-0">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-1.5 px-2.5 py-1.5 rounded text-[12px] xl:text-[13px] font-medium whitespace-nowrap transition-colors ${
                    isActive
                      ? "bg-[#EFF6FF] text-[#2563EB]"
                      : "text-[#64748B] hover:text-[#172B4D] hover:bg-[#F1F5F9]"
                  }`
                }
              >
                <Icon className="w-3.5 h-3.5 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        {/* Search + Profile */}
        <div className="flex items-center gap-2 flex-1 lg:flex-initial justify-end min-w-0">
          <div ref={searchRef} className="relative w-full max-w-[260px] lg:w-52 xl:w-64">
            <div className="flex items-center bg-[#F7F9FC] border border-[#E5EAF1] focus-within:border-[#2563EB] focus-within:bg-white rounded px-2.5 h-9 transition-colors">
              <Search className="w-3.5 h-3.5 text-[#64748B] shrink-0" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onFocus={() => setDropdownOpen(true)}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setDropdownOpen(true);
                }}
                placeholder="Search NIFTY 500 (RELIANCE, TCS, IT...)"
                className="w-full bg-transparent text-[13px] text-[#172B4D] placeholder:text-[#94A3B8] px-2 focus:outline-none"
              />
              {query ? (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  className="text-[#64748B] hover:text-[#172B4D]"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              ) : (
                <kbd className="hidden sm:inline-block text-[10px] text-[#94A3B8] border border-[#E5EAF1] rounded px-1 bg-white">
                  /
                </kbd>
              )}
            </div>

            {dropdownOpen && (
              <div className="absolute right-0 left-0 mt-1.5 bg-white border border-[#E5EAF1] rounded-md shadow-lg overflow-hidden z-50">
                <div className="px-3 py-1.5 bg-[#F1F5F9] border-b border-[#E5EAF1] flex items-center justify-between text-[11px] font-medium text-[#64748B]">
                  <span>{query ? "Matching NIFTY 500 Equities" : "Popular NSE Bellwethers"}</span>
                  {searching && <span>Searching...</span>}
                </div>
                <div className="max-h-72 overflow-y-auto divide-y divide-[#F1F5F9]">
                  {results.length === 0 && !searching ? (
                    <div className="px-3 py-4 text-center text-[12px] text-[#64748B]">
                      No matching NSE equities found for "{query}".
                    </div>
                  ) : (
                    results.map((item) => (
                      <button
                        key={item.symbol}
                        type="button"
                        onClick={() => handleSelectStock(item.symbol)}
                        className="w-full px-3 py-2 text-left hover:bg-[#F7F9FC] flex items-center justify-between gap-2 transition-colors"
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="text-[13px] font-semibold text-[#172B4D]">
                              {item.symbol}
                            </span>
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#F1F5F9] text-[#64748B] truncate">
                              {item.sector}
                            </span>
                          </div>
                          <div className="text-[11px] text-[#64748B] truncate">
                            {item.company_name}
                          </div>
                        </div>
                        <div className="text-right shrink-0 tabular-nums">
                          <div className="text-[12px] font-semibold text-[#172B4D]">
                            {item.last_price ? formatINR(item.last_price) : "View"}
                          </div>
                          {item.pct_change !== null && (
                            <div
                              className={`text-[11px] font-medium ${
                                (item.pct_change || 0) >= 0 ? "text-[#16A34A]" : "text-[#DC2626]"
                              }`}
                            >
                              {formatPct(item.pct_change)}
                            </div>
                          )}
                        </div>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Profile & Data Feed Popover */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setProfileMenuOpen((v) => !v)}
              className="flex items-center gap-1.5 h-9 px-2.5 rounded border border-[#E5EAF1] bg-white hover:bg-[#F7F9FC] text-[12px] font-medium text-[#172B4D]"
            >
              <div className="w-5 h-5 rounded-full bg-[#EFF6FF] text-[#2563EB] flex items-center justify-center">
                <User className="w-3 h-3" />
              </div>
              <span className="hidden sm:inline capitalize">{profile}</span>
              <ChevronDown className="w-3.5 h-3.5 text-[#64748B]" />
            </button>

            {profileMenuOpen && (
              <div className="absolute right-0 mt-1.5 w-64 bg-white border border-[#E5EAF1] rounded-md shadow-lg p-3 z-50 text-[12px]">
                <div className="font-semibold text-[#172B4D] mb-1">Analyst Workspace</div>
                <div className="text-[11px] text-[#64748B] mb-2">
                  Switch active watchlist workspace profile
                </div>
                <div className="grid grid-cols-2 gap-1.5 mb-3">
                  {["default", "swing_desk"].map((p) => (
                    <button
                      key={p}
                      type="button"
                      onClick={() => {
                        onProfileChange(p);
                        setProfileMenuOpen(false);
                      }}
                      className={`px-2 py-1.5 rounded border text-[11px] font-medium ${
                        profile === p
                          ? "bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]"
                          : "bg-[#F7F9FC] border-[#E5EAF1] text-[#64748B]"
                      }`}
                    >
                      {p === "default" ? "Core Desk" : "Swing Desk"}
                    </button>
                  ))}
                </div>
                {health && (
                  <div className="border-t border-[#E5EAF1] pt-2.5 space-y-1 text-[11px] text-[#64748B]">
                    <div className="flex justify-between">
                      <span>Data Provider</span>
                      <span className="font-medium text-[#172B4D]">
                        {health.data_provider.active_provider}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span>Feed Mode</span>
                      <span className="font-medium text-[#2563EB]">
                        {health.data_provider.freshness_mode}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span>Database</span>
                      <span className="font-medium text-[#172B4D]">{health.database_backend}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>NIFTY 500 Indexed</span>
                      <span className="font-medium text-[#172B4D]">{health.stocks_indexed}</span>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="lg:hidden p-2 rounded border border-[#E5EAF1] text-[#172B4D]"
            aria-label="Toggle menu"
          >
            {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden border-t border-[#E5EAF1] bg-white px-4 py-2 grid grid-cols-2 gap-1.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2 px-3 py-2 rounded text-[13px] font-medium ${
                  isActive ? "bg-[#EFF6FF] text-[#2563EB]" : "text-[#64748B] hover:bg-[#F7F9FC]"
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
      )}
    </header>
  );
}
