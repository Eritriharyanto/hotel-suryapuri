"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { Container, LinkButton, Notice, PageLoading } from "./ui";

/** Penjaga sisi klien untuk panel staf (receptionist/admin). Otorisasi sebenarnya ditegakkan backend di setiap endpoint. */
export function RequireStaff({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(path + window.location.search)}`);
  }, [loading, user, router, path]);

  if (loading || !user) return <PageLoading label="Memeriksa sesi…" />;
  if (user.role !== "receptionist" && user.role !== "admin") {
    return (
      <Container className="py-16">
        <Notice tone="error" title="Halaman ini khusus staf hotel">Akun Anda tidak memiliki akses ke panel resepsionis.</Notice>
        <div className="mt-6"><LinkButton href="/" variant="quiet">Kembali ke beranda</LinkButton></div>
      </Container>
    );
  }
  return <>{children}</>;
}
