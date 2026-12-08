"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { RequireStaff } from "@/components/RequireStaff";
import { Container } from "@/components/ui";

const TABS: [string, string][] = [
  ["/receptionist", "Hari ini"], ["/receptionist/reservations", "Reservasi"], ["/receptionist/check-in", "Check-in"],
  ["/receptionist/check-out", "Check-out"], ["/receptionist/rooms", "Kamar"],
];

export default function ReceptionistLayout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <RequireStaff>
      <div className="bg-ink-deep">
        <Container>
          <nav aria-label="Panel resepsionis" className="-mb-px flex gap-1 overflow-x-auto">
            {TABS.map(([href, label]) => {
              const active = href === "/receptionist" ? path === href : path.startsWith(href);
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
    </RequireStaff>
  );
}
