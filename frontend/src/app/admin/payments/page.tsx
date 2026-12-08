"use client";

import { useState } from "react";
import { Badge, ListTable, Pills, useAction } from "@/components/admin";
import { Button, Container, Notice, paymentLabels } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDateTime, rupiah } from "@/lib/format";
import type { PaymentStatus } from "@/lib/types";

interface Row { id: string; reservation_code: string; customer_email: string; payment_code: string; amount: string; payment_method: string; status: PaymentStatus; paid_at: string | null; refunded_amount: string; gateway: string }
const tone = (s: string) => (s === "paid" ? "ok" : s === "pending" ? "warn" : s === "refunded" ? "ink" : "danger") as "ok" | "warn" | "ink" | "danger";

export default function AdminPayments() {
  const [status, setStatus] = useState("");
  const [tick, setTick] = useState(0);
  const act = useAction();
  const [msg, setMsg] = useState<string | null>(null);
  async function sync(id: string) {
    const r = await act.run(() => api<{ sync_result: string }>(`/admin/payments/${id}/sync/`, { method: "POST" }));
    if (r) { setMsg(`Sinkronisasi selesai: ${r.sync_result}`); setTick((t) => t + 1); }
  }
  return (
    <Container className="py-8">
      <h1 className="mb-6 text-4xl sm:text-5xl">Pembayaran</h1>
      <p className="mb-4 max-w-[70ch] text-slate">Status lunas hanya berasal dari verifikasi gateway; tidak ada tombol untuk menandai lunas secara manual.</p>
      <div className="mb-4"><Pills label="Status" value={status} onChange={setStatus} options={[["", "Semua"], ...Object.entries(paymentLabels)]} /></div>
      {msg && <div className="mb-4"><Notice tone="success">{msg}</Notice></div>}
      {act.error && <div className="mb-4"><Notice tone="error">{act.error.message}</Notice></div>}
      <ListTable<Row> path="/admin/payments/" extra={status ? { status } : {}} reloadKey={tick} empty="Belum ada pembayaran." columns={[
        { header: "Kode", cell: (p) => <><span className="font-semibold">{p.payment_code}</span><br /><span className="text-slate">{p.reservation_code}</span></> },
        { header: "Pelanggan", cell: (p) => p.customer_email },
        { header: "Jumlah", cell: (p) => <>{rupiah(p.amount)}{Number(p.refunded_amount) > 0 && <><br /><span className="text-slate">refund {rupiah(p.refunded_amount)}</span></>}</> },
        { header: "Metode", cell: (p) => p.payment_method || "-" },
        { header: "Status", cell: (p) => <Badge tone={tone(p.status)}>{paymentLabels[p.status]}</Badge> },
        { header: "Dibayar", cell: (p) => (p.paid_at ? formatDateTime(p.paid_at) : "-") },
        { header: "", cell: (p) => (p.status === "pending" ? <Button variant="quiet" className="!px-3 !py-1.5 text-sm" disabled={act.busy} onClick={() => sync(p.id)}>Cek ke gateway</Button> : null) },
      ]} />
    </Container>
  );
}
