"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Countdown } from "@/components/Countdown";
import { PriceBreakdown } from "@/components/PriceBreakdown";
import { RequireAuth } from "@/components/RequireAuth";
import { ReviewForm } from "@/components/ReviewForm";
import { Button, Container, LinkButton, Notice, PageLoading, ReservationBadge, paymentLabels } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { config } from "@/lib/config";
import { formatDate, formatDateTime, rupiah } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { CancellationDecision, Reservation } from "@/lib/types";

const refundLabels: Record<string, string> = {
  requested: "Diajukan", processing: "Diproses", completed: "Selesai", failed: "Gagal", manual_required: "Diproses manual oleh tim kami",
};

function CancelDialog({ reservation, onDone }: { reservation: Reservation; onDone: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [decision, setDecision] = useState<CancellationDecision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function open() {
    setError(null); setDecision(null);
    ref.current?.showModal();
    try { setDecision(await api<CancellationDecision>(`/reservations/${reservation.id}/cancellation-preview/`)); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Kebijakan pembatalan belum bisa dimuat."); }
  }
  async function confirm() {
    setBusy(true); setError(null);
    try { await api(`/reservations/${reservation.id}/cancel/`, { method: "POST", body: { reason: "Dibatalkan oleh pelanggan" } }); ref.current?.close(); onDone(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Pembatalan gagal."); }
    finally { setBusy(false); }
  }

  const paid = reservation.status === "confirmed";
  return (
    <>
      <Button variant="quiet" onClick={() => void open()}>Batalkan reservasi</Button>
      <dialog ref={ref} className="m-auto w-[min(92vw,30rem)] rounded-lg p-0 backdrop:bg-ink-deep/60">
        <div className="space-y-4 p-6">
          <h2 className="text-2xl">Batalkan reservasi?</h2>
          {!decision && !error && <p className="text-slate">Memeriksa kebijakan pembatalan…</p>}
          {decision && decision.allowed && (
            paid ? (
              <Notice tone={Number(decision.refund_amount) > 0 ? "info" : "warn"}>
                {Number(decision.refund_amount) > 0
                  ? <>Anda akan mendapat pengembalian <strong>{rupiah(decision.refund_amount)}</strong> ({Number(decision.refund_percent)}% dari total) ke metode pembayaran semula.</>
                  : <>Pada waktu ini <strong>tidak ada pengembalian dana</strong> sesuai kebijakan pembatalan.</>}
              </Notice>
            ) : <Notice>Reservasi belum dibayar, jadi tidak ada biaya atau pengembalian dana.</Notice>
          )}
          {decision && !decision.allowed && <Notice tone="error">{decision.reason}</Notice>}
          {error && <Notice tone="error">{error}</Notice>}
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="quiet" onClick={() => ref.current?.close()}>Tidak jadi</Button>
            {decision?.allowed && <Button variant="danger" loading={busy} onClick={() => void confirm()}>Ya, batalkan</Button>}
          </div>
        </div>
      </dialog>
    </>
  );
}

function Detail() {
  const { id } = useParams<{ id: string }>();
  const { data: r, error, loading, reload } = useResource<Reservation>(`/reservations/${id}/`);

  // Setelah dibatalkan, refund diproses di belakang layar: segarkan status sebentar.
  const hasOpenRefund = r?.refunds.some((x) => x.status === "requested" || x.status === "processing");
  useEffect(() => {
    if (!hasOpenRefund) return;
    const t = setInterval(() => void reload(), 6000);
    return () => clearInterval(t);
  }, [hasOpenRefund, reload]);

  if (loading && !r) return <PageLoading />;
  if (error || !r) {
    return (
      <Container className="py-16">
        <Notice tone="error" title={error?.status === 404 ? "Reservasi tidak ditemukan" : "Reservasi belum bisa dimuat"}>{error?.message}</Notice>
        <p className="mt-6"><Link href="/reservations" className="font-semibold underline">Reservasi saya</Link></p>
      </Container>
    );
  }
  const cancellable = r.status === "waiting_payment" || r.status === "confirmed";
  return (
    <Container className="py-10">
      <p className="mb-4 text-sm"><Link href="/reservations" className="underline">Reservasi saya</Link> / {r.reservation_code}</p>
      <div className="flex flex-wrap items-center gap-4"><h1 className="text-4xl sm:text-5xl">{r.reservation_code}</h1><ReservationBadge status={r.status} /></div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_24rem]">
        <div className="space-y-8">
          {r.status === "waiting_payment" && (
            <Notice tone="warn" title="Menunggu pembayaran">
              Selesaikan dalam <Countdown until={r.hold_expires_at ?? new Date().toISOString()} className="font-bold" /> agar kamar tidak dilepas.
              <div className="mt-3"><LinkButton href={`/payment/${r.id}`}>Bayar sekarang</LinkButton></div>
            </Notice>
          )}
          <section>
            <h2 className="text-2xl">Menginap</h2>
            <dl className="mt-4 grid gap-x-8 gap-y-3 sm:grid-cols-2">
              <div><dt className="text-sm text-slate">Check-in</dt><dd className="font-semibold">{formatDate(r.check_in_date)}, mulai 14.00</dd></div>
              <div><dt className="text-sm text-slate">Check-out</dt><dd className="font-semibold">{formatDate(r.check_out_date)}, sebelum 12.00</dd></div>
              <div><dt className="text-sm text-slate">Lama menginap</dt><dd className="font-semibold">{r.nights} malam · {r.guest_count} tamu</dd></div>
              <div><dt className="text-sm text-slate">Dibuat</dt><dd className="font-semibold">{formatDateTime(r.created_at)}</dd></div>
            </dl>
          </section>
          <section>
            <h2 className="text-2xl">Kamar</h2>
            <ul className="mt-4 divide-y divide-mist rounded-lg bg-white ring-1 ring-mist">
              {r.rooms.map((x) => (
                <li key={x.room_number} className="flex items-center justify-between gap-4 px-4 py-3">
                  <span><span className="font-semibold">{x.room_type}</span> · kamar {x.room_number} · {x.guests} tamu</span>
                  <span className="tabular-nums text-slate">{rupiah(x.subtotal)}</span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="text-2xl">Tamu</h2>
            <p className="mt-3 font-semibold">{r.guest_name}</p>
            <p className="text-slate">{r.guest_email}{r.guest_phone ? ` · ${r.guest_phone}` : ""}</p>
            {r.notes && <p className="mt-2 max-w-[60ch]">“{r.notes}”</p>}
          </section>
          {r.status === "checked_out" && <ReviewForm reservationId={r.id} />}
          {r.refunds.length > 0 && (
            <section>
              <h2 className="text-2xl">Pengembalian dana</h2>
              <ul className="mt-4 space-y-2">
                {r.refunds.map((f) => (
                  <li key={f.id} className="rounded-lg bg-white px-4 py-3 ring-1 ring-mist">
                    <span className="font-semibold">{rupiah(f.amount)}</span> · {refundLabels[f.status] ?? f.status}
                    <span className="block text-sm text-slate">Diajukan {formatDateTime(f.created_at)}{f.completed_at ? `, selesai ${formatDateTime(f.completed_at)}` : ""}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
        <aside className="space-y-5 lg:self-start">
          <div className="rounded-lg bg-white p-5 ring-1 ring-mist">
            <h2 className="mb-4 text-xl">Pembayaran</h2>
            <PriceBreakdown subtotal={r.subtotal} discount={r.discount} tax={r.tax} taxRate={r.tax_rate} service={r.service_charge} serviceRate={r.service_rate} total={r.total_price} />
            {r.payment && (
              <p className="mt-4 border-t border-mist pt-3 text-sm">
                Status: <strong>{paymentLabels[r.payment.status]}</strong>
                {r.payment.payment_method ? ` · ${r.payment.payment_method.replace(/_/g, " ")}` : ""}
                {r.payment.paid_at ? <span className="block text-slate">Dibayar {formatDateTime(r.payment.paid_at)}</span> : null}
              </p>
            )}
          </div>
          {r.payment?.status === "paid" && ["confirmed", "checked_in", "checked_out"].includes(r.status) && <ReceiptActions id={r.id} email={r.guest_email} />}
          {cancellable && <CancelDialog reservation={r} onDone={() => void reload()} />}
        </aside>
      </div>
    </Container>
  );
}
function ReceiptActions({ id, email }: { id: string; email: string }) {
  const [state, setState] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  async function resend() {
    setBusy(true); setState(null);
    try {
      await api(`/reservations/${id}/send-receipt/`, { method: "POST" });
      setState({ tone: "success", text: `Email konfirmasi + receipt dikirim ulang ke ${email}.` });
    } catch (e) { setState({ tone: "error", text: e instanceof ApiError ? e.message : "Gagal mengirim email." }); }
    finally { setBusy(false); }
  }
  return (
    <div className="rounded-lg bg-white p-5 ring-1 ring-mist">
      <h2 className="mb-3 text-xl">Receipt</h2>
      <div className="flex flex-wrap gap-2">
        <a href={`${config.apiUrl}/reservations/${id}/receipt/`} target="_blank" rel="noopener" className="inline-flex items-center rounded-md bg-ink px-4 py-2 text-sm font-semibold text-white">Unduh receipt (PDF)</a>
        <Button variant="quiet" loading={busy} onClick={() => void resend()}>Kirim ulang ke email</Button>
      </div>
      {state && <div className="mt-3" aria-live="polite"><Notice tone={state.tone}>{state.text}</Notice></div>}
    </div>
  );
}

export default function ReservationDetailPage() { return <RequireAuth><Detail /></RequireAuth>; }
