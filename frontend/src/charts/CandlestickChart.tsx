import { useEffect, useRef, useState } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";
import type { IndicatorSeries, OHLCVBar } from "../types/market";
import { formatINR, formatNumber, formatVolume } from "../utils/format";

export type OverlayKey = "sma_5" | "sma_20" | "sma_50" | "sma_200" | "ema_20" | "bb" | "vwap";
export type OscillatorKey = "none" | "rsi" | "macd";

interface CandlestickChartProps {
  candles: OHLCVBar[];
  indicators?: IndicatorSeries;
  overlays: Record<OverlayKey, boolean>;
  oscillator: OscillatorKey;
  height?: number;
  isIndex?: boolean;
}

export function CandlestickChart({
  candles,
  indicators,
  overlays,
  oscillator,
  height = 420,
  isIndex = false,
}: CandlestickChartProps) {
  const mainContainerRef = useRef<HTMLDivElement>(null);
  const oscContainerRef = useRef<HTMLDivElement>(null);
  const [hoverBar, setHoverBar] = useState<OHLCVBar | null>(null);

  useEffect(() => {
    if (!mainContainerRef.current || candles.length === 0) return;

    const chart: IChartApi = createChart(mainContainerRef.current, {
      height,
      layout: {
        background: { type: ColorType.Solid, color: "#FFFFFF" },
        textColor: "#64748B",
        fontFamily: "Inter, sans-serif",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#F1F5F9" },
        horzLines: { color: "#F1F5F9" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#94A3B8", width: 1, style: 3 },
        horzLine: { color: "#94A3B8", width: 1, style: 3 },
      },
      rightPriceScale: {
        borderColor: "#E5EAF1",
        scaleMargins: { top: 0.08, bottom: 0.22 },
      },
      timeScale: {
        borderColor: "#E5EAF1",
        timeVisible: true,
        secondsVisible: false,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#16A34A",
      downColor: "#DC2626",
      borderUpColor: "#16A34A",
      borderDownColor: "#DC2626",
      wickUpColor: "#16A34A",
      wickDownColor: "#DC2626",
    });

    const formattedCandles = candles.map((c) => ({
      time: c.time as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
    candleSeries.setData(formattedCandles);

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
      lastValueVisible: false,
      priceLineVisible: false,
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volumeSeries.setData(
      candles.map((c) => ({
        time: c.time as Time,
        value: c.volume,
        color: c.close >= c.open ? "rgba(22, 163, 74, 0.28)" : "rgba(220, 38, 38, 0.28)",
      }))
    );

    const addLine = (
      points: Array<{ time: number; value: number }> | undefined,
      color: string,
      title: string,
      lineWidth: 1 | 2 = 1
    ) => {
      if (!points || points.length === 0) return;
      const s: ISeriesApi<"Line"> = chart.addLineSeries({
        color,
        lineWidth,
        title,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      s.setData(points.map((p) => ({ time: p.time as Time, value: p.value })));
    };

    if (indicators) {
      if (overlays.sma_5) addLine(indicators.sma_5, "#EC4899", "SMA 5", 2);
      if (overlays.sma_20) addLine(indicators.sma_20, "#2563EB", "SMA 20", 2);
      if (overlays.sma_50) addLine(indicators.sma_50, "#D97706", "SMA 50", 2);
      if (overlays.sma_200) addLine(indicators.sma_200, "#0F172A", "SMA 200", 2);
      if (overlays.ema_20) addLine(indicators.ema_20, "#0891B2", "EMA 20", 2);
      if (overlays.vwap) addLine(indicators.vwap, "#7C3AED", "VWAP", 1);
      if (overlays.bb) {
        addLine(indicators.bb_upper, "#94A3B8", "BB Upper", 1);
        addLine(indicators.bb_mid, "#64748B", "BB Mid", 1);
        addLine(indicators.bb_lower, "#94A3B8", "BB Lower", 1);
      }
    }

    const barMap = new Map<number, OHLCVBar>(candles.map((c) => [c.time, c]));
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) {
        setHoverBar(null);
        return;
      }
      const match = barMap.get(Number(param.time));
      setHoverBar(match ?? null);
    });

    chart.timeScale().fitContent();

    const observer = new ResizeObserver((entries) => {
      if (entries[0]) {
        chart.applyOptions({ width: entries[0].contentRect.width });
      }
    });
    observer.observe(mainContainerRef.current);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [candles, indicators, overlays, height]);

  // Separate crisp synchronized oscillator pane when RSI or MACD is enabled
  useEffect(() => {
    if (!oscContainerRef.current || oscillator === "none" || !indicators) return;

    const oscChart = createChart(oscContainerRef.current, {
      height: 135,
      layout: {
        background: { type: ColorType.Solid, color: "#FFFFFF" },
        textColor: "#64748B",
        fontFamily: "Inter, sans-serif",
        fontSize: 10,
      },
      grid: {
        vertLines: { color: "#F1F5F9" },
        horzLines: { color: "#F1F5F9" },
      },
      rightPriceScale: { borderColor: "#E5EAF1" },
      timeScale: { borderColor: "#E5EAF1", timeVisible: true },
    });

    if (oscillator === "rsi" && indicators.rsi_14.length > 0) {
      const rsiSeries = oscChart.addLineSeries({
        color: "#2563EB",
        lineWidth: 2,
        title: "RSI (14)",
      });
      rsiSeries.setData(indicators.rsi_14.map((p) => ({ time: p.time as Time, value: p.value })));
      rsiSeries.createPriceLine({ price: 70, color: "#DC2626", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "70" });
      rsiSeries.createPriceLine({ price: 30, color: "#16A34A", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "30" });
    } else if (oscillator === "macd" && indicators.macd.length > 0) {
      const hist = oscChart.addHistogramSeries({ title: "Hist" });
      hist.setData(
        indicators.macd_hist.map((p) => ({
          time: p.time as Time,
          value: p.value,
          color: p.value >= 0 ? "rgba(22, 163, 74, 0.5)" : "rgba(220, 38, 38, 0.5)",
        }))
      );
      const macdLine = oscChart.addLineSeries({ color: "#2563EB", lineWidth: 2, title: "MACD" });
      macdLine.setData(indicators.macd.map((p) => ({ time: p.time as Time, value: p.value })));
      const sigLine = oscChart.addLineSeries({ color: "#D97706", lineWidth: 1, title: "Signal" });
      sigLine.setData(indicators.macd_signal.map((p) => ({ time: p.time as Time, value: p.value })));
    }

    oscChart.timeScale().fitContent();
    const observer = new ResizeObserver((entries) => {
      if (entries[0]) oscChart.applyOptions({ width: entries[0].contentRect.width });
    });
    observer.observe(oscContainerRef.current);

    return () => {
      observer.disconnect();
      oscChart.remove();
    };
  }, [oscillator, indicators]);

  const activeBar = hoverBar ?? candles[candles.length - 1];
  const fmtPrice = (val: number) => (isIndex ? formatNumber(val) : formatINR(val));

  return (
    <div className="w-full">
      {activeBar && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-1.5 bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] tabular-nums text-[#64748B]">
          <span>
            O <strong className="text-[#172B4D]">{fmtPrice(activeBar.open)}</strong>
          </span>
          <span>
            H <strong className="text-[#16A34A]">{fmtPrice(activeBar.high)}</strong>
          </span>
          <span>
            L <strong className="text-[#DC2626]">{fmtPrice(activeBar.low)}</strong>
          </span>
          <span>
            C{" "}
            <strong
              className={
                activeBar.close >= activeBar.open ? "text-[#16A34A]" : "text-[#DC2626]"
              }
            >
              {fmtPrice(activeBar.close)}
            </strong>
          </span>
          <span>
            Vol <strong className="text-[#172B4D]">{formatVolume(activeBar.volume)}</strong>
          </span>
        </div>
      )}
      <div ref={mainContainerRef} className="w-full" />
      {oscillator !== "none" && (
        <div className="border-t border-[#E5EAF1] pt-1">
          <div className="px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
            {oscillator === "rsi" ? "RSI (14) Momentum Oscillator" : "MACD (12, 26, 9)"}
          </div>
          <div ref={oscContainerRef} className="w-full" />
        </div>
      )}
    </div>
  );
}
