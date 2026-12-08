"use client";

import { useState } from "react";
import { ReservationRow } from "@/components/StaffRows";
import { Button, Container, Empty, Field, Modal, Notice, PageLoading, Textarea } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { Paginated, StaffReservation } from "@/lib/types";

export default function CheckOutPage() {
  const { data, error, loading, reload } = useResource<Paginated<StaffReservation>>("/receptionist/reservations/", { scope: "in_house", ordering: "check_out_date", page_size: 100 });
  const [target, setTarget] = useState<StaffReservation | null>(null);
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const today = todayIso();

  async function confirm() {
    if (!target) return;
    setBusy(true); setErr(null);
    try {
      await api("/receptionist/check-out/", { method: "POST", body: { reservation_id: target.id, notes } });
      setDone(`${target.guest_name} (${target.reservation_code}) sudah check-out. Kamar ditandai "Dibersihkan".`);
      setTarget(null); setNotes(""); void reload();
    } catch (e) { setErr(e instanceof ApiError ? e.message : "Terjadi kesalahan."); }
    finally { setBusy(false); }
  }

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Check-out</h1>
      <p className="mt-2 text-slate">Tamu yang sedang menginap, diurutkan dari jadwal pulang terdekat.</p>
      <div className="mt-6 space-y-4" aria-live="polite">
        {done && <Notice tone="success">{done}</Notice>}
        {loading && !data && <PageLoading />}
        {error && <Notice tone="error">{error.message}</Notice>}
        {data?.results.length === 0 && <Empty title="Tidak ada tamu yang sedang menginap" />}
        {data && data.results.length > 0 && (
          <ul className="rounded-lg bg-white ring-1 ring-mist">
            {data.results.map((r) => (
              <ReservationRow key={r.id} r={r} extra={
                <div className="flex items-center gap-3">
                  <span className={`text-sm font-semibold ${r.check_out_date < today ? "text-danger" : r.check_out_date === today ? "text-ok" : "text-slate"}`}>
                    {r.check_out_date < today ? "Lewat jadwal" : r.check_out_date === today ? "Pulang hari ini" : `Pulang ${formatDate(r.check_out_date)}`}
                  </span>
                  <Button variant="ink" className="!py-1.5" onClick={() => { setTarget(r); setErr(null); }}>Check-out</Button>
                </div>} />
            ))}
          </ul>
        )}
      </div>
      <Modal open={Boolean(target)} onClose={() => setTarget(null)} title="Check-out tamu?">
        {target && (
          <>
            <p><strong>{target.guest_name}</strong> · kamar {target.rooms.map((x) => x.room_number).join(", ")}</p>
            {target.check_out_date > today && <Notice tone="warn">Jadwal pulang {formatDate(target.check_out_date)}. Malam yang tersisa akan dilepas dan kamar dapat dipesan lagi.</Notice>}
            <Field label="Catatan (opsional)">{(p) => <Textarea {...p} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} />}</Field>
            {err && <Notice tone="error">{err}</Notice>}
            <div className="flex justify-end gap-3"><Button variant="quiet" onClick={() => setTarget(null)}>Batal</Button><Button variant="ink" loading={busy} onClick={() => void confirm()}>Ya, check-out</Button></div>
          </>
        )}
      </Modal>
    </Container>
  );
}
