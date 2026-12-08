"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

export interface Resource<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  reload: () => Promise<void>;
}

/** GET sederhana dengan pembatalan saat unmount/ganti path. path = null berarti belum dimuat. */
export function useResource<T>(path: string | null, query?: Record<string, string | number | undefined | null>): Resource<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(path !== null);
  const key = path === null ? null : path + "?" + JSON.stringify(query ?? {});
  const ctl = useRef<AbortController | null>(null);

  const run = useCallback(async () => {
    if (path === null) return;
    ctl.current?.abort();
    const c = (ctl.current = new AbortController());
    setLoading(true);
    try {
      const res = await api<T>(path, { query, signal: c.signal });
      if (!c.signal.aborted) { setData(res); setError(null); }
    } catch (e) {
      if (c.signal.aborted) return;
      setError(e instanceof ApiError ? e : new ApiError(0, "error", "Terjadi kesalahan."));
    } finally {
      if (!c.signal.aborted) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  useEffect(() => { void run(); return () => ctl.current?.abort(); }, [run]);
  return { data, error, loading, reload: run };
}
