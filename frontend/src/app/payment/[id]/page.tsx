"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Countdown, useRemaining } from "@/components/Countdown";
import { PriceBreakdown } from "@/components/PriceBreakdown";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Container, LinkButton, Notice, PageLoading, ReservationBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { config } from "@/lib/config";
import { formatDate, rupiah } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import { loadSnap } from "@/lib/snap";
import type { Payment, Reservation } from "@/lib/types";

const POLL_MS = 4000;
const SYNC_EVERY = 3; // tiap 3 polling (±12 dtk) minta backend menanyakan status ke gateway

function PaymentFlow() {
  const { id } = useParams<{ id: string }>();
  const { data: reservation, error, loading, reload } = useResource<Reservation>(`/reservations/${id}/`);
  const [payment, setPayment] = useState<Payment | null>(null);
  const [problem, setProblem] = useState<{ title: string; text: string; retry?: boolean } | null>(null);
  const [creating, setCreating] = useState(false);
  const [snapError, setSnapError] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false); // pelanggan sudah menyelesaikan/menutup Snap; menunggu verifikasi server
  const created = useRef(false);
  const left = useRemaining(reservation?.hold_expires_at);

  const createPayment = useCallback(async () => {
    setCreating(true); setProblem(null); setSnapError(null);
    try {
      setPayment(await api<Payment>("/payments/create/", { method: "POST", body: { reservation_id: id } }));
    } catch (e) {
      if (e instanceof ApiError && e.status === 502) setProblem({ title: "Layanan pembayaran sedang bermasalah", text: "Kamar Anda tetap ditahan. Coba lagi sebentar lagi.", retry: true });
      else if (e instanceof ApiError && e.code === "payment_in_progress") setProblem({ title: "Pembayaran sedang disiapkan", text: "Tunggu beberapa detik, lalu coba lagi.", retry: true });
      else setProblem({ title: "Pembayaran belum bisa dimulai", text: e instanceof ApiError ? e.message : "Terjadi kesalahan." });
      void reload();
    } finally { setCreating(false); }
  }, [id, reload]);

  // Buat/ambil transaksi sekali setelah reservasi dimuat dan masih menunggu pembayaran.
  useEffect(() => {
    if (reservation?.status === "waiting_payment" && !created.current) { created.current = true; void createPayment(); }
  }, [reservation?.status, createPayment]);

  // Polling status dari backend (sumber kebenaran). Callback Snap tidak pernah dipakai sebagai bukti lunas.
  const ticks = useRef(0);
  const paymentId = payment?.id;
  const paymentStatus = payment?.status;
  useEffect(() => {
    if (!paymentId || paymentStatus !== "pending") return;
    const t = setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      ticks.current += 1;
      try {
        const next = ticks.current % SYNC_EVERY === 0
          ? await api<Payment>(`/payments/${paymentId}/sync/`, { method: "POST" })
          : await api<Payment>(`/payments/${paymentId}/`);
        setPayment((cur) => (cur && cur.id === next.id ? { ...next, snap_token: next.snap_token ?? cur.snap_token } : next));
        if (next.status !== "pending") { setProcessing(false); void reload(); }
      } catch { /* sementara gagal: coba lagi pada tick berikutnya */ }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [paymentId, paymentStatus, reload]);

  // Waktu bayar habis di sisi klien: muat ulang agar status resmi dari server tampil.
  useEffect(() => { if (left === 0) void reload(); }, [left, reload]);

  async function checkNow() {
    if (!payment) return;
    setProcessing(true);
    try {
      const next = await api<Payment>(`/payments/${payment.id}/sync/`, { method: "POST" });
      setPayment((cur) => ({ ...next, snap_token: next.snap_token ?? cur?.snap_token ?? null }));
      if (next.status !== "pending") { setProcessing(false); void reload(); }
    } catch (e) { setSnapError(e instanceof ApiError ? e.message : "Status belum bisa dicek."); }
  }

  async function pay() {
    if (!payment?.snap_token) return;
    setSnapError(null);
    try {
      const snap = await loadSnap();
      snap.pay(payment.snap_token, {
        onSuccess: () => { setProcessing(true); void checkNow(); },
        onPending: () => { setProcessing(true); void checkNow(); },
        onError: () => setSnapError("Pembayaran tidak berhasil diproses. Coba lagi atau pilih metode lain."),
        onClose: () => { setSnapError("Jendela pembayaran ditutup sebelum selesai. Anda bisa melanjutkan selama waktu belum habis."); void checkNow(); },
      });
    } catch (e) { setSnapError(e instanceof Error ? e.message : "Jendela pembayaran gagal dibuka."); }
  }

  if (loading && !reservation) return <PageLoading />;
  if (error || !reservation) {
    return (
      <Container className="py-16">
        <Notice tone="error" title={error?.status === 404 ? "Reservasi tidak ditemukan" : "Reservasi belum bisa dimuat"}>{error?.message}</Notice>
        <p className="mt-6"><Link href="/reservations" className="font-semibold underline">Reservasi saya</Link></p>
      </Container>
    );
  }

  const r = reservation;
  const paid = payment?.status === "paid" || r.status === "confirmed" || r.status === "checked_in" || r.status === "checked_out";
  const dead = r.status === "cancelled" || r.status === "expired" || r.status === "no_show";
  const fake = config.paymentMode === "fake";

  return (
    <Container className="py-10">
      <div className="grid gap-10 lg:grid-cols-[1fr_24rem]">
        <div className="space-y-6">
          <div>
            <p className="font-medium text-slate">Reservasi {r.reservation_code}</p>
            <h1 className="mt-1 text-4xl sm:text-5xl">{paid ? "Pembayaran diterima" : dead ? "Reservasi tidak aktif" : "Selesaikan pembayaran"}</h1>
          </div>

          {paid && (
            <>
              <Notice tone="success" title="Reservasi Anda terkonfirmasi">Konfirmasi sudah dikirim ke {r.guest_email}. Tunjukkan kode {r.reservation_code} saat check-in.</Notice>
              <div className="flex flex-wrap gap-3"><LinkButton href={`/reservations/${r.id}`}>Lihat reservasi</LinkButton><LinkButton href="/rooms" variant="quiet">Cari kamar lain</LinkButton></div>
            </>
          )}

          {dead && !paid && (
            <>
              <Notice tone={r.status === "expired" ? "warn" : "error"} title={r.status === "expired" ? "Waktu pembayaran habis" : r.status === "cancelled" ? "Reservasi dibatalkan" : "Reservasi tidak dapat dibayar"}>
                {r.status === "expired" ? "Kamar sudah dilepas. Jika pembayaran Anda sempat masuk, kami otomatis mengonfirmasi atau mengembalikan dananya." : "Anda tidak perlu membayar reservasi ini."}
              </Notice>
              <LinkButton href="/rooms">Buat reservasi baru</LinkButton>
            </>
          )}

          {r.status === "waiting_payment" && !paid && (
            <>
              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg bg-ink-deep px-5 py-4 text-white">
                <span>Sisa waktu pembayaran</span>
                {r.hold_expires_at && <Countdown until={r.hold_expires_at} className="font-display text-3xl font-bold text-saffron" />}
              </div>

              {creating && !payment && <PageLoading label="Menyiapkan pembayaran…" />}
              {problem && (
                <Notice tone="error" title={problem.title}>
                  {problem.text}
                  {problem.retry && <div className="mt-3"><Button variant="ink" onClick={() => void createPayment()} loading={creating}>Coba lagi</Button></div>}
                </Notice>
              )}

              {payment?.status === "failed" && (
                <Notice tone="error" title="Pembayaran gagal">Anda bisa mencoba lagi selama waktu belum habis.
                  <div className="mt-3"><Button onClick={() => void createPayment()} loading={creating}>Bayar lagi</Button></div></Notice>
              )}
              {payment?.status === "expired" && (
                <Notice tone="warn" title="Sesi pembayaran kedaluwarsa">Mulai sesi baru untuk melanjutkan.
                  <div className="mt-3"><Button onClick={() => void createPayment()} loading={creating}>Bayar lagi</Button></div></Notice>
              )}

              {payment?.status === "pending" && (
                <section className="space-y-4 rounded-lg bg-white p-6 ring-1 ring-mist">
                  <p className="text-lg">Total yang harus dibayar</p>
                  <p className="font-display text-4xl font-bold">{rupiah(payment.amount)}</p>
                  {fake ? (
                    <Notice tone="warn" title="Mode simulasi pembayaran">
                      Backend memakai gateway palsu untuk development. Jalankan di folder backend:
                      <code className="mt-2 block overflow-x-auto rounded bg-ink-deep px-3 py-2 text-sm text-white">python manage.py dev_simulate_payment {payment.payment_code} settlement</code>
                      Halaman ini otomatis berubah setelah status terdeteksi.
                    </Notice>
                  ) : (
                    <Button onClick={() => void pay()} disabled={!payment.can_pay || !payment.snap_token} className="!py-3.5 text-lg">Pilih metode dan bayar</Button>
                  )}
                  {snapError && <Notice tone="warn">{snapError}</Notice>}
                  {processing && <p role="status" className="flex items-center gap-2 text-slate"><span className="h-3 w-3 animate-pulse rounded-full bg-saffron-deep" /> Menunggu konfirmasi dari penyedia pembayaran. Jangan tutup halaman ini.</p>}
                  <p className="text-sm text-slate">
                    Sudah membayar tetapi halaman belum berubah?{" "}
                    <button onClick={() => void checkNow()} className="font-semibold text-ink underline">Cek status pembayaran</button>
                  </p>
                </section>
              )}
            </>
          )}
        </div>

        <aside className="rounded-lg bg-white p-5 ring-1 ring-mist lg:self-start">
          <div className="mb-4 flex items-center justify-between gap-3"><h2 className="text-xl">Ringkasan</h2><ReservationBadge status={r.status} /></div>
          <p className="font-medium">{formatDate(r.check_in_date)} – {formatDate(r.check_out_date)} · {r.nights} malam</p>
          <ul className="my-3 text-slate">{r.rooms.map((x) => <li key={x.room_number}>{x.room_type}, kamar {x.room_number}</li>)}</ul>
          <PriceBreakdown subtotal={r.subtotal} discount={r.discount} tax={r.tax} taxRate={r.tax_rate} service={r.service_charge} serviceRate={r.service_rate} total={r.total_price} />
        </aside>
      </div>
    </Container>
  );
}

export default function PaymentPage() { return <RequireAuth><PaymentFlow /></RequireAuth>; }
