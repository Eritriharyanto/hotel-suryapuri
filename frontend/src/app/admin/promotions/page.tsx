"use client";

import { useState } from "react";
import { Badge, ListTable, useAction } from "@/components/admin";
import { Button, Container, Field, Input, Modal, Notice, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, rupiah } from "@/lib/format";

interface Row {
  id: number; code: string; name: string; discount_type: "percent" | "fixed"; discount_value: string; max_discount: string | null;
  start_date: string; end_date: string; quota: number | null; used_count: number; per_user_limit: number; minimum_transaction: string; status: string;
}
const EMPTY = { code: "", name: "", discount_type: "percent", discount_value: "", max_discount: "", start_date: "", end_date: "", quota: "", per_user_limit: "1", minimum_transaction: "0", status: "active" };

export default function Promotions() {
  const [tick, setTick] = useState(0);
  const [editing, setEditing] = useState<Row | "new" | null>(null);
  const [f, setF] = useState(EMPTY);
  const act = useAction();
  const set = (k: keyof typeof EMPTY, v: string) => setF((c) => ({ ...c, [k]: v }));

  function open(r: Row | "new") {
    act.run(async () => undefined);
    setEditing(r);
    setF(r === "new" ? EMPTY : {
      code: r.code, name: r.name, discount_type: r.discount_type, discount_value: String(Number(r.discount_value)),
      max_discount: r.max_discount ? String(Number(r.max_discount)) : "", start_date: r.start_date, end_date: r.end_date,
      quota: r.quota == null ? "" : String(r.quota), per_user_limit: String(r.per_user_limit), minimum_transaction: String(Number(r.minimum_transaction)), status: r.status,
    });
  }
  async function save(e: React.FormEvent) {
    e.preventDefault();
    const body = {
      code: f.code, name: f.name, discount_type: f.discount_type, discount_value: f.discount_value,
      max_discount: f.discount_type === "percent" && f.max_discount ? f.max_discount : null,
      start_date: f.start_date, end_date: f.end_date, quota: f.quota === "" ? null : Number(f.quota),
      per_user_limit: Number(f.per_user_limit), minimum_transaction: f.minimum_transaction || "0", status: f.status,
    };
    const isNew = editing === "new";
    const r = await act.run(() => api(isNew ? "/admin/promotions/" : `/admin/promotions/${(editing as Row).id}/`, { method: isNew ? "POST" : "PATCH", body }));
    if (r) { setEditing(null); setTick((t) => t + 1); }
  }
  return (
    <Container className="py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-4xl sm:text-5xl">Promo</h1>
        <Button onClick={() => open("new")}>Tambah promo</Button>
      </div>
      <ListTable<Row> path="/admin/promotions/" reloadKey={tick} empty="Belum ada promo." columns={[
        { header: "Kode", cell: (p) => <><span className="font-semibold">{p.code}</span><br /><span className="text-slate">{p.name}</span></> },
        { header: "Diskon", cell: (p) => (p.discount_type === "percent" ? `${Number(p.discount_value)}%` : rupiah(p.discount_value)) },
        { header: "Berlaku", cell: (p) => `${formatDate(p.start_date)} – ${formatDate(p.end_date)}` },
        { header: "Terpakai", cell: (p) => `${p.used_count}${p.quota != null ? ` / ${p.quota}` : ""}` },
        { header: "Status", cell: (p) => <Badge tone={p.status === "active" ? "ok" : "mist"}>{p.status === "active" ? "Aktif" : "Nonaktif"}</Badge> },
        { header: "", cell: (p) => <Button variant="quiet" className="!px-3 !py-1.5 text-sm" onClick={() => open(p)}>Ubah</Button> },
      ]} />
      <Modal open={editing !== null} onClose={() => setEditing(null)} title={editing === "new" ? "Promo baru" : "Ubah promo"}>
        <form onSubmit={save} className="space-y-4" noValidate>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Kode" error={act.fields.code}>{(p) => <Input {...p} value={f.code} onChange={(e) => set("code", e.target.value.toUpperCase())} required maxLength={40} />}</Field>
            <Field label="Nama" error={act.fields.name}>{(p) => <Input {...p} value={f.name} onChange={(e) => set("name", e.target.value)} required />}</Field>
            <Field label="Jenis diskon">{(p) => <Select {...p} value={f.discount_type} onChange={(e) => set("discount_type", e.target.value)}><option value="percent">Persen</option><option value="fixed">Nominal (Rp)</option></Select>}</Field>
            <Field label={f.discount_type === "percent" ? "Besar diskon (%)" : "Besar diskon (Rp)"} error={act.fields.discount_value}>{(p) => <Input {...p} inputMode="decimal" value={f.discount_value} onChange={(e) => set("discount_value", e.target.value)} required />}</Field>
            {f.discount_type === "percent" && <Field label="Batas diskon (Rp, opsional)" error={act.fields.max_discount}>{(p) => <Input {...p} inputMode="numeric" value={f.max_discount} onChange={(e) => set("max_discount", e.target.value)} />}</Field>}
            <Field label="Mulai" error={act.fields.start_date}>{(p) => <Input {...p} type="date" value={f.start_date} onChange={(e) => set("start_date", e.target.value)} required />}</Field>
            <Field label="Berakhir" error={act.fields.end_date}>{(p) => <Input {...p} type="date" value={f.end_date} onChange={(e) => set("end_date", e.target.value)} required />}</Field>
            <Field label="Kuota (kosong = tak terbatas)" error={act.fields.quota}>{(p) => <Input {...p} type="number" min={1} value={f.quota} onChange={(e) => set("quota", e.target.value)} />}</Field>
            <Field label="Batas per pengguna" error={act.fields.per_user_limit}>{(p) => <Input {...p} type="number" min={1} value={f.per_user_limit} onChange={(e) => set("per_user_limit", e.target.value)} />}</Field>
            <Field label="Minimal transaksi (Rp)" error={act.fields.minimum_transaction}>{(p) => <Input {...p} inputMode="numeric" value={f.minimum_transaction} onChange={(e) => set("minimum_transaction", e.target.value)} />}</Field>
            <Field label="Status">{(p) => <Select {...p} value={f.status} onChange={(e) => set("status", e.target.value)}><option value="active">Aktif</option><option value="inactive">Nonaktif</option></Select>}</Field>
          </div>
          {act.error && !Object.keys(act.fields).length && <Notice tone="error">{act.error.message}</Notice>}
          <div className="flex justify-end gap-3"><Button type="button" variant="quiet" onClick={() => setEditing(null)}>Batal</Button><Button type="submit" loading={act.busy}>Simpan</Button></div>
        </form>
      </Modal>
    </Container>
  );
}
