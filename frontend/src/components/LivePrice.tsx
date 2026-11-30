import { useEffect, useRef, useState } from "react";

interface LivePriceProps {
  value: number | null | undefined;
  formatted: string;
  className?: string;
}

export function LivePrice({ value, formatted, className = "" }: LivePriceProps) {
  const prevRef = useRef<number | null>(null);
  const [flash, setFlash] = useState<"up" | "down" | null>(null);

  useEffect(() => {
    if (value === null || value === undefined) return;
    if (prevRef.current !== null && prevRef.current !== value) {
      setFlash(value > prevRef.current ? "up" : "down");
      const timer = setTimeout(() => setFlash(null), 750);
      prevRef.current = value;
      return () => clearTimeout(timer);
    }
    prevRef.current = value;
  }, [value]);

  const flashClass =
    flash === "up"
      ? "bg-[#DCFCE7] text-[#16A34A]"
      : flash === "down"
      ? "bg-[#FEE2E2] text-[#DC2626]"
      : "";

  return (
    <span className={`inline-block rounded px-1 -mx-1 transition-colors duration-300 tabular-nums ${flashClass} ${className}`}>
      {formatted}
    </span>
  );
}
