"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import { config } from "@/lib/config";
import { Container, LinkButton } from "./ui";
import { NotificationBell } from "./NotificationBell";

function Wordmark() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-display text-2xl font-bold tracking-wide" aria-label={`${config.hotelName}, beranda`}>
      <svg aria-hidden viewBox="0 0 32 32" className="h-8 w-8">
        <rect width="32" height="32" rx="2" fill="#1d2352" />
        <circle cx="16" cy="19" r="7" fill="#e0a63a" />
        <rect x="0" y="19" width="32" height="13" fill="#1d2352" />
        <rect x="5" y="22" width="22" height="2.5" rx="1.2" fill="#fff" fillOpacity=".35" />
      </svg>
      {config.hotelName}
    </Link>
  );
}

export function Header() {
  const { user, loading, logout } = useAuth();
  const path = usePathname();
  const [menu, setMenu] = useState(false);
  const accountRef = useRef<HTMLDetailsElement>(null);
  const isStaff = user?.role === "receptionist" || user?.role === "admin";

  useEffect(() => { setMenu(false); accountRef.current?.removeAttribute("open"); }, [path]);

  const link = (href: string, text: string) => (
    <Link href={href} aria-current={path === href || path.startsWith(href + "/") ? "page" : undefined}
      className="rounded px-1 py-0.5 text-sm font-semibold uppercase tracking-[0.12em] text-ink/80 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:underline aria-[current=page]:decoration-saffron aria-[current=page]:decoration-4 aria-[current=page]:underline-offset-8">
      {text}
    </Link>
  );

  return (
    <header className="sticky top-0 z-40 border-b-2 border-saffron/60 bg-paper/95 backdrop-blur">
      <Container className="flex h-16 items-center justify-between gap-4">
        <Wordmark />
        <nav aria-label="Utama" className="hidden items-center gap-6 sm:flex">
          {link("/rooms", "Kamar & Suite")}
          {user && (isStaff ? link(user.role === "admin" ? "/admin" : "/receptionist", user.role === "admin" ? "Panel admin" : "Panel resepsionis") : link("/reservations", "Reservasi saya"))}
        </nav>
        <div className="flex items-center gap-2">
          {user && <NotificationBell />}
          {loading ? null : user ? (
            <details ref={accountRef} className="relative">
              <summary className="flex h-10 cursor-pointer list-none items-center gap-2 rounded-md px-3 font-semibold ring-1 ring-inset ring-mist hover:bg-white">
                <span aria-hidden className="grid h-6 w-6 place-items-center rounded-full bg-ink text-xs text-white">{user.name.slice(0, 1).toUpperCase()}</span>
                <span className="hidden max-w-[10ch] truncate sm:inline">{user.name.split(" ")[0]}</span>
              </summary>
              <div className="absolute right-0 mt-2 w-52 rounded-md bg-white p-1.5 shadow-lg ring-1 ring-mist">
                <p className="truncate px-3 py-2 text-sm text-slate">{user.email}</p>
                <Link href="/profile" className="block rounded px-3 py-2 hover:bg-paper">Profil</Link>
                {isStaff
                  ? <Link href={user?.role === "admin" ? "/admin" : "/receptionist"} className="block rounded px-3 py-2 hover:bg-paper sm:hidden">{user?.role === "admin" ? "Panel admin" : "Panel resepsionis"}</Link>
                  : <Link href="/reservations" className="block rounded px-3 py-2 hover:bg-paper sm:hidden">Reservasi saya</Link>}
                <button onClick={() => void logout()} className="block w-full rounded px-3 py-2 text-left hover:bg-paper">Keluar</button>
              </div>
            </details>
          ) : (
            <>
              <Link href={`/login?next=${encodeURIComponent(path)}`} className="hidden rounded px-3 py-2 text-sm font-semibold uppercase tracking-[0.12em] hover:bg-white sm:inline">Masuk</Link>
              <LinkButton href="/rooms" className="!py-2 uppercase tracking-wider">Pesan<span className="hidden sm:inline">&nbsp;sekarang</span></LinkButton>
            </>
          )}
          <button className="grid h-10 w-10 place-items-center rounded-md ring-1 ring-inset ring-mist sm:hidden" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
            <span aria-hidden className="text-lg leading-none">{menu ? "✕" : "☰"}</span>
          </button>
        </div>
      </Container>
      {menu && (
        <nav aria-label="Menu seluler" className="border-t border-mist bg-paper px-5 pb-4 pt-2 sm:hidden">
          <div className="flex flex-col gap-1 text-lg">
            <Link href="/rooms" className="py-2">Kamar</Link>
            {user ? <Link href={user.role === "admin" ? "/admin" : isStaff ? "/receptionist" : "/reservations"} className="py-2">{user.role === "admin" ? "Panel admin" : isStaff ? "Panel resepsionis" : "Reservasi saya"}</Link> : <Link href="/login" className="py-2">Masuk</Link>}
          </div>
        </nav>
      )}
    </header>
  );
}
