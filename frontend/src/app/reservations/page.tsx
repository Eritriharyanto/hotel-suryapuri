"use client";

import Link from "next/link";
import { useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { Container, Empty, LinkButton, Notice, PageLoading, ReservationBadge } from "@/components/ui";
import { formatDate, rupiah } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { Paginated, Reservation } from "@/lib/types";

const FILTERS: [string, string][] = [["", "Semua"], ["waiting_payment", "Menunggu bayar"], ["confirmed", "Terkonfirmasi"], ["checked_out", "Selesai"], ["cancelled", "Dibatalkan"]];

function List() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, loading } = useResource<Paginated<Reservation>>("/reservations/", { status, page });

  return (
    <Container className="py-10">
      <h1 className="text-4xl sm:text-5xl">Reservasi saya</h1>
      <div role="tablist" aria-label="Filter status" className="mt-6 flex flex-wrap gap-2">
        {FILTERS.map(([v, label]) => (
          <button key={v} role="tab" aria-selected={status === v} onClick={() => { setStatus(v); setPage(1); }}
            className="rounded-full px-4 py-1.5 font-medium ring-1 ring-inset ring-mist aria-selected:bg-ink aria-selected:text-white aria-selected:ring-ink">
            {label}
          </button>
        ))}
      </div>
      <div className="mt-6 space-y-4" aria-live="polite">
        {loading && !data && <PageLoading />}
        {error && <Notice tone="error" title="Reservasi belum bisa dimuat">{error.message}</Notice>}
        {data?.results.length === 0 && (
          <Empty title={status ? "Tidak ada reservasi dengan status ini" : "Belum ada reservasi"} action={<LinkButton href="/rooms">Cari kamar</LinkButton>}>
            {status ? "Coba filter lain." : "Reservasi yang Anda buat akan muncul di sini."}
          </Empty>
        )}
        {data?.results.map((r) => (
          <article key={r.id} className="grid gap-3 rounded-lg bg-white p-5 ring-1 ring-mist sm:grid-cols-[1fr_auto] sm:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-xl"><Link href={`/reservations/${r.id}`} className="hover:underline">{r.reservation_code}</Link></h2>
                <ReservationBadge status={r.status} />
              </div>
              <p className="mt-1 font-medium">{formatDate(r.check_in_date)} – {formatDate(r.check_out_date)} · {r.nights} malam</p>
              <p className="text-slate">{[...new Set(r.rooms.map((x) => x.room_type))].join(", ")}</p>
            </div>
            <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
              <p className="font-display text-xl font-bold">{rupiah(r.total_price)}</p>
              {r.status === "waiting_payment" ? <LinkButton href={`/payment/${r.id}`} className="!py-2">Bayar</LinkButton> : <Link href={`/reservations/${r.id}`} className="font-semibold underline">Detail</Link>}
            </div>
          </article>
        ))}
        {data && (data.next || data.previous) && (
          <div className="flex items-center justify-between pt-2">
            <button disabled={!data.previous} onClick={() => setPage((p) => p - 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Sebelumnya</button>
            <span className="text-slate">Halaman {page}</span>
            <button disabled={!data.next} onClick={() => setPage((p) => p + 1)} className="font-semibold underline disabled:opacity-40 disabled:no-underline">Berikutnya</button>
          </div>
        )}
      </div>
    </Container>
  );
}
export default function ReservationsPage() { return <RequireAuth><List /></RequireAuth>; }
