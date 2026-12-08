"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AuthShell } from "@/components/AuthShell";
import { Notice, PageLoading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { safeNext, takeGoogleSession } from "@/lib/google";
import type { User } from "@/lib/types";

function Callback() {
  const sp = useSearchParams();
  const router = useRouter();
  const { setUser } = useAuth();
  const started = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true; // code OAuth sekali pakai
    const code = sp.get("code"), state = sp.get("state");
    const saved = takeGoogleSession();
    if (sp.get("error")) return setError("Login Google dibatalkan.");
    if (!code || !saved || saved.state !== state) return setError("Sesi login Google tidak valid. Coba masuk lagi.");
    api<{ user: User }>("/auth/google/", { method: "POST", body: { code, code_verifier: saved.verifier, nonce: saved.nonce } })
      .then((r) => { setUser(r.user); router.replace(safeNext(saved.next)); })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Terjadi kesalahan."));
  }, [sp, router, setUser]);

  if (!error) return <PageLoading label="Menyelesaikan login Google…" />;
  return <AuthShell title="Login Google gagal"><Notice tone="error">{error}</Notice><Link href="/login" className="font-semibold underline">Kembali ke halaman masuk</Link></AuthShell>;
}
export default function GoogleCallback() { return <Suspense fallback={<PageLoading />}><Callback /></Suspense>; }
