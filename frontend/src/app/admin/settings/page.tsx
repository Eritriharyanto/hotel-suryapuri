"use client";

import { useState } from "react";
import { Badge, useAction } from "@/components/admin";
import { Button, Container, Field, Input, Modal, Notice, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useResource } from "@/lib/hooks";
import type { Paginated } from "@/lib/types";

interface HotelSettings {
  tax_rate: string; service_rate: string; check_in_time: string; check_out_time: string; hold_minutes: number;
  max_nights: number; max_advance_days: number; max_rooms_per_booking: number;
}
interface Rule { min_hours_before_checkin: number; refund_percent: string }
interface Policy { id: number; name: string; is_default: boolean; min_hours_to_cancel: number; rules: Rule[] }

const hhmm = (t: string) => t.slice(0, 5);

function SettingsForm({ initial, onSaved }: { initial: HotelSettings; onSaved: () => void }) {
  const [f, setF] = useState<Record<string, string>>({
    tax_rate: String(Number(initial.tax_rate)), service_rate: String(Number(initial.service_rate)),
    check_in_time: hhmm(initial.check_in_time), check_out_time: hhmm(initial.check_out_time),
    hold_minutes: String(initial.hold_minutes), max_nights: String(initial.max_nights),
    max_advance_days: String(initial.max_advance_days), max_rooms_per_booking: String(initial.max_rooms_per_booking),
  });
  const [saved, setSaved] = useState(false);
  const act = useAction();
  const set = (k: string, v: string) => { setSaved(false); setF((c) => ({ ...c, [k]: v })); };
  async function save(e: React.FormEvent) {
    e.preventDefault();
    const r = await act.run(() => api("/admin/settings/", { method: "PATCH", body: {
      tax_rate: f.tax_rate, service_rate: f.service_rate, check_in_time: f.check_in_time, check_out_time: f.check_out_time,
      hold_minutes: Number(f.hold_minutes), max_nights: Number(f.max_nights),
      max_advance_days: Number(f.max_advance_days), max_rooms_per_booking: Number(f.max_rooms_per_booking),
    } }));
    if (r) { setSaved(true); onSaved(); }
  }
  const num = (k: string, label: string, hint?: string) => (
    <Field label={label} error={act.fields[k]} hint={hint}>{(p) => <Input {...p} inputMode="decimal" value={f[k]} onChange={(e) => set(k, e.target.value)} required />}</Field>
  );
  return (
    <form onSubmit={save} className="space-y-5" noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        {num("tax_rate", "Pajak (%)")}
        {num("service_rate", "Biaya layanan (%)")}
        <Field label="Jam check-in" error={act.fields.check_in_time}>{(p) => <Input {...p} type="time" value={f.check_in_time} onChange={(e) => set("check_in_time", e.target.value)} required />}</Field>
        <Field label="Jam check-out" error={act.fields.check_out_time}>{(p) => <Input {...p} type="time" value={f.check_out_time} onChange={(e) => set("check_out_time", e.target.value)} required />}</Field>
        {num("hold_minutes", "Batas waktu bayar (menit)", "5 sampai 1440")}
        {num("max_nights", "Maksimal malam per pesanan")}
        {num("max_advance_days", "Maksimal pesan di muka (hari)")}
        {num("max_rooms_per_booking", "Maksimal kamar per pesanan")}
      </div>
      <p className="text-sm text-slate">Perubahan hanya berlaku untuk reservasi baru. Reservasi yang sudah dibuat memakai harga dan kebijakan saat dipesan.</p>
      {act.error && !Object.keys(act.fields).length && <Notice tone="error">{act.error.message}</Notice>}
      {saved && <Notice tone="success">Pengaturan tersimpan.</Notice>}
      <Button type="submit" loading={act.busy}>Simpan pengaturan</Button>
    </form>
  );
}

const EMPTY_POLICY = { name: "", is_default: false, min_hours_to_cancel: "0", rules: [{ min_hours_before_checkin: "48", refund_percent: "100" }] };
type PolicyForm = { name: string; is_default: boolean; min_hours_to_cancel: string; rules: { min_hours_before_checkin: string; refund_percent: string }[] };

function Policies() {
  const res = useResource<Paginated<Policy> | Policy[]>("/admin/cancellation-policies/");
  const list = Array.isArray(res.data) ? res.data : res.data?.results ?? [];
  const [editing, setEditing] = useState<Policy | "new" | null>(null);
  const [f, setF] = useState<PolicyForm>(EMPTY_POLICY);
  const act = useAction();

  function open(p: Policy | "new") {
    act.run(async () => undefined);
    setEditing(p);
    setF(p === "new" ? EMPTY_POLICY : {
      name: p.name, is_default: p.is_default, min_hours_to_cancel: String(p.min_hours_to_cancel),
      rules: p.rules.map((r) => ({ min_hours_before_checkin: String(r.min_hours_before_checkin), refund_percent: String(Number(r.refund_percent)) })),
    });
  }
  const setRule = (i: number, k: "min_hours_before_checkin" | "refund_percent", v: string) =>
    setF((c) => ({ ...c, rules: c.rules.map((r, j) => (j === i ? { ...r, [k]: v } : r)) }));

  async function save(e: React.FormEvent) {
    e.preventDefault();
    const body = {
      name: f.name, is_default: f.is_default, min_hours_to_cancel: Number(f.min_hours_to_cancel),
      rules: f.rules.map((r) => ({ min_hours_before_checkin: Number(r.min_hours_before_checkin), refund_percent: r.refund_percent })),
    };
    const isNew = editing === "new";
    const r = await act.run(() => api(isNew ? "/admin/cancellation-policies/" : `/admin/cancellation-policies/${(editing as Policy).id}/`, { method: isNew ? "POST" : "PATCH", body }));
    if (r) { setEditing(null); res.reload(); }
  }

  return (
    <section aria-labelledby="kebijakan">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <h2 id="kebijakan" className="text-2xl">Kebijakan pembatalan</h2>
        <Button variant="quiet" onClick={() => open("new")}>Tambah kebijakan</Button>
      </div>
      {res.loading && !res.data && <Spinner />}
      {res.error && <Notice tone="error">{res.error.message}</Notice>}
      <ul className="grid gap-3">
        {list.map((p) => (
          <li key={p.id} className="rounded-lg border border-mist bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="font-semibold">{p.name} {p.is_default && <Badge tone="ok">Default</Badge>}</p>
              <Button variant="quiet" className="!px-3 !py-1.5 text-sm" onClick={() => open(p)}>Ubah</Button>
            </div>
            <p className="mt-1 text-sm text-slate">
              {p.min_hours_to_cancel > 0 ? `Pembatalan hanya bisa paling lambat ${p.min_hours_to_cancel} jam sebelum check-in. ` : "Pembatalan bisa sampai jam check-in. "}
            </p>
            <ul className="mt-2 text-sm">
              {[...p.rules].sort((a, b) => b.min_hours_before_checkin - a.min_hours_before_checkin).map((r) => (
                <li key={r.min_hours_before_checkin}>≥ {r.min_hours_before_checkin} jam sebelum check-in: refund {Number(r.refund_percent)}%</li>
              ))}
              {p.rules.length === 0 && <li className="text-slate">Tanpa aturan refund (tidak ada pengembalian).</li>}
            </ul>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-sm text-slate">Kebijakan yang diubah hanya berlaku untuk reservasi baru; reservasi lama memakai salinan kebijakan saat dipesan.</p>

      <Modal open={editing !== null} onClose={() => setEditing(null)} title={editing === "new" ? "Kebijakan baru" : "Ubah kebijakan"}>
        <form onSubmit={save} className="space-y-4" noValidate>
          <Field label="Nama" error={act.fields.name}>{(p) => <Input {...p} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required maxLength={100} />}</Field>
          <Field label="Batas akhir pembatalan (jam sebelum check-in, 0 = sampai check-in)" error={act.fields.min_hours_to_cancel}>
            {(p) => <Input {...p} type="number" min={0} value={f.min_hours_to_cancel} onChange={(e) => setF({ ...f, min_hours_to_cancel: e.target.value })} />}
          </Field>
          <fieldset className="space-y-2">
            <legend className="font-semibold">Aturan refund</legend>
            {f.rules.map((r, i) => (
              <div key={i} className="flex items-end gap-2">
                <Field label="Jam sebelum check-in ≥">{(p) => <Input {...p} type="number" min={0} value={r.min_hours_before_checkin} onChange={(e) => setRule(i, "min_hours_before_checkin", e.target.value)} />}</Field>
                <Field label="Refund (%)">{(p) => <Input {...p} inputMode="decimal" value={r.refund_percent} onChange={(e) => setRule(i, "refund_percent", e.target.value)} />}</Field>
                <Button type="button" variant="quiet" className="!px-3" aria-label={`Hapus aturan ${i + 1}`} onClick={() => setF((c) => ({ ...c, rules: c.rules.filter((_, j) => j !== i) }))}>Hapus</Button>
              </div>
            ))}
            {act.fields.rules && <p role="alert" className="text-sm text-danger">{act.fields.rules}</p>}
            <Button type="button" variant="quiet" onClick={() => setF((c) => ({ ...c, rules: [...c.rules, { min_hours_before_checkin: "0", refund_percent: "0" }] }))}>Tambah aturan</Button>
          </fieldset>
          <label className="flex items-center gap-2"><input type="checkbox" checked={f.is_default} onChange={(e) => setF({ ...f, is_default: e.target.checked })} /> Jadikan kebijakan default untuk reservasi baru</label>
          {act.error && !Object.keys(act.fields).length && <Notice tone="error">{act.error.message}</Notice>}
          <div className="flex justify-end gap-3"><Button type="button" variant="quiet" onClick={() => setEditing(null)}>Batal</Button><Button type="submit" loading={act.busy}>Simpan</Button></div>
        </form>
      </Modal>
    </section>
  );
}

export default function AdminSettings() {
  const s = useResource<HotelSettings>("/admin/settings/");
  return (
    <Container className="space-y-12 py-8">
      <div>
        <h1 className="text-4xl sm:text-5xl">Pengaturan</h1>
        <div className="mt-6">
          {s.loading && !s.data && <Spinner />}
          {s.error && <Notice tone="error">{s.error.message}</Notice>}
          {s.data && <SettingsForm initial={s.data} onSaved={s.reload} />}
        </div>
      </div>
      <Policies />
    </Container>
  );
}
