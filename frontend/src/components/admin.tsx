"use client";

import { useEffect, useState } from "react";
import { Empty, Input, Notice, PageLoading } from "./ui";
import { useResource } from "@/lib/hooks";
import type { Paginated } from "@/lib/types";

export function useDebounced(value: string, ms = 300) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

export interface Column<T> { header: string; cell: (row: T) => React.ReactNode; className?: string }

/** Tabel daftar terpaginasi dengan pencarian opsional. `extra` = query tambahan (filter). */
export function ListTable<T extends { id: string | number }>({ path, columns, searchable = true, extra = {}, empty = "Belum ada data.", reloadKey = 0 }: {
  path: string; columns: Column<T>[]; searchable?: boolean; extra?: Record<string, string>; empty?: string; reloadKey?: number;
}) {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const extraKey = JSON.stringify(extra);
  useEffect(() => setPage(1), [search, extraKey]);
  const { data, error, loading } = useResource<Paginated<T>>(path, { search: search || undefined, page, ...extra, _r: reloadKey });
  return (
    <div className="space-y-4">
      {searchable && <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari…" aria-label="Cari" className="max-w-sm" />}
      <div aria-live="polite">
        {loading && !data && <PageLoading />}
        {error && <Notice tone="error">{error.message}</Notice>}
        {data?.results.length === 0 && <Empty title={empty} />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto rounded-lg bg-white ring-1 ring-mist">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="border-b border-mist text-slate"><tr>{columns.map((c) => <th key={c.header} scope="col" className="px-4 py-3 font-semibold">{c.header}</th>)}</tr></thead>
              <tbody>
                {data.results.map((row) => (
                  <tr key={row.id} className="border-b border-mist/70 last:border-0">
                    {columns.map((c) => <td key={c.header} className={`px-4 py-3 align-top ${c.className ?? ""}`}>{c.cell(row)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && (data.next || data.previous) && (
          <div className="flex items-center justify-between pt-4">
            <button disabled={!data.previous} onClick={() => setPage((p) => p - 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Sebelumnya</button>
            <span className="text-slate">Halaman {page} · {data.count} data</span>
            <button disabled={!data.next} onClick={() => setPage((p) => p + 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Berikutnya</button>
          </div>
        )}
      </div>
    </div>
  );
}

export function Pills({ options, value, onChange, label }: { options: [string, string][]; value: string; onChange: (v: string) => void; label: string }) {
  return (
    <div role="tablist" aria-label={label} className="flex flex-wrap gap-2">
      {options.map(([v, text]) => (
        <button key={v} role="tab" aria-selected={value === v} onClick={() => onChange(v)}
          className="rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 ring-inset ring-mist aria-selected:bg-ink aria-selected:text-white aria-selected:ring-ink">{text}</button>
      ))}
    </div>
  );
}

export function Badge({ tone = "mist", children }: { tone?: "ok" | "warn" | "danger" | "ink" | "mist"; children: React.ReactNode }) {
  const c = { ok: "bg-ok-soft text-[#124b34]", warn: "bg-saffron text-ink-deep", danger: "bg-danger-soft text-[#7d1f24]", ink: "bg-ink text-white", mist: "bg-mist text-ink" }[tone];
  return <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${c}`}>{children}</span>;
}

export function PageHead({ title, action }: { title: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <h1 className="text-4xl sm:text-5xl">{title}</h1>
      {action}
    </div>
  );
}

import { ApiError } from "@/lib/api";

/** Membungkus aksi tulis: status sibuk + error (termasuk error per-field dari validasi backend). */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  async function run<T>(fn: () => Promise<T>): Promise<T | undefined> {
    setBusy(true); setError(null);
    try { return await fn(); }
    catch (e) { setError(e instanceof ApiError ? e : new ApiError(0, "error", "Terjadi kesalahan. Coba lagi.")); return undefined; }
    finally { setBusy(false); }
  }
  return { busy, error, run, fields: error?.fields ?? {} as Record<string, string> };
}
