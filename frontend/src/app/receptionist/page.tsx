"use client";

import Link from "next/link";
import { useEffect } from "react";
import { ReservationRow } from "@/components/StaffRows";
import { Container, Empty, LinkButton, Notice, PageLoading, roomStatusLabel } from "@/components/ui";
import { formatDateLong } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { Dashboard, Paginated, RoomStatus, StaffReservation } from "@/lib/types";

const ORDER: RoomStatus[] = ["occupied", "cleaning", "unavailable", "available"];
const BAR: Record<RoomStatus, string> = { occupied: "bg-ink", cleaning: "bg-saffron", unavailable: "bg-danger", available: "bg-ok" };

function useList(scope: string) {
  return useResource<Paginated<StaffReservation>>("/receptionist/reservations/", { scope, page_size: 50 });
}

export default function ReceptionistHome() {
  const dash = useResource<Dashboard>("/receptionist/dashboard/");
  const arrivals = useList("arrivals_today");
  const late = useList("late_arrivals");
  const departures = useList("departures_today");
  const overdue = useList("overdue_departures");

  const reloads = [dash.reload, arrivals.reload, late.reload, departures.reload, overdue.reload];
  const [r1, r2, r3, r4, r5] = reloads;
  useEffect(() => {  // papan operasional: segarkan tiap menit
    const t = setInterval(() => { if (document.visibilityState === "visible") [r1, r2, r3, r4, r5].forEach((f) => void f()); }, 60_000);
    return () => clearInterval(t);
  }, [r1, r2, r3, r4, r5]);

  const d = dash.data;
  if (dash.loading && !d) return <PageLoading />;
  if (dash.error || !d) return <Container className="py-10"><Notice tone="error" title="Dasbor belum bisa dimuat">{dash.error?.message}</Notice></Container>;

  const occupiedPct = d.rooms.total ? Math.round((d.rooms.occupied / d.rooms.total) * 100) : 0;
  return (
    <Container className="py-8">
      <p className="text-slate">{formatDateLong(d.date)}</p>
      <h1 className="text-4xl sm:text-5xl">Hari ini di hotel</h1>

      <section aria-label="Okupansi kamar" className="mt-6 rounded-lg bg-white p-5 ring-1 ring-mist">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="font-display text-2xl font-bold">{d.rooms.occupied} dari {d.rooms.total} kamar terisi <span className="text-slate">({occupiedPct}%)</span></p>
          <p className="text-slate">{d.in_house_guests} tamu menginap · {d.new_reservations_today} reservasi baru hari ini</p>
        </div>
        <div className="mt-4 flex h-4 overflow-hidden rounded-full bg-mist" role="img"
          aria-label={ORDER.map((s) => `${roomStatusLabel(s)} ${d.rooms[s]}`).join(", ")}>
          {ORDER.map((s) => d.rooms[s] > 0 && <span key={s} className={BAR[s]} style={{ width: `${(d.rooms[s] / d.rooms.total) * 100}%` }} />)}
        </div>
        <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">
          {ORDER.map((s) => <li key={s} className="flex items-center gap-2"><span className={`h-3 w-3 rounded-sm ${BAR[s]}`} />{roomStatusLabel(s)} <strong>{d.rooms[s]}</strong></li>)}
        </ul>
      </section>

      <div className="mt-8 grid gap-8 lg:grid-cols-2">
        <section>
          <div className="mb-3 flex items-end justify-between gap-3">
            <h2 className="text-2xl">Kedatangan <span className="text-slate">{d.arrivals_today}</span></h2>
            <LinkButton href="/receptionist/check-in" className="!py-1.5">Check-in</LinkButton>
          </div>
          {late.data && late.data.results.length > 0 && (
            <div className="mb-3"><Notice tone="warn" title={`${late.data.results.length} tamu terlambat datang`}>Tanggal check-in sudah lewat, tamu belum check-in.</Notice>
              <ul className="mt-2 rounded-lg bg-white ring-1 ring-mist">{late.data.results.map((r) => <ReservationRow key={r.id} r={r} />)}</ul></div>
          )}
          {arrivals.data && arrivals.data.results.length === 0 ? <Empty title="Tidak ada kedatangan menunggu">Semua tamu hari ini sudah check-in{d.arrivals_tomorrow ? `. Besok ada ${d.arrivals_tomorrow} kedatangan.` : "."}</Empty> : (
            <ul className="rounded-lg bg-white ring-1 ring-mist">{arrivals.data?.results.map((r) => <ReservationRow key={r.id} r={r} />)}</ul>
          )}
        </section>

        <section>
          <div className="mb-3 flex items-end justify-between gap-3">
            <h2 className="text-2xl">Keberangkatan <span className="text-slate">{d.departures_today}</span></h2>
            <LinkButton href="/receptionist/check-out" variant="ink" className="!py-1.5">Check-out</LinkButton>
          </div>
          {overdue.data && overdue.data.results.length > 0 && (
            <div className="mb-3"><Notice tone="error" title={`${overdue.data.results.length} tamu melewati jadwal check-out`}>Hubungi tamu atau proses check-out.</Notice>
              <ul className="mt-2 rounded-lg bg-white ring-1 ring-mist">{overdue.data.results.map((r) => <ReservationRow key={r.id} r={r} />)}</ul></div>
          )}
          {departures.data && departures.data.results.length === 0 ? <Empty title="Tidak ada keberangkatan hari ini" /> : (
            <ul className="rounded-lg bg-white ring-1 ring-mist">{departures.data?.results.map((r) => <ReservationRow key={r.id} r={r} />)}</ul>
          )}
        </section>
      </div>
      <p className="mt-8 text-sm text-slate">Papan ini diperbarui otomatis tiap menit. <Link href="/receptionist/rooms" className="font-semibold underline">Lihat status semua kamar</Link></p>
    </Container>
  );
}
