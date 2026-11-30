export function CardSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="panel-card p-4 animate-pulse space-y-3">
      <div className="h-4 w-1/3 bg-[#E2E8F0] rounded" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-8 bg-[#F1F5F9] rounded" />
      ))}
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="panel-card border-[#FECACA] bg-[#FEF2F2] p-4 flex items-center justify-between gap-4 text-[13px] text-[#DC2626]">
      <span>{message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-3 py-1 rounded bg-white border border-[#FECACA] text-[#DC2626] font-medium hover:bg-[#FEF2F2]"
        >
          Retry
        </button>
      )}
    </div>
  );
}
