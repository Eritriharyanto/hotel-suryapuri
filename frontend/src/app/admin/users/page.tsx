"use client";

import { useState } from "react";
import { Badge, ListTable, Pills, useAction } from "@/components/admin";
import { Button, Container, Field, Input, Modal, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";

interface Row { id: string; name: string; email: string; phone: string; role: string; is_active: boolean; email_verified_at: string | null; created_at: string }
const ROLE: Record<string, string> = { customer: "Pelanggan", receptionist: "Resepsionis", admin: "Admin" };

export default function AdminUsers() {
  const { user: me } = useAuth();
  const [role, setRole] = useState("");
  const [tick, setTick] = useState(0);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", email: "", phone: "" });
  const [ok, setOk] = useState<string | null>(null);
  const add = useAction();
  const toggle = useAction();

  async function create(e: React.FormEvent) {
    e.preventDefault();
    const r = await add.run(() => api("/admin/receptionists/", { method: "POST", body: f }));
    if (r) { setOpen(false); setOk(`Akun resepsionis ${f.email} dibuat. Tautan untuk menetapkan password dikirim ke email tersebut.`); setF({ name: "", email: "", phone: "" }); setTick((t) => t + 1); }
  }
  async function setActive(u: Row, v: boolean) {
    const r = await toggle.run(() => api(`/admin/users/${u.id}/`, { method: "PATCH", body: { is_active: v } }));
    if (r) setTick((t) => t + 1);
  }
  return (
    <Container className="py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-4xl sm:text-5xl">Pengguna</h1>
        <Button onClick={() => { add.run(async () => undefined); setOpen(true); }}>Tambah resepsionis</Button>
      </div>
      <div className="mb-4"><Pills label="Peran" value={role} onChange={setRole} options={[["", "Semua"], ["customer", "Pelanggan"], ["receptionist", "Resepsionis"], ["admin", "Admin"]]} /></div>
      {ok && <div className="mb-4"><Notice tone="success">{ok}</Notice></div>}
      {toggle.error && <div className="mb-4"><Notice tone="error">{toggle.error.message}</Notice></div>}
      <ListTable<Row> path="/admin/users/" extra={role ? { role } : {}} reloadKey={tick} columns={[
        { header: "Nama", cell: (u) => <><span className="font-semibold">{u.name}</span><br /><span className="text-slate">{u.email}</span></> },
        { header: "Peran", cell: (u) => ROLE[u.role] ?? u.role },
        { header: "Telepon", cell: (u) => u.phone || "-" },
        { header: "Status", cell: (u) => (u.is_active ? <Badge tone="ok">Aktif</Badge> : <Badge tone="danger">Nonaktif</Badge>) },
        { header: "Terdaftar", cell: (u) => formatDateTime(u.created_at) },
        { header: "", cell: (u) => u.id === me?.id ? null : (
          <Button variant="quiet" className="!px-3 !py-1.5 text-sm" disabled={toggle.busy} onClick={() => setActive(u, !u.is_active)}>{u.is_active ? "Nonaktifkan" : "Aktifkan"}</Button>
        ) },
      ]} />
      <Modal open={open} onClose={() => setOpen(false)} title="Tambah resepsionis">
        <form onSubmit={create} className="space-y-4" noValidate>
          <Field label="Nama" error={add.fields.name}>{(p) => <Input {...p} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />}</Field>
          <Field label="Email" error={add.fields.email} hint="Password tidak dibuat oleh admin; resepsionis menetapkannya lewat tautan di email.">{(p) => <Input {...p} type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required />}</Field>
          <Field label="Telepon (opsional)" error={add.fields.phone}>{(p) => <Input {...p} type="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />}</Field>
          {add.error && !Object.keys(add.fields).length && <Notice tone="error">{add.error.message}</Notice>}
          <div className="flex justify-end gap-3"><Button type="button" variant="quiet" onClick={() => setOpen(false)}>Batal</Button><Button type="submit" loading={add.busy}>Buat akun</Button></div>
        </form>
      </Modal>
    </Container>
  );
}
