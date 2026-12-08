"use client";

import { useState } from "react";
import { BarChart } from "@/components/BarChart";
import { Pills } from "@/components/admin";
import { Container, Field, Input, Notice, PageLoading } from "@/components/ui";
import { useResource } from "@/lib/hooks";
import { addDays, formatDate, rupiah, todayIso } from "@/lib/format";
import type { Report } from "@/lib/types";

const PRESETS: [string, string][] = [["today", "Hari ini"], ["week", "Minggu ini"], ["month", "Bulan ini"], ["custom", "Rentang sendiri"]];
const short = (iso: string) => formatDate(iso).replace(/ \d{4}$/, "");

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg bg-white p-5 ring-1 ring-mist">
      <p className="text-sm text-slate">{label}</p>
      <p className="mt-1 font-display text-2xl font-bold sm:text-3xl">{value}</p>
      {hint && <p className="mt-1 text-sm text-slate">{hint}</p>}
    </div>
  );
}

export default function Reports() {
  const [preset, setPreset] = useState("month");
  const [start, setStart] = useState(addDays(todayIso(), -6));
  const [end, setEnd] = useState(todayIso());
  const custom = preset === "custom";
  const ready = !custom || (start && end && end >= start);
  const { data: r, error, loading } = useResource<Report>(ready ? "/admin/reports/" : null, { range: preset, start: custom ? start : undefined, end: custom ? end : undefined });

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Laporan</h1>
      <div className="mt-6 flex flex-wrap items-end gap-4">
        <Pills label="Periode" options={PRESETS} value={preset} onChange={setPreset} />
        {custom && (
          <div className="flex flex-wrap gap-3">
            <Field label="Dari">{(p) => <Input {...p} type="date" value={start} max={end} onChange={(e) => setStart(e.target.value)} />}</Field>
            <Field label="Sampai">{(p) => <Input {...p} type="date" value={end} min={start} max={todayIso()} onChange={(e) => setEnd(e.target.value)} />}</Field>
          </div>
        )}
      </div>
      {custom && !ready && <div className="mt-4"><Notice tone="warn">Tanggal akhir tidak boleh sebelum tanggal awal.</Notice></div>}
      {error && <div className="mt-6"><Notice tone="error">{error.message}</Notice></div>}
      {loading && !r && <PageLoading />}
      {r && (
        <div className="mt-6 space-y-8" aria-live="polite">
          <p className="text-slate">{formatDate(r.range.start)} sampai {formatDate(r.range.end)} ({r.range.days} hari)</p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Pendapatan bersih" value={rupiah(r.totals.revenue_net)} hint={`Bruto ${rupiah(r.totals.revenue_gross)}, refund ${rupiah(r.totals.refunded)}`} />
            <Stat label="Reservasi dibuat" value={String(r.totals.reservations_created)} />
            <Stat label="Okupansi" value={`${r.totals.occupancy_rate}%`} hint={`${r.totals.room_nights_sold} malam-kamar terjual`} />
            <Stat label="Tingkat pembatalan" value={`${r.totals.cancellation_rate}%`} hint={`${r.cancellations.cancelled} batal, ${r.cancellations.expired} kedaluwarsa, ${r.cancellations.no_show} no-show`} />
          </div>
          <BarChart title="Pendapatan bersih per hari" data={r.revenue.map((x) => ({ label: short(x.date), value: x.net }))} format={rupiah} />
          <div className="grid gap-8 lg:grid-cols-2">
            <BarChart title="Reservasi dibuat per hari" data={r.reservations.by_day.map((x) => ({ label: short(x.date), value: x.count }))} />
            <BarChart title="Okupansi per hari" unit="%" max={100} data={r.occupancy.by_day.map((x) => ({ label: short(x.date), value: x.rate }))} />
          </div>
          <div className="grid gap-8 lg:grid-cols-2">
            <section aria-labelledby="pop">
              <h2 id="pop" className="text-2xl">Tipe kamar terlaris</h2>
              {r.popular_room_types.length === 0 ? <p className="mt-3 text-slate">Belum ada malam-kamar terjual pada periode ini.</p> : (
                <ol className="mt-3 divide-y divide-mist rounded-lg bg-white ring-1 ring-mist">
                  {r.popular_room_types.map((p) => <li key={p.room_type} className="flex justify-between px-4 py-3"><span className="font-semibold">{p.room_type}</span><span>{p.room_nights} malam-kamar</span></li>)}
                </ol>
              )}
            </section>
            <section aria-labelledby="metode">
              <h2 id="metode" className="text-2xl">Pembayaran lunas per metode</h2>
              {r.payments.by_method.length === 0 ? <p className="mt-3 text-slate">Belum ada pembayaran lunas pada periode ini.</p> : (
                <ul className="mt-3 divide-y divide-mist rounded-lg bg-white ring-1 ring-mist">
                  {r.payments.by_method.map((m) => <li key={m.method} className="flex justify-between px-4 py-3"><span className="font-semibold">{m.method} <span className="font-normal text-slate">({m.count})</span></span><span>{rupiah(m.amount)}</span></li>)}
                </ul>
              )}
            </section>
          </div>
          <p className="max-w-[70ch] text-sm text-slate">
            Catatan: pendapatan dicatat pada tanggal pembayaran, bukan tanggal menginap. Okupansi memakai jumlah kamar aktif saat ini sebagai pembagi.
          </p>
        </div>
      )}
    </Container>
  );
}
