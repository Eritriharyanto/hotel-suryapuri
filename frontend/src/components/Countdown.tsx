"use client";

import { useEffect, useState } from "react";

export function useRemaining(iso: string | null | undefined): number | null {
  const [left, setLeft] = useState<number | null>(null);
  useEffect(() => {
    if (!iso) { setLeft(null); return; }
    const end = new Date(iso).getTime();
    const tick = () => setLeft(Math.max(0, Math.floor((end - Date.now()) / 1000)));
    tick();
    const t = setInterval(tick, 1000);
    return () => clearInterval(t);
  }, [iso]);
  return left;
}

export function Countdown({ until, className = "" }: { until: string; className?: string }) {
  const left = useRemaining(until);
  if (left === null) return null;
  const m = Math.floor(left / 60), s = left % 60;
  return <span className={`tabular-nums ${className}`}>{String(m).padStart(2, "0")}:{String(s).padStart(2, "0")}</span>;
}
