"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { Container, LinkButton, Notice, PageLoading } from "./ui";

/** Penjaga sisi klien. Hanya kenyamanan UX: keamanan sebenarnya ada di backend (RBAC di tiap endpoint). */
export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    // window.location dipakai (bukan useSearchParams) agar halaman tetap bisa di-prerender tanpa Suspense.
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(path + window.location.search)}`);
  }, [loading, user, router, path]);

  if (loading || !user) return <PageLoading label="Memeriksa sesi…" />;
  if (user.role !== "customer") {
    return (
      <Container className="py-16">
        <Notice tone="info" title="Halaman ini untuk akun pelanggan">
          Akun {user.role === "admin" ? "admin" : "resepsionis"} memakai panel staf.
          <div className="mt-3"><LinkButton href="/receptionist">Buka panel resepsionis</LinkButton></div>
        </Notice>
      </Container>
    );
  }
  return <>{children}</>;
}
