"use client";

import { useEffect, useState } from "react";
import { ReservationRow } from "@/components/StaffRows";
import { Container, Empty, Input, Notice, PageLoading } from "@/components/ui";
import { useResource } from "@/lib/hooks";
import type { Paginated, StaffReservation } from "@/lib/types";

const SCOPES: [string, string][] = [["", "Semua"], ["arrivals_today", "Datang hari ini"], ["in_house", "Sedang menginap"], ["departures_today", "Pulang hari ini"], ["upcoming", "Akan datang"]];

export default function StaffReservations() {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [scope, setScope] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => { const t = setTimeout(() => { setSearch(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const { data, error, loading } = useResource<Paginated<StaffReservation>>("/receptionist/reservations/", { search, scope, page });

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Reservasi</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-[1fr_auto] sm:items-center">
        <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari kode booking, nama, email, atau telepon" aria-label="Cari reservasi" />
        <div role="tablist" aria-label="Filter" className="flex flex-wrap gap-2">
          {SCOPES.map(([v, label]) => (
            <button key={v} role="tab" aria-selected={scope === v} onClick={() => { setScope(v); setPage(1); }}
              className="rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 ring-inset ring-mist aria-selected:bg-ink aria-selected:text-white aria-selected:ring-ink">{label}</button>
          ))}
        </div>
      </div>
      <div className="mt-6" aria-live="polite">
        {loading && !data && <PageLoading />}
        {error && <Notice tone="error">{error.message}</Notice>}
        {data?.results.length === 0 && <Empty title="Tidak ada reservasi yang cocok">Ubah kata kunci atau filter.</Empty>}
        {data && data.results.length > 0 && <ul className="rounded-lg bg-white ring-1 ring-mist">{data.results.map((r) => <ReservationRow key={r.id} r={r} />)}</ul>}
        {data && (data.next || data.previous) && (
          <div className="flex items-center justify-between pt-4">
            <button disabled={!data.previous} onClick={() => setPage((p) => p - 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Sebelumnya</button>
            <span className="text-slate">Halaman {page} · {data.count} reservasi</span>
            <button disabled={!data.next} onClick={() => setPage((p) => p + 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Berikutnya</button>
          </div>
        )}
      </div>
    </Container>
  );
}
