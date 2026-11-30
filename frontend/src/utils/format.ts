import type { Direction, FreshnessMode } from "../types/market";

export function formatINR(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatNumber(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatVolume(vol: number | null | undefined): string {
  if (vol === null || vol === undefined) return "—";
  if (vol >= 1e7) return `${(vol / 1e7).toFixed(2)} Cr`;
  if (vol >= 1e5) return `${(vol / 1e5).toFixed(2)} L`;
  if (vol >= 1e3) return `${(vol / 1e3).toFixed(1)} K`;
  return String(vol);
}

export function formatMarketCap(cr: number | null | undefined): string {
  if (!cr) return "—";
  if (cr >= 100000) return `₹${(cr / 100000).toFixed(2)} L Cr`;
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(cr)} Cr`;
}

export function formatPct(pct: number | null | undefined): string {
  if (pct === null || pct === undefined || Number.isNaN(pct)) return "—";
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

export function directionStyles(direction: Direction | null | undefined): {
  text: string;
  bg: string;
  border: string;
} {
  if (direction === "Bullish") {
    return { text: "text-[#16A34A]", bg: "bg-[#F0FDF4]", border: "border-[#BBF7D0]" };
  }
  if (direction === "Bearish") {
    return { text: "text-[#DC2626]", bg: "bg-[#FEF2F2]", border: "border-[#FECACA]" };
  }
  return { text: "text-[#64748B]", bg: "bg-[#F1F5F9]", border: "border-[#E5EAF1]" };
}

export function freshnessLabel(mode: FreshnessMode | null | undefined): {
  label: string;
  tone: string;
} {
  switch (mode) {
    case "LIVE":
      return { label: "LIVE BROKER FEED", tone: "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]" };
    case "DEMO_MODE":
      return { label: "DEMO MODE · SAMPLE", tone: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]" };
    case "HISTORICAL":
      return { label: "HISTORICAL EOD", tone: "bg-[#F1F5F9] text-[#64748B] border-[#E5EAF1]" };
    default:
      return { label: "DELAYED · NSE FEED", tone: "bg-[#EFF6FF] text-[#2563EB] border-[#BFDBFE]" };
  }
}

export function formatISTTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return (
      new Date(iso).toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: true,
      }) + " IST"
    );
  } catch {
    return iso;
  }
}
