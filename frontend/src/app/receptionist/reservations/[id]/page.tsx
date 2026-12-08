"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { config } from "@/lib/config";
import { Button, Container, Field, Input, Modal, Notice, PageLoading, ReservationBadge, RoomChip, Select, Textarea, paymentLabels } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatDateTime, rupiah, todayIso } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { StaffReservationDetail, StaffRoom, StaffRoomLink } from "@/lib/types";

const ID_TYPES: [string, string][] = [["ktp", "KTP"], ["passport", "Paspor"], ["sim", "SIM"]];
const statusText: Record<string, string> = {
  waiting_payment: "Menunggu pembayaran", confirmed: "Terkonfirmasi", checked_in: "Check-in", checked_out: "Check-out",
  cancelled: "Dibatalkan", expired: "Kedaluwarsa", no_show: "Tidak datang",
};

function CheckInPanel({ r, reload }: { r: StaffReservationDetail; reload: () => Promise<void> }) {
  const { user } = useAuth();
  const [f, setF] = useState({ identity_type: "ktp", identity_number: "", notes: "", override_reason: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const blockers = r.check_in_blockers;
  const early = blockers.some((b) => b.code === "early");
  const hard = blockers.filter((b) => b.code !== "early");
  const isAdmin = user?.role === "admin";
  const canSubmit = hard.length === 0 && (!early || isAdmin);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setGeneral(null);
    try {
      await api("/receptionist/check-in/", { method: "POST", body: { reservation_id: r.id, ...f, override_reason: early ? f.override_reason : "" } });
      await reload();
    } catch (err) {
      if (err instanceof ApiError) { setErrors(err.fields); setGeneral(Object.keys(err.fields).length ? null : err.message); } else setGeneral("Terjadi kesalahan.");
    } finally { setBusy(false); }
  }

  return (
    <form onSubmit={submit} className="space-y-4 rounded-lg bg-white p-5 ring-2 ring-saffron">
      <h2 className="text-2xl">Check-in tamu</h2>
      {hard.map((b) => <Notice key={b.code} tone="error">{b.message}</Notice>)}
      {early && !isAdmin && <Notice tone="warn" title="Check-in lebih awal">Dijadwalkan {formatDate(r.check_in_date)}. Perlu persetujuan admin: minta admin memproses check-in ini.</Notice>}
      {early && isAdmin && <Notice tone="warn" title="Check-in lebih awal">Dijadwalkan {formatDate(r.check_in_date)}. Sebagai admin Anda dapat mengizinkan dengan alasan tertulis.</Notice>}
      {general && <Notice tone="error">{general}</Notice>}
      <p className="text-sm text-slate">Cocokkan nama pada identitas dengan nama tamu: <strong>{r.guest_name}</strong>.</p>
      <div className="grid gap-4 sm:grid-cols-[10rem_1fr]">
        <Field label="Jenis identitas" error={errors.identity_type}>{(p) => <Select {...p} value={f.identity_type} onChange={(e) => setF({ ...f, identity_type: e.target.value })}>{ID_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}</Field>
        <Field label="Nomor identitas" error={errors.identity_number} hint="Disimpan terenkripsi; hanya 4 digit terakhir yang tampil setelahnya.">
          {(p) => <Input {...p} required autoComplete="off" inputMode="text" value={f.identity_number} onChange={(e) => setF({ ...f, identity_number: e.target.value })} />}
        </Field>
      </div>
      {early && isAdmin && <Field label="Alasan override" error={errors.override_reason}>{(p) => <Input {...p} required maxLength={200} value={f.override_reason} onChange={(e) => setF({ ...f, override_reason: e.target.value })} />}</Field>}
      <Field label="Catatan (opsional)">{(p) => <Textarea {...p} rows={2} maxLength={1000} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} />}</Field>
      <Button type="submit" loading={busy} disabled={!canSubmit} className="w-full !py-3">Check-in sekarang</Button>
    </form>
  );
}

function CheckOutPanel({ r, reload }: { r: StaffReservationDetail; reload: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const today = todayIso();
  async function go() {
    setBusy(true); setErr(null);
    try { await api("/receptionist/check-out/", { method: "POST", body: { reservation_id: r.id, notes } }); setOpen(false); await reload(); }
    catch (e) { setErr(e instanceof ApiError ? e.message : "Terjadi kesalahan."); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-3 rounded-lg bg-white p-5 ring-2 ring-ink">
      <h2 className="text-2xl">Tamu sedang menginap</h2>
      <p className="text-slate">Jadwal pulang {formatDate(r.check_out_date)}{r.check_out_date < today ? " (sudah lewat)" : r.check_out_date === today ? " (hari ini)" : ""}.</p>
      <Button variant="ink" className="w-full !py-3" onClick={() => setOpen(true)}>Check-out</Button>
      <Modal open={open} onClose={() => setOpen(false)} title="Check-out tamu?">
        {r.check_out_date > today && <Notice tone="warn">Jadwal pulang masih {formatDate(r.check_out_date)}. Malam tersisa dilepas dan kamar dapat dipesan lagi.</Notice>}
        <Field label="Catatan (opsional)">{(p) => <Textarea {...p} rows={2} maxLength={1000} value={notes} onChange={(e) => setNotes(e.target.value)} />}</Field>
        {err && <Notice tone="error">{err}</Notice>}
        <div className="flex justify-end gap-3"><Button variant="quiet" onClick={() => setOpen(false)}>Batal</Button><Button variant="ink" loading={busy} onClick={() => void go()}>Ya, check-out</Button></div>
      </Modal>
    </div>
  );
}

function NoShowButton({ r, reload }: { r: StaffReservationDetail; reload: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function go() {
    setBusy(true); setErr(null);
    try { await api(`/receptionist/reservations/${r.id}/no-show/`, { method: "POST" }); setOpen(false); await reload(); }
    catch (e) { setErr(e instanceof ApiError ? e.message : "Terjadi kesalahan."); } finally { setBusy(false); }
  }
  return (
    <>
      <Button variant="quiet" onClick={() => setOpen(true)}>Tandai tidak datang</Button>
      <Modal open={open} onClose={() => setOpen(false)} title="Tandai tamu tidak datang?">
        <p>Kamar akan dilepas. Pembayaran tidak dikembalikan otomatis (sesuai kebijakan pembatalan 0% saat tidak datang); admin dapat memproses refund manual bila perlu.</p>
        {err && <Notice tone="error">{err}</Notice>}
        <div className="flex justify-end gap-3"><Button variant="quiet" onClick={() => setOpen(false)}>Batal</Button><Button variant="danger" loading={busy} onClick={() => void go()}>Ya, tandai</Button></div>
      </Modal>
    </>
  );
}

function ReassignButton({ r, link, reload }: { r: StaffReservationDetail; link: StaffRoomLink; reload: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const rooms = useResource<StaffRoom[]>(open ? "/receptionist/rooms/" : null, { room_type: link.room_type_id });
  const [to, setTo] = useState("");
  const [reason, setReason] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const options = rooms.data?.filter((x) => x.id !== link.room_id && x.status !== "unavailable") ?? [];

  async function go() {
    setBusy(true); setErr(null);
    try { await api(`/receptionist/reservations/${r.id}/reassign-room/`, { method: "POST", body: { from_room: link.room_id, to_room: Number(to), reason } }); setOpen(false); await reload(); }
    catch (e) { setErr(e instanceof ApiError ? e.message : "Terjadi kesalahan."); } finally { setBusy(false); }
  }
  return (
    <>
      <button onClick={() => setOpen(true)} className="text-sm font-semibold underline">Pindah kamar</button>
      <Modal open={open} onClose={() => setOpen(false)} title={`Pindahkan dari kamar ${link.room_number}`}>
        <p className="text-slate">Hanya ke kamar bertipe {link.room_type}, harga tidak berubah.{r.status === "checked_in" ? " Kamar tujuan harus berstatus tersedia." : ""}</p>
        <Field label="Kamar tujuan">{(p) => (
          <Select {...p} value={to} onChange={(e) => setTo(e.target.value)}>
            <option value="">Pilih kamar…</option>
            {options.map((x) => <option key={x.id} value={x.id}>{x.room_number}, {x.status === "available" ? "tersedia" : x.status === "occupied" ? "terisi saat ini" : "sedang dibersihkan"}</option>)}
          </Select>)}
        </Field>
        <Field label="Alasan (opsional)">{(p) => <Input {...p} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
        {err && <Notice tone="error">{err}</Notice>}
        <div className="flex justify-end gap-3"><Button variant="quiet" onClick={() => setOpen(false)}>Batal</Button><Button loading={busy} disabled={!to} onClick={() => void go()}>Pindahkan</Button></div>
      </Modal>
    </>
  );
}

export default function StaffReservationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: r, error, loading, reload } = useResource<StaffReservationDetail>(`/receptionist/reservations/${id}/`);
  if (loading && !r) return <PageLoading />;
  if (error || !r) {
    return <Container className="py-10"><Notice tone="error" title={error?.status === 404 ? "Reservasi tidak ditemukan" : "Reservasi belum bisa dimuat"}>{error?.message}</Notice>
      <p className="mt-6"><Link href="/receptionist/reservations" className="font-semibold underline">Kembali ke daftar</Link></p></Container>;
  }
  const today = todayIso();
  const active = r.rooms.filter((x) => x.is_active);
  const canMove = r.status === "confirmed" || r.status === "checked_in";
  const reloadAsync = async () => { await reload(); };

  return (
    <Container className="py-8">
      <p className="mb-3 text-sm"><Link href="/receptionist/reservations" className="underline">Reservasi</Link> / {r.reservation_code}</p>
      <div className="flex flex-wrap items-center gap-4"><h1 className="text-4xl sm:text-5xl">{r.guest_name}</h1><ReservationBadge status={r.status} /></div>
      <p className="mt-1 text-slate">{r.reservation_code} · {formatDate(r.check_in_date)} – {formatDate(r.check_out_date)} · {r.nights} malam · {r.guest_count} tamu</p>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_26rem]">
        <div className="order-2 space-y-8 lg:order-1">
          <section>
            <h2 className="text-2xl">Kamar</h2>
            <ul className="mt-3 divide-y divide-mist rounded-lg bg-white ring-1 ring-mist">
              {(active.length ? active : r.rooms).map((x) => (
                <li key={x.room_id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <span className="flex items-center gap-3"><strong className="font-display text-xl">{x.room_number}</strong> {x.room_type} · {x.guests} tamu {x.is_active && <RoomChip status={x.room_status} />}</span>
                  {canMove && x.is_active && <ReassignButton r={r} link={x} reload={reloadAsync} />}
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="text-2xl">Kontak tamu</h2>
            <p className="mt-2">{r.guest_email}{r.guest_phone ? ` · ${r.guest_phone}` : ""}</p>
            {r.notes && <p className="mt-2 max-w-[60ch] rounded-lg bg-white px-4 py-3 ring-1 ring-mist">“{r.notes}”</p>}
          </section>
          <section>
            <h2 className="text-2xl">Pembayaran</h2>
            <p className="mt-2">Total <strong>{rupiah(r.total_price)}</strong> · {r.payment ? <>{paymentLabels[r.payment.status]}{r.payment.payment_method ? ` via ${r.payment.payment_method.replace(/_/g, " ")}` : ""}{r.payment.paid_at ? `, ${formatDateTime(r.payment.paid_at)}` : ""}</> : "belum ada pembayaran"}</p>
            {r.payment?.status === "paid" && <p className="mt-2"><a className="font-semibold underline" target="_blank" rel="noopener" href={`${config.apiUrl}/receptionist/reservations/${r.id}/receipt/`}>Unduh receipt PDF</a></p>}
          </section>
          {(r.check_in_info || r.check_out_info) && (
            <section>
              <h2 className="text-2xl">Catatan menginap</h2>
              <dl className="mt-3 grid gap-3 rounded-lg bg-white p-4 ring-1 ring-mist sm:grid-cols-2">
                {r.check_in_info && <>
                  <div><dt className="text-sm text-slate">Check-in</dt><dd className="font-semibold">{formatDateTime(r.check_in_info.check_in_at)} oleh {r.check_in_info.receptionist}</dd></div>
                  <div><dt className="text-sm text-slate">Identitas</dt><dd className="font-semibold">{r.check_in_info.identity_type.toUpperCase()} {r.check_in_info.identity_masked}</dd></div>
                  {r.check_in_info.early_override_reason && <div className="sm:col-span-2"><dt className="text-sm text-slate">Alasan check-in lebih awal (admin)</dt><dd>{r.check_in_info.early_override_reason}</dd></div>}
                  {r.check_in_info.notes && <div className="sm:col-span-2"><dt className="text-sm text-slate">Catatan check-in</dt><dd>{r.check_in_info.notes}</dd></div>}
                </>}
                {r.check_out_info && <>
                  <div><dt className="text-sm text-slate">Check-out</dt><dd className="font-semibold">{formatDateTime(r.check_out_info.check_out_at)} oleh {r.check_out_info.receptionist}</dd></div>
                  {r.check_out_info.notes && <div><dt className="text-sm text-slate">Catatan check-out</dt><dd>{r.check_out_info.notes}</dd></div>}
                </>}
              </dl>
            </section>
          )}
          <section>
            <h2 className="text-2xl">Riwayat status</h2>
            <ol className="mt-3 space-y-2">
              {[...r.history].reverse().map((h, i) => (
                <li key={i} className="rounded-lg bg-white px-4 py-2 text-sm ring-1 ring-mist">
                  <strong>{statusText[h.to_status] ?? h.to_status}</strong>{h.from_status ? <span className="text-slate"> dari {statusText[h.from_status] ?? h.from_status}</span> : null} · {h.actor}
                  <span className="block text-slate">{formatDateTime(h.created_at)}{h.reason ? ` · ${h.reason}` : ""}</span>
                </li>
              ))}
            </ol>
          </section>
        </div>

        <aside className="order-1 space-y-4 lg:order-2 lg:self-start">
          {r.status === "confirmed" && <CheckInPanel r={r} reload={reloadAsync} />}
          {r.status === "confirmed" && r.check_in_date < today && <NoShowButton r={r} reload={reloadAsync} />}
          {r.status === "checked_in" && <CheckOutPanel r={r} reload={reloadAsync} />}
          {r.status === "waiting_payment" && <Notice tone="warn" title="Belum dibayar">Check-in baru bisa dilakukan setelah pembayaran terverifikasi.</Notice>}
          {["checked_out", "cancelled", "expired", "no_show"].includes(r.status) && <Notice tone="info">Reservasi ini sudah selesai atau tidak aktif; tidak ada tindakan yang tersedia.</Notice>}
        </aside>
      </div>
    </Container>
  );
}
