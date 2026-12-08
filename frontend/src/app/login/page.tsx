"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { GoogleButton } from "@/components/GoogleButton";
import { Button, Field, Input, Notice, PageLoading } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { safeNext } from "@/lib/google";

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      const u = await login(email.trim(), password);
      router.replace(next === "/" && (u.role === "receptionist" || u.role === "admin") ? (u.role === "admin" ? "/admin" : "/receptionist") : next);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Terjadi kesalahan. Coba lagi.");
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Masuk" intro="Masuk untuk memesan kamar dan melihat reservasi Anda.">
      <form onSubmit={submit} className="space-y-5">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label="Email">{(p) => <Input {...p} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
        <Field label="Kata sandi">{(p) => <Input {...p} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
        <Button type="submit" loading={busy} className="w-full">Masuk</Button>
        <p className="text-sm"><Link href="/forgot-password" className="underline">Lupa kata sandi?</Link></p>
      </form>
      <GoogleButton next={next} />
      <p className="text-slate">Belum punya akun? <Link href={`/register?next=${encodeURIComponent(next)}`} className="font-semibold text-ink underline">Daftar</Link></p>
    </AuthShell>
  );
}
export default function LoginPage() { return <Suspense fallback={<PageLoading />}><LoginForm /></Suspense>; }
