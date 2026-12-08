"use client";

import { useState } from "react";
import { Badge, ListTable, Pills, useAction } from "@/components/admin";
import { Button, Container, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

interface Row { id: number; reservation_code: string; guest_name: string; rating: number; comment: string; status: "published" | "hidden"; created_at: string }

export default function AdminReviews() {
  const [status, setStatus] = useState("");
  const [tick, setTick] = useState(0);
  const act = useAction();
  async function set(r: Row, s: Row["status"]) {
    const done = await act.run(() => api(`/admin/reviews/${r.id}/`, { method: "PATCH", body: { status: s } }));
    if (done) setTick((t) => t + 1);
  }
  return (
    <Container className="py-8">
      <h1 className="mb-2 text-4xl sm:text-5xl">Review</h1>
      <p className="mb-6 max-w-[70ch] text-slate">Admin hanya bisa menyembunyikan atau menampilkan review; isi dan rating tamu tidak dapat diubah.</p>
      <div className="mb-4"><Pills label="Status" value={status} onChange={setStatus} options={[["", "Semua"], ["published", "Tampil"], ["hidden", "Disembunyikan"]]} /></div>
      {act.error && <div className="mb-4"><Notice tone="error">{act.error.message}</Notice></div>}
      <ListTable<Row> path="/admin/reviews/" extra={status ? { status } : {}} reloadKey={tick} empty="Belum ada review." columns={[
        { header: "Tamu", cell: (r) => <><span className="font-semibold">{r.guest_name}</span><br /><span className="text-slate">{r.reservation_code} · {formatDateTime(r.created_at)}</span></> },
        { header: "Rating", cell: (r) => <span aria-label={`${r.rating} dari 5`}>{"★".repeat(r.rating)}<span className="text-mist">{"★".repeat(5 - r.rating)}</span></span> },
        { header: "Komentar", cell: (r) => <span className="block max-w-md whitespace-pre-line">{r.comment || <span className="text-slate">Tanpa komentar</span>}</span> },
        { header: "Status", cell: (r) => <Badge tone={r.status === "published" ? "ok" : "mist"}>{r.status === "published" ? "Tampil" : "Disembunyikan"}</Badge> },
        { header: "", cell: (r) => <Button variant="quiet" className="!px-3 !py-1.5 text-sm" disabled={act.busy} onClick={() => set(r, r.status === "published" ? "hidden" : "published")}>{r.status === "published" ? "Sembunyikan" : "Tampilkan"}</Button> },
      ]} />
    </Container>
  );
}
