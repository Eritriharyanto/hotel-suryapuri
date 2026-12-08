"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { Container, LinkButton, Notice, PageLoading } from "./ui";

/** Penjaga sisi klien khusus admin. Otorisasi sebenarnya ditegakkan backend (IsAdminRole) di setiap endpoint /api/admin/. */
export function RequireAdmin({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const path = usePathname();
  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(path)}`);
  }, [loading, user, router, path]);
  if (loading || !user) return <PageLoading label="Memeriksa sesi…" />;
  if (user.role !== "admin") {
    return (
      <Container className="py-16">
        <Notice tone="error" title="Halaman ini khusus admin">Akun Anda tidak memiliki akses ke panel admin.</Notice>
        <div className="mt-6"><LinkButton href="/" variant="quiet">Kembali ke beranda</LinkButton></div>
      </Container>
    );
  }
  return <>{children}</>;
}
