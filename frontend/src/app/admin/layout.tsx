"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { RequireAdmin } from "@/components/RequireAdmin";
import { Container } from "@/components/ui";

const TABS: [string, string][] = [
  ["/admin", "Ringkasan"], ["/admin/reports", "Laporan"], ["/admin/reservations", "Reservasi"], ["/admin/payments", "Pembayaran"],
  ["/admin/room-types", "Tipe kamar"], ["/admin/rooms", "Kamar"], ["/admin/gallery", "Galeri"], ["/admin/promotions", "Promo"],
  ["/admin/reviews", "Review"], ["/admin/users", "Pengguna"], ["/admin/settings", "Pengaturan"], ["/admin/audit", "Audit"], ["/receptionist", "Resepsionis"],
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <RequireAdmin>
      <div className="bg-ink-deep">
        <Container>
          <nav aria-label="Panel admin" className="-mb-px flex gap-1 overflow-x-auto">
            {TABS.map(([href, label]) => {
              const active = href === "/admin" ? path === href : path.startsWith(href);
              return (
                <Link key={href} href={href} aria-current={active ? "page" : undefined}
                  className="whitespace-nowrap border-b-4 border-transparent px-4 py-3 font-semibold text-white/70 hover:text-white aria-[current=page]:border-saffron aria-[current=page]:text-white">
                  {label}
                </Link>
              );
            })}
          </nav>
        </Container>
      </div>
      {children}
    </RequireAdmin>
  );
}
