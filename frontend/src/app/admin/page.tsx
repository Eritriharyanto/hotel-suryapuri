"use client";

import Link from "next/link";
import { Container, Notice, PageLoading, paymentLabels } from "@/components/ui";
import { useResource } from "@/lib/hooks";
import { formatDateLong, rupiah } from "@/lib/format";
import type { AdminDashboard } from "@/lib/types";

function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="rounded-lg bg-white p-5 ring-1 ring-mist">
      <p className="text-sm text-slate">{label}</p>
      <p className="mt-1 font-display text-3xl font-bold">{value}</p>
      {hint && <p className="mt-1 text-sm text-slate">{hint}</p>}
    </div>
  );
}

export default function AdminHome() {
  const { data: d, error, loading } = useResource<AdminDashboard>("/admin/dashboard/");
  if (loading && !d) return <PageLoading />;
  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Ringkasan</h1>
      {d && <p className="mt-1 text-slate">{formatDateLong(d.date)}</p>}
      {error && <div className="mt-6"><Notice tone="error">{error.message}</Notice></div>}
      {d && (
        <>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Reservasi hari ini" value={d.reservations_today} hint={`${d.reservations_total} reservasi seluruhnya`} />
            <Stat label="Check-in hari ini" value={d.check_ins_today} />
            <Stat label="Check-out hari ini" value={d.check_outs_today} />
            <Stat label="Pendapatan hari ini" value={rupiah(d.revenue_today)} hint={`${rupiah(d.revenue_month)} bulan ini (bruto)`} />
          </div>

          <div className="mt-10 grid gap-8 lg:grid-cols-2">
            <section aria-labelledby="kamar">
              <h2 id="kamar" className="text-2xl">Kamar ({d.rooms.total})</h2>
              <ul className="mt-4 grid grid-cols-2 gap-3">
                {[["Tersedia", d.rooms.available], ["Terisi", d.rooms.occupied], ["Dibersihkan", d.rooms.cleaning], ["Tidak tersedia", d.rooms.unavailable]].map(([l, v]) => (
                  <li key={l} className="rounded-lg bg-white p-4 ring-1 ring-mist"><span className="font-display text-2xl font-bold">{v}</span> <span className="text-slate">{l}</span></li>
                ))}
              </ul>
            </section>
            <section aria-labelledby="bayar">
              <h2 id="bayar" className="text-2xl">Status pembayaran</h2>
              <ul className="mt-4 grid grid-cols-2 gap-3">
                {Object.entries(d.payments_by_status).map(([s, n]) => (
                  <li key={s} className="rounded-lg bg-white p-4 ring-1 ring-mist"><span className="font-display text-2xl font-bold">{n}</span> <span className="text-slate">{paymentLabels[s as keyof typeof paymentLabels] ?? s}</span></li>
                ))}
              </ul>
              {d.pending_refunds > 0 && (
                <div className="mt-4"><Notice tone="warn" title={`${d.pending_refunds} refund perlu ditangani`}>Refund gagal atau perlu diproses manual. <Link href="/admin/payments" className="font-semibold underline">Buka pembayaran</Link>.</Notice></div>
              )}
            </section>
          </div>
        </>
      )}
    </Container>
  );
}
