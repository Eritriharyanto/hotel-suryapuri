"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { Notice, PageLoading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function Verify() {
  const token = useSearchParams().get("token");
  const { reload } = useAuth();
  const started = useRef(false);
  const [state, setState] = useState<"loading" | "ok" | "error">(token ? "loading" : "error");
  const [message, setMessage] = useState(token ? "" : "Tautan verifikasi tidak lengkap.");

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true; // token sekali pakai: jangan terkirim dua kali (React Strict Mode)
    api("/auth/verify-email/", { method: "POST", body: { token } })
      .then(() => { setState("ok"); void reload(); })
      .catch((e) => { setState("error"); setMessage(e instanceof ApiError ? e.message : "Terjadi kesalahan."); });
  }, [token, reload]);

  if (state === "loading") return <PageLoading label="Memverifikasi email…" />;
  return (
    <AuthShell title={state === "ok" ? "Email terverifikasi" : "Verifikasi gagal"}>
      {state === "ok"
        ? <Notice tone="success">Akun Anda aktif. Anda sekarang bisa memesan kamar.</Notice>
        : <Notice tone="error">{message || "Tautan tidak valid atau sudah kedaluwarsa."}</Notice>}
      <Link href={state === "ok" ? "/rooms" : "/login"} className="inline-block font-semibold underline">{state === "ok" ? "Cari kamar" : "Ke halaman masuk"}</Link>
    </AuthShell>
  );
}
export default function VerifyEmailPage() { return <Suspense fallback={<PageLoading />}><Verify /></Suspense>; }
