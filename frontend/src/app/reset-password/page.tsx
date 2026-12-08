"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { Button, Field, Input, Notice, PageLoading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

function Form() {
  const sp = useSearchParams();
  const uid = sp.get("uid") ?? "", token = sp.get("token") ?? "";
  const [pw, setPw] = useState(""), [pw2, setPw2] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  if (!uid || !token) return <AuthShell title="Tautan tidak lengkap"><Notice tone="error">Tautan pengaturan ulang tidak valid. Minta tautan baru.</Notice><Link href="/forgot-password" className="font-semibold underline">Minta tautan baru</Link></AuthShell>;
  if (done) return <AuthShell title="Kata sandi diperbarui"><Notice tone="success">Silakan masuk dengan kata sandi baru Anda.</Notice><Link href="/login" className="font-semibold underline">Masuk</Link></AuthShell>;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (pw !== pw2) return setErrors({ confirm: "Konfirmasi tidak sama dengan kata sandi baru." });
    setBusy(true); setErrors({}); setGeneral(null);
    try { await api("/auth/reset-password/", { method: "POST", body: { uid, token, new_password: pw } }); setDone(true); }
    catch (err) {
      if (err instanceof ApiError) { setErrors(err.fields); if (!Object.keys(err.fields).length) setGeneral(err.message); }
      else setGeneral("Terjadi kesalahan. Coba lagi.");
    } finally { setBusy(false); }
  }
  return (
    <AuthShell title="Buat kata sandi baru">
      <form onSubmit={submit} className="space-y-5">
        {general && <Notice tone="error">{general}{" "}<Link href="/forgot-password" className="underline">Minta tautan baru</Link></Notice>}
        <Field label="Kata sandi baru" error={errors.new_password} hint="Minimal 10 karakter.">{(p) => <Input {...p} type="password" autoComplete="new-password" required minLength={10} value={pw} onChange={(e) => setPw(e.target.value)} />}</Field>
        <Field label="Ulangi kata sandi baru" error={errors.confirm}>{(p) => <Input {...p} type="password" autoComplete="new-password" required value={pw2} onChange={(e) => setPw2(e.target.value)} />}</Field>
        <Button type="submit" loading={busy} className="w-full">Simpan kata sandi</Button>
      </form>
    </AuthShell>
  );
}
export default function ResetPasswordPage() { return <Suspense fallback={<PageLoading />}><Form /></Suspense>; }
