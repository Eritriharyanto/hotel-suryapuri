"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { Button, Field, Input, Notice } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try { await api("/auth/forgot-password/", { method: "POST", body: { email: email.trim() } }); setSent(true); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Terjadi kesalahan. Coba lagi."); }
    finally { setBusy(false); }
  }
  return (
    <AuthShell title="Atur ulang kata sandi" intro="Masukkan email akun Anda. Kami kirim tautan untuk membuat kata sandi baru.">
      {sent ? (
        <Notice tone="success" title="Permintaan diterima">Jika email itu terdaftar, tautan pengaturan ulang sudah dikirim. Cek juga folder spam.</Notice>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          {error && <Notice tone="error">{error}</Notice>}
          <Field label="Email">{(p) => <Input {...p} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
          <Button type="submit" loading={busy} className="w-full">Kirim tautan</Button>
        </form>
      )}
      <Link href="/login" className="inline-block font-semibold underline">Kembali ke halaman masuk</Link>
    </AuthShell>
  );
}
