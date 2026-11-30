import { useNavigate } from "react-router-dom";
import type { StockRow } from "../types/market";
import { directionStyles, formatINR, formatPct, formatVolume } from "../utils/format";
import { LivePrice } from "./LivePrice";

interface MoversTableProps {
  title: string;
  subtitle?: string;
  rows: StockRow[];
  showVolume?: boolean;
  showPrediction?: boolean;
}

export function MoversTable({
  title,
  subtitle,
  rows,
  showVolume = false,
  showPrediction = false,
}: MoversTableProps) {
  const navigate = useNavigate();

  return (
    <div className="panel-card overflow-hidden">
      <div className="px-4 py-3 border-b border-[#E5EAF1] flex items-center justify-between">
        <div>
          <h3 className="text-[13px] font-semibold text-[#172B4D]">{title}</h3>
          {subtitle && <p className="text-[11px] text-[#64748B]">{subtitle}</p>}
        </div>
        <span className="text-[11px] text-[#64748B] tabular-nums">{rows.length} stocks</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-[#F7F9FC] border-b border-[#E5EAF1] text-[11px] font-medium text-[#64748B]">
              <th className="py-2 px-3">Symbol</th>
              <th className="py-2 px-3 text-right">LTP</th>
              <th className="py-2 px-3 text-right">Change</th>
              {showVolume && <th className="py-2 px-3 text-right">Volume</th>}
              {showPrediction && <th className="py-2 px-3 text-right">ML Signal</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F1F5F9] text-[12px]">
            {rows.map((row) => {
              const pos = (row.pct_change || 0) >= 0;
              const ds = directionStyles(row.prediction_direction);
              return (
                <tr
                  key={row.symbol}
                  onClick={() => navigate(`/stocks/${row.symbol}`)}
                  className="hover:bg-[#F7F9FC] cursor-pointer transition-colors"
                >
                  <td className="py-2 px-3">
                    <div className="font-semibold text-[#172B4D]">{row.symbol}</div>
                    <div className="text-[10px] text-[#64748B] truncate max-w-[140px]">
                      {row.sector}
                    </div>
                  </td>
                  <td className="py-2 px-3 text-right font-medium text-[#172B4D] tabular-nums">
                    <LivePrice value={row.last_price} formatted={formatINR(row.last_price)} />
                  </td>
                  <td className="py-2 px-3 text-right tabular-nums">
                    <span
                      className={`inline-block px-1.5 py-0.5 rounded text-[11px] font-semibold ${
                        pos ? "text-[#16A34A] bg-[#F0FDF4]" : "text-[#DC2626] bg-[#FEF2F2]"
                      }`}
                    >
                      {formatPct(row.pct_change)}
                    </span>
                  </td>
                  {showVolume && (
                    <td className="py-2 px-3 text-right text-[#64748B] tabular-nums">
                      {formatVolume(row.volume)}
                    </td>
                  )}
                  {showPrediction && (
                    <td className="py-2 px-3 text-right tabular-nums">
                      {row.prediction_direction ? (
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-semibold ${ds.bg} ${ds.text} ${ds.border}`}
                        >
                          {row.prediction_direction} {row.prediction_confidence}%
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
