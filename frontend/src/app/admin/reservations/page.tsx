"use client";

import { useEffect, useState } from "react";
import { Pills } from "@/components/admin";
import { ReservationRow } from "@/components/StaffRows";
import { Container, Empty, Input, Notice, PageLoading } from "@/components/ui";
import { useResource } from "@/lib/hooks";
import type { Paginated, StaffReservation } from "@/lib/types";

const STATUSES: [string, string][] = [["", "Semua"], ["waiting_payment", "Menunggu bayar"], ["confirmed", "Terkonfirmasi"], ["checked_in", "Menginap"], ["checked_out", "Selesai"], ["cancelled", "Dibatalkan"], ["expired", "Kedaluwarsa"], ["no_show", "No-show"]];

export default function AdminReservations() {
  const [q, setQ] = useState(""); const [search, setSearch] = useState("");
  const [status, setStatus] = useState(""); const [page, setPage] = useState(1);
  useEffect(() => { const t = setTimeout(() => { setSearch(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const { data, error, loading } = useResource<Paginated<StaffReservation>>("/receptionist/reservations/", { search, status, page });
  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Reservasi</h1>
      <div className="mt-6 space-y-4">
        <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari kode booking, nama, email, atau telepon" aria-label="Cari reservasi" className="max-w-md" />
        <Pills label="Status" options={STATUSES} value={status} onChange={(v) => { setStatus(v); setPage(1); }} />
      </div>
      <div className="mt-6" aria-live="polite">
        {loading && !data && <PageLoading />}
        {error && <Notice tone="error">{error.message}</Notice>}
        {data?.results.length === 0 && <Empty title="Tidak ada reservasi yang cocok" />}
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
