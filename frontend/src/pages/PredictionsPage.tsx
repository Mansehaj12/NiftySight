import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Cpu, ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CardSkeleton, ErrorBanner } from "../components/Skeletons";
import { api } from "../services/api";
import type { StockRow, Timeframe, TimeframeModelEvaluation } from "../types/market";
import { directionStyles, formatINR, formatPct } from "../utils/format";

export function PredictionsPage() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<"performance" | "signals">("performance");
  const [models, setModels] = useState<Record<Timeframe, TimeframeModelEvaluation> | null>(null);
  const [selectedTf, setSelectedTf] = useState<Timeframe>("1d");
  const [signals, setSignals] = useState<StockRow[]>([]);
  const [signalFilter, setSignalFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [perfRes, sigRes] = await Promise.all([
        api.getPredictionPerformance(),
        api.getPredictionSignals("ALL", 50),
      ]);
      setModels(perfRes.models);
      setSignals(sigRes.signals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ML performance data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  if (loading && !models) return <CardSkeleton rows={10} />;
  if (error && !models) return <ErrorBanner message={error} onRetry={loadAll} />;
  if (!models) return null;

  const evalData = models[selectedTf];
  const tm = evalData?.test_metrics;
  const cm = tm?.confusion_matrix ?? [
    [0, 0],
    [0, 0],
  ];

  const timeframeSummaryRows = (["5m", "15m", "1h", "1d"] as Timeframe[])
    .filter((tf) => models[tf])
    .map((tf) => ({
      timeframe: tf.toUpperCase(),
      model: models[tf].model_name,
      accuracy: (models[tf].test_metrics.accuracy * 100).toFixed(1),
      f1: (models[tf].test_metrics.f1_score * 100).toFixed(1),
      dirAcc: (models[tf].test_metrics.directional_accuracy * 100).toFixed(1),
      mae: models[tf].test_metrics.mae.toFixed(3),
      rmse: models[tf].test_metrics.rmse.toFixed(3),
      samples: models[tf].total_samples,
    }));

  const filteredSignals =
    signalFilter === "ALL"
      ? signals
      : signals.filter((s) => s.prediction_direction === signalFilter);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-[18px] font-bold text-[#172B4D]">
            ML Prediction Performance &amp; Validation Lab
          </h1>
          <p className="text-[12px] text-[#64748B]">
            Chronological train/validation/test evaluation &amp; walk-forward backtesting (zero future leakage)
          </p>
        </div>

        <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded">
          <button
            type="button"
            onClick={() => setActiveTab("performance")}
            className={`px-3 py-1.5 rounded text-[12px] font-semibold ${
              activeTab === "performance" ? "bg-white text-[#2563EB] shadow-xs" : "text-[#64748B]"
            }`}
          >
            Model Performance
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("signals")}
            className={`px-3 py-1.5 rounded text-[12px] font-semibold ${
              activeTab === "signals" ? "bg-white text-[#2563EB] shadow-xs" : "text-[#64748B]"
            }`}
          >
            Active NIFTY Signals ({signals.length})
          </button>
        </div>
      </div>

      {activeTab === "performance" && evalData && tm && (
        <>
          {/* Timeframe Selector + Dataset Provenance */}
          <div className="panel-card p-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="text-[12px] font-semibold text-[#172B4D]">Evaluation Timeframe:</span>
              <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded">
                {(["5m", "15m", "1h", "1d"] as Timeframe[]).map((tf) => (
                  <button
                    key={tf}
                    type="button"
                    onClick={() => setSelectedTf(tf)}
                    className={`px-3 py-1 rounded text-[12px] font-semibold ${
                      selectedTf === tf
                        ? "bg-white text-[#2563EB] shadow-xs"
                        : "text-[#64748B] hover:text-[#172B4D]"
                    }`}
                  >
                    {tf.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-[11px] text-[#64748B] tabular-nums">
              <span className="inline-flex items-center gap-1 text-[#172B4D] font-medium">
                <Cpu className="w-3.5 h-3.5 text-[#2563EB]" />
                Selected: <strong>{evalData.model_name}</strong> ({evalData.model_version})
              </span>
              <span>
                Window: <strong className="text-[#172B4D]">{evalData.date_range_start} → {evalData.date_range_end}</strong>
              </span>
              <span>
                Splits (Train/Val/Test):{" "}
                <strong className="text-[#172B4D]">
                  {evalData.train_size} / {evalData.val_size} / {evalData.test_size}
                </strong>{" "}
                ({evalData.total_samples} total)
              </span>
            </div>
          </div>

          {/* Core Evaluation Metrics */}
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 tabular-nums">
            {[
              { label: "Test Accuracy", val: `${(tm.accuracy * 100).toFixed(1)}%` },
              { label: "Precision", val: `${(tm.precision * 100).toFixed(1)}%` },
              { label: "Recall", val: `${(tm.recall * 100).toFixed(1)}%` },
              { label: "F1-Score", val: `${(tm.f1_score * 100).toFixed(1)}%` },
              { label: "Directional Acc.", val: `${(tm.directional_accuracy * 100).toFixed(1)}%` },
              { label: "Return MAE", val: `${tm.mae.toFixed(3)}%` },
              { label: "Return RMSE", val: `${tm.rmse.toFixed(3)}%` },
            ].map((m) => (
              <div key={m.label} className="panel-card p-3">
                <div className="text-[11px] text-[#64748B]">{m.label}</div>
                <div className="text-[18px] font-bold text-[#172B4D] mt-0.5">{m.val}</div>
              </div>
            ))}
          </div>

          {/* Charts Row: Actual vs Predicted + Confusion Matrix + Feature Importance */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-6 panel-card p-4">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h2 className="text-[13px] font-semibold text-[#172B4D]">
                    Out-of-Sample Actual vs Predicted Price ({selectedTf.toUpperCase()})
                  </h2>
                  <p className="text-[11px] text-[#64748B]">
                    Chronological test split comparison on RELIANCE benchmark bars
                  </p>
                </div>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={evalData.actual_vs_predicted} margin={{ top: 6, right: 12, left: -10, bottom: 0 }}>
                    <CartesianGrid stroke="#F1F5F9" strokeDasharray="3 3" />
                    <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#64748B" }} minTickGap={22} />
                    <YAxis domain={["auto", "auto"]} tick={{ fontSize: 10, fill: "#64748B" }} tickFormatter={(v) => `₹${v}`} />
                    <Tooltip contentStyle={{ borderColor: "#E5EAF1", fontSize: "11px", borderRadius: "6px" }} />
                    <Line type="monotone" dataKey="actual_price" name="Actual Close" stroke="#172B4D" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="predicted_price" name="Predicted Price" stroke="#2563EB" strokeWidth={2} strokeDasharray="4 2" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Confusion Matrix */}
            <div className="lg:col-span-3 panel-card p-4 flex flex-col justify-between">
              <div>
                <h2 className="text-[13px] font-semibold text-[#172B4D]">Confusion Matrix</h2>
                <p className="text-[11px] text-[#64748B] mb-3">
                  Held-out test set directional classification
                </p>
              </div>

              <div className="grid grid-cols-3 gap-1.5 text-center text-[11px] tabular-nums my-auto">
                <div />
                <div className="font-semibold text-[#64748B] py-1">Pred Down</div>
                <div className="font-semibold text-[#64748B] py-1">Pred Up</div>

                <div className="font-semibold text-[#64748B] flex items-center justify-end pr-2">
                  Act Down
                </div>
                <div className="bg-[#F0FDF4] border border-[#BBF7D0] rounded p-3">
                  <div className="text-[16px] font-bold text-[#16A34A]">{cm[0]?.[0] ?? 0}</div>
                  <div className="text-[10px] text-[#64748B]">True Neg</div>
                </div>
                <div className="bg-[#FEF2F2] border border-[#FECACA] rounded p-3">
                  <div className="text-[16px] font-bold text-[#DC2626]">{cm[0]?.[1] ?? 0}</div>
                  <div className="text-[10px] text-[#64748B]">False Pos</div>
                </div>

                <div className="font-semibold text-[#64748B] flex items-center justify-end pr-2">
                  Act Up
                </div>
                <div className="bg-[#FEF2F2] border border-[#FECACA] rounded p-3">
                  <div className="text-[16px] font-bold text-[#DC2626]">{cm[1]?.[0] ?? 0}</div>
                  <div className="text-[10px] text-[#64748B]">False Neg</div>
                </div>
                <div className="bg-[#F0FDF4] border border-[#BBF7D0] rounded p-3">
                  <div className="text-[16px] font-bold text-[#16A34A]">{cm[1]?.[1] ?? 0}</div>
                  <div className="text-[10px] text-[#64748B]">True Pos</div>
                </div>
              </div>

              <div className="text-[10px] text-[#64748B] mt-3 flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-[#16A34A] shrink-0" />
                Evaluated chronologically without look-ahead bias.
              </div>
            </div>

            {/* Feature Importance */}
            <div className="lg:col-span-3 panel-card p-4">
              <h2 className="text-[13px] font-semibold text-[#172B4D] mb-1">
                Top Feature Importances
              </h2>
              <p className="text-[11px] text-[#64748B] mb-2">Normalized split weights</p>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={evalData.feature_importance.slice(0, 7)}
                    layout="vertical"
                    margin={{ top: 2, right: 12, left: 4, bottom: 2 }}
                  >
                    <CartesianGrid stroke="#F1F5F9" horizontal={false} />
                    <XAxis type="number" hide />
                    <YAxis
                      type="category"
                      dataKey="feature"
                      width={96}
                      tick={{ fontSize: 10, fill: "#172B4D" }}
                    />
                    <Tooltip
                      formatter={(v: number) => [`${(v * 100).toFixed(2)}%`, "Weight"]}
                      contentStyle={{ borderColor: "#E5EAF1", fontSize: "11px" }}
                    />
                    <Bar dataKey="importance" fill="#2563EB" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Tables Row: Performance by Timeframe + Model Selection + Walk-Forward Folds */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-6 panel-card overflow-hidden">
              <div className="px-4 py-3 border-b border-[#E5EAF1]">
                <h2 className="text-[13px] font-semibold text-[#172B4D]">
                  Performance by Prediction Timeframe
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                      <th className="py-2 px-3">TF</th>
                      <th className="py-2 px-3">Winner Model</th>
                      <th className="py-2 px-3 text-right">Acc</th>
                      <th className="py-2 px-3 text-right">F1</th>
                      <th className="py-2 px-3 text-right">Dir. Acc</th>
                      <th className="py-2 px-3 text-right">MAE</th>
                      <th className="py-2 px-3 text-right">Samples</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                    {timeframeSummaryRows.map((r) => (
                      <tr key={r.timeframe} className="hover:bg-[#F7F9FC]">
                        <td className="py-2 px-3 font-semibold text-[#2563EB]">{r.timeframe}</td>
                        <td className="py-2 px-3 font-medium text-[#172B4D]">{r.model}</td>
                        <td className="py-2 px-3 text-right">{r.accuracy}%</td>
                        <td className="py-2 px-3 text-right">{r.f1}%</td>
                        <td className="py-2 px-3 text-right font-semibold">{r.dirAcc}%</td>
                        <td className="py-2 px-3 text-right">{r.mae}%</td>
                        <td className="py-2 px-3 text-right text-[#64748B]">{r.samples}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="lg:col-span-6 panel-card overflow-hidden">
              <div className="px-4 py-3 border-b border-[#E5EAF1]">
                <h2 className="text-[13px] font-semibold text-[#172B4D]">
                  Walk-Forward Validation Folds ({selectedTf.toUpperCase()}) &amp; Model Benchmark
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                      <th className="py-2 px-3">Fold</th>
                      <th className="py-2 px-3">Test Period</th>
                      <th className="py-2 px-3 text-right">Train/Test</th>
                      <th className="py-2 px-3 text-right">Accuracy</th>
                      <th className="py-2 px-3 text-right">Dir. Acc</th>
                      <th className="py-2 px-3 text-right">MAE</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                    {evalData.walk_forward_folds.map((f) => (
                      <tr key={f.fold} className="hover:bg-[#F7F9FC]">
                        <td className="py-2 px-3 font-semibold text-[#172B4D]">Fold {f.fold}</td>
                        <td className="py-2 px-3 text-[#64748B]">{f.period}</td>
                        <td className="py-2 px-3 text-right text-[#64748B]">
                          {f.train_samples}/{f.test_samples}
                        </td>
                        <td className="py-2 px-3 text-right">{(f.accuracy * 100).toFixed(1)}%</td>
                        <td className="py-2 px-3 text-right font-semibold">
                          {(f.directional_accuracy * 100).toFixed(1)}%
                        </td>
                        <td className="py-2 px-3 text-right">{f.mae.toFixed(3)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="px-4 py-2.5 bg-[#F7F9FC] border-t border-[#E5EAF1] flex flex-wrap gap-3 text-[11px] text-[#64748B]">
                <span className="font-semibold text-[#172B4D]">Validation Leaderboard:</span>
                {evalData.leaderboard.map((lb) => (
                  <span key={lb.model_name}>
                    {lb.model_name}: <strong>{(lb.val_metrics.directional_accuracy * 100).toFixed(1)}%</strong> dir.acc
                  </span>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {activeTab === "signals" && (
        <div className="panel-card overflow-hidden">
          <div className="p-3 border-b border-[#E5EAF1] flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1 bg-[#F1F5F9] p-1 rounded text-[12px]">
              {["ALL", "Bullish", "Bearish", "Neutral"].map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setSignalFilter(d)}
                  className={`px-3 py-1 rounded font-medium ${
                    signalFilter === d ? "bg-white text-[#2563EB] shadow-xs" : "text-[#64748B]"
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
            <span className="text-[11px] text-[#64748B]">
              Probabilistic estimates only — click any equity for full multi-timeframe ML breakdown
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
                  <th className="py-2.5 px-4">Symbol</th>
                  <th className="py-2.5 px-4">Sector</th>
                  <th className="py-2.5 px-4 text-right">LTP</th>
                  <th className="py-2.5 px-4 text-right">Daily %</th>
                  <th className="py-2.5 px-4 text-right">RSI (14)</th>
                  <th className="py-2.5 px-4 text-right">ML Direction</th>
                  <th className="py-2.5 px-4 text-right">Probability</th>
                  <th className="py-2.5 px-4 text-right">Est. Next Move</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9] text-[12px] tabular-nums">
                {filteredSignals.map((row) => {
                  const ds = directionStyles(row.prediction_direction);
                  return (
                    <tr
                      key={row.symbol}
                      onClick={() => navigate(`/stocks/${row.symbol}`)}
                      className="hover:bg-[#F7F9FC] cursor-pointer"
                    >
                      <td className="py-2.5 px-4">
                        <div className="font-semibold text-[#172B4D]">{row.symbol}</div>
                        <div className="text-[10px] text-[#64748B] truncate max-w-[180px]">
                          {row.company_name}
                        </div>
                      </td>
                      <td className="py-2.5 px-4 text-[#64748B]">{row.sector}</td>
                      <td className="py-2.5 px-4 text-right font-semibold">
                        {formatINR(row.last_price)}
                      </td>
                      <td
                        className={`py-2.5 px-4 text-right font-medium ${
                          (row.pct_change || 0) >= 0 ? "text-[#16A34A]" : "text-[#DC2626]"
                        }`}
                      >
                        {formatPct(row.pct_change)}
                      </td>
                      <td className="py-2.5 px-4 text-right text-[#64748B]">
                        {row.rsi_14?.toFixed(1) ?? "—"}
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        <span
                          className={`inline-block px-2 py-0.5 rounded border text-[11px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
                        >
                          {row.prediction_direction}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 text-right font-semibold text-[#172B4D]">
                        {row.prediction_confidence}%
                      </td>
                      <td
                        className={`py-2.5 px-4 text-right font-semibold ${
                          (row.predicted_change_pct || 0) >= 0 ? "text-[#16A34A]" : "text-[#DC2626]"
                        }`}
                      >
                        {formatPct(row.predicted_change_pct)}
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
