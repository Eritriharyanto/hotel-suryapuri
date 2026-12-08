"use client";

import Link from "next/link";
import { useState } from "react";
import { Button, Container, Notice, PageLoading, RoomChip, roomStatusLabel } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { RoomStatus, StaffRoom } from "@/lib/types";

const FILTERS: [string, string][] = [["", "Semua"], ["available", "Tersedia"], ["occupied", "Terisi"], ["cleaning", "Dibersihkan"], ["unavailable", "Tidak tersedia"]];
const REASONS: Record<string, string> = { manual: "dinonaktifkan staf", booked: "sudah dipesan", blocked: "diblokir" };

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function RoomsBoard() {
  const [status, setStatus] = useState("");
  const [date, setDate] = useState(todayIso());
  const { data, error, loading, reload } = useResource<StaffRoom[]>("/receptionist/rooms/", { status, date });
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  async function setRoom(room: StaffRoom, to: RoomStatus) {
    setBusyId(room.id); setMsg(null);
    try {
      await api(`/receptionist/rooms/${room.id}/status/`, { method: "PATCH", body: { status: to } });
      setMsg({ tone: "success", text: `Kamar ${room.room_number} sekarang "${roomStatusLabel(to)}".` });
      await reload();
    } catch (e) { setMsg({ tone: "error", text: e instanceof ApiError ? e.message : "Terjadi kesalahan." }); }
    finally { setBusyId(null); }
  }

  const groups = new Map<string, StaffRoom[]>();
  data?.forEach((r) => groups.set(r.room_type, [...(groups.get(r.room_type) ?? []), r]));

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Status kamar</h1>
      <p className="mt-3 max-w-[70ch] text-slate">Jumlah kamar tetap. Anda hanya mengatur kamar menjadi <strong>Tersedia</strong> atau <strong>Tidak tersedia</strong>. Kamar yang sudah habis dipesan pada suatu tanggal otomatis tampil Tidak tersedia untuk tanggal itu.</p>
      <div className="mt-6 flex flex-wrap items-end gap-4">
        <label className="text-sm font-semibold">Lihat untuk malam tanggal
          <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} className="mt-1 block rounded-md border border-mist bg-white px-3 py-2 font-normal" />
        </label>
        <div role="tablist" aria-label="Filter status" className="flex flex-wrap gap-2">
          {FILTERS.map(([v, label]) => (
            <button key={v} role="tab" aria-selected={status === v} onClick={() => setStatus(v)}
              className="rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 ring-inset ring-mist aria-selected:bg-ink aria-selected:text-white aria-selected:ring-ink">{label}</button>
          ))}
        </div>
      </div>
      <div className="mt-4 space-y-3" aria-live="polite">{msg && <Notice tone={msg.tone}>{msg.text}</Notice>}{error && <Notice tone="error">{error.message}</Notice>}</div>
      {loading && !data && <PageLoading />}
      {[...groups.entries()].map(([type, rooms]) => (
        <section key={type} className="mt-8">
          <h2 className="mb-3 text-2xl">{type} <span className="text-base text-slate">({rooms.filter((r) => r.date_status === "available").length}/{rooms.length} tersedia pada {formatDate(date)})</span></h2>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {rooms.map((r) => (
              <li key={r.id} className="flex flex-col gap-2 rounded-lg bg-white p-4 ring-1 ring-mist">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-display text-2xl font-bold">Kamar {r.room_number}</p>
                  <RoomChip status={r.status} />
                </div>
                <p className="text-sm">
                  {formatDate(date)}: <strong>{r.date_status === "available" ? "Tersedia" : "Tidak tersedia"}</strong>
                  {r.date_status === "unavailable" && r.date_reason ? <span className="text-slate"> ({REASONS[r.date_reason] ?? r.date_reason})</span> : null}
                </p>
                {r.current_stay && <p className="text-sm">Tamu: <Link className="font-semibold underline" href={`/receptionist/reservations/${r.current_stay.reservation_id}`}>{r.current_stay.guest_name}</Link>, pulang {formatDate(r.current_stay.check_out_date)}</p>}
                {!r.current_stay && r.next_arrival && <p className="text-sm text-slate">Berikutnya: {r.next_arrival.guest_name}, {formatDate(r.next_arrival.check_in_date)}</p>}
                <div className="mt-auto flex flex-wrap gap-2 pt-1">
                  {r.status === "cleaning" && <Button className="!py-1.5" loading={busyId === r.id} onClick={() => void setRoom(r, "available")}>Sudah bersih</Button>}
                  {r.status !== "unavailable" && r.status !== "occupied" && <Button variant="quiet" className="!py-1.5" loading={busyId === r.id} onClick={() => void setRoom(r, "unavailable")}>Set tidak tersedia</Button>}
                  {r.status === "unavailable" && <Button className="!py-1.5" loading={busyId === r.id} onClick={() => void setRoom(r, "available")}>Set tersedia</Button>}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </Container>
  );
}
