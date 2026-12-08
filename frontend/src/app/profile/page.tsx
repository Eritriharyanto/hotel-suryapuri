"use client";

import { useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Container, Field, Input, Notice } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { User } from "@/lib/types";

function ProfileForm() {
  const { user, setUser } = useAuth();
  const [f, setF] = useState({ name: user?.name ?? "", phone: user?.phone ?? "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setSaved(false);
    try { setUser(await api<User>("/auth/me/", { method: "PATCH", body: { name: f.name.trim(), phone: f.phone } })); setSaved(true); }
    catch (err) { setErrors(err instanceof ApiError ? { ...err.fields, _: err.message } : { _: "Terjadi kesalahan." }); }
    finally { setBusy(false); }
  }
  return (
    <form onSubmit={save} className="space-y-5">
      <h2 className="text-2xl">Data akun</h2>
      {saved && <Notice tone="success">Profil disimpan.</Notice>}
      {errors._ && !errors.name && !errors.phone && <Notice tone="error">{errors._}</Notice>}
      <Field label="Email" hint={user?.email_verified ? "Terverifikasi" : "Belum diverifikasi. Cek email Anda untuk tautan verifikasi."}>{(p) => <Input {...p} value={user?.email ?? ""} disabled readOnly />}</Field>
      <Field label="Nama" error={errors.name}>{(p) => <Input {...p} required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
      <Field label="Nomor telepon" error={errors.phone}>{(p) => <Input {...p} type="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />}</Field>
      <Button type="submit" loading={busy}>Simpan perubahan</Button>
    </form>
  );
}

function PasswordForm() {
  const { user } = useAuth();
  const [f, setF] = useState({ old: "", next: "", again: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setDone(false);
    if (f.next !== f.again) return setErrors({ again: "Konfirmasi tidak sama dengan kata sandi baru." });
    setBusy(true); setErrors({});
    try {
      await api("/auth/change-password/", { method: "POST", body: { ...(user?.has_password ? { old_password: f.old } : {}), new_password: f.next } });
      setDone(true); setF({ old: "", next: "", again: "" });
    } catch (err) { setErrors(err instanceof ApiError ? { ...err.fields, _: err.message } : { _: "Terjadi kesalahan." }); }
    finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="space-y-5">
      <h2 className="text-2xl">{user?.has_password ? "Ganti kata sandi" : "Buat kata sandi"}</h2>
      {!user?.has_password && <p className="text-slate">Akun Anda masuk lewat Google. Kata sandi opsional, berguna jika ingin masuk dengan email.</p>}
      {done && <Notice tone="success">Kata sandi diperbarui.</Notice>}
      {errors._ && !errors.old_password && !errors.new_password && !errors.again && <Notice tone="error">{errors._}</Notice>}
      {user?.has_password && <Field label="Kata sandi saat ini" error={errors.old_password}>{(p) => <Input {...p} type="password" autoComplete="current-password" required value={f.old} onChange={(e) => setF({ ...f, old: e.target.value })} />}</Field>}
      <Field label="Kata sandi baru" error={errors.new_password} hint="Minimal 10 karakter.">{(p) => <Input {...p} type="password" autoComplete="new-password" required minLength={10} value={f.next} onChange={(e) => setF({ ...f, next: e.target.value })} />}</Field>
      <Field label="Ulangi kata sandi baru" error={errors.again}>{(p) => <Input {...p} type="password" autoComplete="new-password" required value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} />}</Field>
      <Button type="submit" variant="ink" loading={busy}>Simpan kata sandi</Button>
    </form>
  );
}

export default function ProfilePage() {
  return (
    <RequireAuth>
      <Container className="py-10">
        <h1 className="text-4xl sm:text-5xl">Profil</h1>
        <div className="mt-8 grid max-w-4xl gap-12 md:grid-cols-2"><ProfileForm /><PasswordForm /></div>
      </Container>
    </RequireAuth>
  );
}
