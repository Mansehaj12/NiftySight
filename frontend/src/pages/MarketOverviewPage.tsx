import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { MarketOverviewResponse } from "../types/market";
import { formatNumber, formatPct } from "../utils/format";

export function MarketOverviewPage() {
  const [data, setData] = useState<MarketOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setError(null);
      setLoading(true);
      const res = await api.getMarketOverview("1d");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load market overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading && !data) return <CardSkeleton rows={10} />;
  if (error && !data) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">Market Overview &amp; Sector Breadth</h1>
          <p className="text-[12px] text-[#64748B]">
            Cross-index momentum, NSE sectoral rotation, and constituent advance/decline distribution
          </p>
        </div>
        <FreshnessBadge mode={data.data_freshness.mode} marketStatus={data.market_status} />
      </div>

      {/* Benchmark + Sector Indices Table */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-6 panel-card p-4">
          <h2 className="text-[13px] font-semibold text-[#172B4D] mb-3">
            Sectoral Index Return Comparison (%)
          </h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data.sector_heatmap}
                layout="vertical"
                margin={{ top: 4, right: 24, left: 30, bottom: 4 }}
              >
                <CartesianGrid stroke="#F1F5F9" horizontal={false} />
                <XAxis
                  type="number"
                  tick={{ fontSize: 11, fill: "#64748B" }}
                  tickFormatter={(v) => `${v}%`}
                />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={130}
                  tick={{ fontSize: 11, fill: "#172B4D" }}
                />
                <Tooltip
                  formatter={(v: number) => [`${v.toFixed(2)}%`, "Change"]}
                  contentStyle={{ borderColor: "#E5EAF1", fontSize: "12px", borderRadius: "6px" }}
                />
                <Bar dataKey="pct_change" radius={[0, 3, 3, 0]}>
                  {data.sector_heatmap.map((entry) => (
                    <Cell
                      key={entry.symbol}
                      fill={entry.pct_change >= 0 ? "#16A34A" : "#DC2626"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-6 panel-card overflow-hidden">
          <div className="px-4 py-3 border-b border-[#E5EAF1]">
            <h2 className="text-[13px] font-semibold text-[#172B4D]">
              NSE Sectoral Indices Snapshot
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                  <th className="py-2 px-3">Index</th>
                  <th className="py-2 px-3 text-right">Last Value</th>
                  <th className="py-2 px-3 text-right">Prev Close</th>
                  <th className="py-2 px-3 text-right">Change</th>
                  <th className="py-2 px-3 text-right">% Move</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                {data.sector_heatmap.map((s) => {
                  const pos = s.pct_change >= 0;
                  return (
                    <tr key={s.symbol} className="hover:bg-[#F7F9FC]">
                      <td className="py-2 px-3 font-medium text-[#172B4D]">{s.name}</td>
                      <td className="py-2 px-3 text-right font-semibold text-[#172B4D]">
                        {formatNumber(s.last_price)}
                      </td>
                      <td className="py-2 px-3 text-right text-[#64748B]">
                        {formatNumber(s.prev_close)}
                      </td>
                      <td
                        className={`py-2 px-3 text-right font-medium ${
                          pos ? "text-[#16A34A]" : "text-[#DC2626]"
                        }`}
                      >
                        {s.change >= 0 ? "+" : ""}
                        {formatNumber(s.change)}
                      </td>
                      <td className="py-2 px-3 text-right">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded text-[11px] font-semibold ${
                            pos ? "bg-[#F0FDF4] text-[#16A34A]" : "bg-[#FEF2F2] text-[#DC2626]"
                          }`}
                        >
                          {formatPct(s.pct_change)}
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

      {/* Constituent Sector Breakdown */}
      <div className="panel-card overflow-hidden">
        <div className="px-4 py-3 border-b border-[#E5EAF1] flex items-center justify-between">
          <div>
            <h2 className="text-[13px] font-semibold text-[#172B4D]">
              Constituent Sector Breadth
            </h2>
            <p className="text-[11px] text-[#64748B]">
              Equal-weighted average return and advancing vs declining counts across tracked stocks
            </p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                <th className="py-2 px-4">Sector</th>
                <th className="py-2 px-4 text-right">Tracked</th>
                <th className="py-2 px-4 text-right">Advancers</th>
                <th className="py-2 px-4 text-right">Decliners</th>
                <th className="py-2 px-4 text-right">Avg % Change</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
              {data.constituent_sectors.map((cs) => {
                const pos = cs.avg_pct_change >= 0;
                return (
                  <tr key={cs.sector} className="hover:bg-[#F7F9FC]">
                    <td className="py-2 px-4 font-medium text-[#172B4D]">{cs.sector}</td>
                    <td className="py-2 px-4 text-right text-[#64748B]">{cs.count}</td>
                    <td className="py-2 px-4 text-right text-[#16A34A] font-medium">
                      {cs.advancers}
                    </td>
                    <td className="py-2 px-4 text-right text-[#DC2626] font-medium">
                      {cs.decliners}
                    </td>
                    <td className="py-2 px-4 text-right">
                      <span
                        className={`font-semibold ${
                          pos ? "text-[#16A34A]" : "text-[#DC2626]"
                        }`}
                      >
                        {formatPct(cs.avg_pct_change)}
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
