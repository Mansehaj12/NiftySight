import { AlertTriangle, ArrowDownRight, ArrowUpRight, Clock, Cpu, Minus } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { StockPrediction, Timeframe } from "../types/market";
import { directionStyles, formatINR, formatISTTime, formatPct } from "../utils/format";

interface PredictionPanelProps {
  prediction: StockPrediction;
  loading?: boolean;
  onTimeframeChange: (tf: Timeframe) => void;
}

const TIMEFRAMES: Array<{ key: Timeframe; label: string }> = [
  { key: "5m", label: "Next 5m" },
  { key: "15m", label: "Next 15m" },
  { key: "1h", label: "Next 1h" },
  { key: "1d", label: "Next 1D" },
];

export function PredictionPanel({
  prediction,
  loading = false,
  onTimeframeChange,
}: PredictionPanelProps) {
  const ds = directionStyles(prediction.predicted_direction);
  const DirectionIcon =
    prediction.predicted_direction === "Bullish"
      ? ArrowUpRight
      : prediction.predicted_direction === "Bearish"
      ? ArrowDownRight
      : Minus;

  const hp = prediction.historical_performance;

  return (
    <aside className="panel-card flex flex-col divide-y divide-[#E5EAF1]">
      {/* Header + Timeframe tabs */}
      <div className="p-4">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-[#2563EB]" />
            <h2 className="text-[13px] font-semibold uppercase tracking-wide text-[#172B4D]">
              ML Prediction Engine
            </h2>
          </div>
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-[#F1F5F9] text-[#64748B]">
            {prediction.model_name} · {prediction.model_version}
          </span>
        </div>

        <div className="grid grid-cols-4 gap-1 p-1 bg-[#F1F5F9] rounded">
          {TIMEFRAMES.map((tf) => (
            <button
              key={tf.key}
              type="button"
              onClick={() => onTimeframeChange(tf.key)}
              className={`py-1.5 text-[11px] font-semibold rounded transition-colors ${
                prediction.timeframe === tf.key
                  ? "bg-white text-[#2563EB] shadow-xs"
                  : "text-[#64748B] hover:text-[#172B4D]"
              }`}
            >
              {tf.label}
            </button>
          ))}
        </div>
      </div>

      {/* Primary Prediction Summary */}
      <div className={`p-4 space-y-3 ${loading ? "opacity-60" : ""}`}>
        <div className="flex items-center justify-between">
          <div>
            <div className="text-[11px] font-medium text-[#64748B]">
              STOCK: <strong className="text-[#172B4D]">{prediction.symbol}</strong>
            </div>
            <div className="text-[12px] text-[#64748B] mt-0.5 tabular-nums">
              Current Price: <strong className="text-[#172B4D]">{formatINR(prediction.current_price)}</strong>
            </div>
          </div>
          <span
            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded border text-[12px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
          >
            <DirectionIcon className="w-3.5 h-3.5" />
            {prediction.predicted_direction}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2.5">
          <div className="bg-[#F7F9FC] border border-[#E5EAF1] rounded p-2.5">
            <div className="text-[11px] text-[#64748B]">Estimated Price</div>
            <div className="text-[17px] font-bold text-[#172B4D] tabular-nums mt-0.5">
              {formatINR(prediction.estimated_price)}
            </div>
            <div className="text-[10px] text-[#64748B] tabular-nums mt-0.5">
              Range: {formatINR(prediction.price_range_low)} – {formatINR(prediction.price_range_high)}
            </div>
          </div>

          <div className="bg-[#F7F9FC] border border-[#E5EAF1] rounded p-2.5">
            <div className="text-[11px] text-[#64748B]">Expected Movement</div>
            <div
              className={`text-[17px] font-bold tabular-nums mt-0.5 ${
                prediction.expected_move_pct >= 0 ? "text-[#16A34A]" : "text-[#DC2626]"
              }`}
            >
              {formatPct(prediction.expected_move_pct)}
            </div>
            <div className="text-[10px] text-[#64748B] tabular-nums mt-0.5">
              Model Probability: <strong className="text-[#172B4D]">{prediction.confidence}%</strong>
            </div>
          </div>
        </div>

        {/* Confidence Probability Meter */}
        <div>
          <div className="flex justify-between text-[11px] text-[#64748B] mb-1">
            <span>Estimated Directional Probability</span>
            <span className="font-semibold text-[#172B4D] tabular-nums">
              {prediction.confidence}% (Up Bias: {prediction.prob_up}%)
            </span>
          </div>
          <div className="h-2 w-full bg-[#F1F5F9] rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${
                prediction.predicted_direction === "Bullish"
                  ? "bg-[#16A34A]"
                  : prediction.predicted_direction === "Bearish"
                  ? "bg-[#DC2626]"
                  : "bg-[#64748B]"
              }`}
              style={{ width: `${Math.min(100, Math.max(8, prediction.confidence))}%` }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between text-[11px] text-[#64748B] pt-1">
          <span className="inline-flex items-center gap-1">
            <Clock className="w-3 h-3" />
            Generated: {formatISTTime(prediction.generated_at)}
          </span>
          <span className="tabular-nums">
            Test Dir. Acc: <strong className="text-[#172B4D]">{((hp?.directional_accuracy || 0) * 100).toFixed(1)}%</strong>
          </span>
        </div>
      </div>

      {/* Top Contributing Technical Indicators */}
      <div className="p-4">
        <div className="text-[12px] font-semibold text-[#172B4D] mb-2.5">
          Top Contributing Technical Drivers
        </div>
        <div className="space-y-2">
          {prediction.top_drivers.map((drv) => {
            const drvTone = directionStyles(drv.signal);
            return (
              <div key={drv.feature} className="flex items-center justify-between text-[11px] gap-2">
                <div className="min-w-0">
                  <div className="font-medium text-[#172B4D] truncate">{drv.indicator}</div>
                  <div className="text-[10px] text-[#64748B] tabular-nums">
                    Weight {(drv.importance * 100).toFixed(1)}% · Z-Score {drv.z_score > 0 ? "+" : ""}
                    {drv.z_score}
                  </div>
                </div>
                <span
                  className={`shrink-0 px-1.5 py-0.5 rounded border text-[10px] font-medium ${drvTone.bg} ${drvTone.text} ${drvTone.border}`}
                >
                  {drv.signal}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Actual vs Predicted Backtest Mini Comparison */}
      {prediction.historical_comparison.length > 2 && (
        <div className="p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[12px] font-semibold text-[#172B4D]">
              Recent Actual vs Predicted ({prediction.timeframe})
            </span>
            <span className="text-[10px] text-[#64748B] tabular-nums">
              MAE {hp?.mae?.toFixed(2)}%
            </span>
          </div>
          <div className="h-36 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={prediction.historical_comparison} margin={{ top: 4, right: 6, left: -14, bottom: 0 }}>
                <CartesianGrid stroke="#F1F5F9" strokeDasharray="3 3" />
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#64748B" }} minTickGap={18} />
                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fontSize: 10, fill: "#64748B" }}
                  tickFormatter={(v) => `₹${v}`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    borderColor: "#E5EAF1",
                    fontSize: "11px",
                    borderRadius: "6px",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="actual_price"
                  name="Actual"
                  stroke="#172B4D"
                  strokeWidth={1.8}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="predicted_price"
                  name="Predicted"
                  stroke="#2563EB"
                  strokeWidth={1.8}
                  strokeDasharray="4 2"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Probabilistic Disclaimer */}
      <div className="p-3 bg-[#F7F9FC] text-[10px] leading-relaxed text-[#64748B] flex items-start gap-2">
        <AlertTriangle className="w-3.5 h-3.5 text-[#D97706] shrink-0 mt-0.5" />
        <span>{prediction.disclaimer}</span>
      </div>
    </aside>
  );
}
