import type { FreshnessMode, MarketStatus } from "../types/market";
import { freshnessLabel } from "../utils/format";

interface Props {
  mode?: FreshnessMode | null;
  marketStatus?: MarketStatus | null;
}

export function FreshnessBadge({ mode, marketStatus }: Props) {
  const { label, tone } = freshnessLabel(mode);
  return (
    <div className="flex flex-wrap items-center gap-2 text-[11px] font-medium">
      {marketStatus && (
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded border ${
            marketStatus.is_open
              ? "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]"
              : "bg-[#F1F5F9] text-[#64748B] border-[#E5EAF1]"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              marketStatus.is_open ? "bg-[#16A34A]" : "bg-[#94A3B8]"
            }`}
          />
          NSE {marketStatus.status === "PRE_OPEN" ? "PRE-OPEN" : marketStatus.status}
        </span>
      )}
      <span className={`inline-flex items-center px-2 py-0.5 rounded border ${tone}`}>
        {label}
      </span>
    </div>
  );
}
