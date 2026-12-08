"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { GoogleButton } from "@/components/GoogleButton";
import { Button, Field, Input, Notice, PageLoading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { safeNext } from "@/lib/google";
import { useSearchParams } from "next/navigation";

function RegisterForm() {
  const next = safeNext(useSearchParams().get("next"));
  const [f, setF] = useState({ name: "", email: "", phone: "", password: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((c) => ({ ...c, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setGeneral(null);
    try {
      await api("/auth/register/", { method: "POST", body: { ...f, email: f.email.trim(), name: f.name.trim() } });
      setDone(true);
    } catch (err) {
      if (err instanceof ApiError) { setErrors(err.fields); setGeneral(Object.keys(err.fields).length ? null : err.message); }
      else setGeneral("Terjadi kesalahan. Coba lagi.");
    } finally { setBusy(false); }
  }

  if (done) {
    return (
      <AuthShell title="Cek email Anda">
        <Notice tone="success" title="Pendaftaran diproses">
          Kami mengirim tautan verifikasi ke {f.email}. Buka tautan itu untuk mengaktifkan pemesanan, lalu masuk.
        </Notice>
        <Link href={`/login?next=${encodeURIComponent(next)}`} className="inline-block font-semibold underline">Ke halaman masuk</Link>
      </AuthShell>
    );
  }
  return (
    <AuthShell title="Daftar" intro="Akun diperlukan untuk memesan kamar. Email harus diverifikasi sebelum Anda bisa memesan.">
      <form onSubmit={submit} className="space-y-5">
        {general && <Notice tone="error">{general}</Notice>}
        <Field label="Nama lengkap" error={errors.name}>{(p) => <Input {...p} autoComplete="name" required value={f.name} onChange={set("name")} />}</Field>
        <Field label="Email" error={errors.email}>{(p) => <Input {...p} type="email" autoComplete="email" required value={f.email} onChange={set("email")} />}</Field>
        <Field label="Nomor telepon (opsional)" error={errors.phone} hint="Contoh: 081234567890">{(p) => <Input {...p} type="tel" autoComplete="tel" value={f.phone} onChange={set("phone")} />}</Field>
        <Field label="Kata sandi" error={errors.password} hint="Minimal 10 karakter; hindari kata sandi yang umum dipakai.">
          {(p) => <Input {...p} type="password" autoComplete="new-password" required minLength={10} value={f.password} onChange={set("password")} />}
        </Field>
        <Button type="submit" loading={busy} className="w-full">Buat akun</Button>
      </form>
      <GoogleButton next={next} />
      <p className="text-slate">Sudah punya akun? <Link href="/login" className="font-semibold text-ink underline">Masuk</Link></p>
    </AuthShell>
  );
}
export default function RegisterPage() { return <Suspense fallback={<PageLoading />}><RegisterForm /></Suspense>; }
