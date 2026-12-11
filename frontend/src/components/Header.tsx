"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import { config } from "@/lib/config";
import { ArrowRight } from "./Ornament";
import { Container } from "./ui";
import { NotificationBell } from "./NotificationBell";

/** Lambang emas: kelopak melingkar bergaya ornamen Jawa. */
export function Mark({ className = "h-10 w-10" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 48 48" className={className} fill="none" stroke="#e4b45c" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round">
      <path d="M24 5c4 5 4 11 0 16-4-5-4-11 0-16z" />
      <path d="M10 14c6 0 11 3 12 9-6 1-11-2-12-9zM38 14c-6 0-11 3-12 9 6 1 11-2 12-9z" />
      <path d="M5 28c6-2 12 0 15 5-6 3-12 1-15-5zM43 28c-6-2-12 0-15 5 6 3 12 1 15-5z" />
      <path d="M12 42c4-7 9-10 12-10s8 3 12 10" />
    </svg>
  );
}

function Wordmark() {
  return (
    <Link href="/" className="flex items-center gap-2.5" aria-label={`${config.hotelName}, beranda`}>
      <Mark />
      <span className="max-w-[9.5rem] font-display text-lg font-semibold leading-[1.15] text-white sm:text-xl">{config.hotelName}</span>
    </Link>
  );
}

const NAV = [
  { href: "/", label: "Beranda" },
  { href: "/rooms", label: "Kamar" },
  { href: "/#tentang", label: "Tentang" },
  { href: "/#destinasi", label: "Destinasi" },
  { href: "/#kontak", label: "Kontak" },
];

export function Header() {
  const { user, loading, logout } = useAuth();
  const path = usePathname();
  const [menu, setMenu] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const accountRef = useRef<HTMLDetailsElement>(null);
  const isStaff = user?.role === "receptionist" || user?.role === "admin";
  const home = path === "/";
  const panelHref = user?.role === "admin" ? "/admin" : isStaff ? "/receptionist" : "/reservations";
  const panelText = user?.role === "admin" ? "Panel admin" : isStaff ? "Panel resepsionis" : "Reservasi saya";

  useEffect(() => { setMenu(false); accountRef.current?.removeAttribute("open"); }, [path]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  // Di beranda header melayang di atas hero (transparan), lalu menjadi hijau saat digulir. Di halaman lain selalu hijau.
  const solid = !home || scrolled || menu;
  const current = (href: string) => (href === "/" ? path === "/" : !href.includes("#") && (path === href || path.startsWith(href + "/")));

  return (
    <header className={`${home ? "fixed inset-x-0" : "sticky"} top-0 z-40 transition-colors duration-300 ${solid ? "bg-ink-deep/95 shadow-[0_1px_0_rgba(228,180,92,.25)] backdrop-blur" : "bg-transparent"}`}>
      <Container className="flex h-[4.5rem] items-center justify-between gap-4">
        <Wordmark />
        <nav aria-label="Utama" className="hidden items-center gap-8 md:flex">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} aria-current={current(n.href) ? "page" : undefined}
              className="border-b-2 border-transparent py-1 text-sm font-medium text-white/85 hover:text-white aria-[current=page]:border-saffron aria-[current=page]:text-white">
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <Link href="/rooms" aria-label="Cari kamar" className="hidden h-10 w-10 place-items-center rounded-full text-white hover:bg-white/10 md:grid">
            <svg aria-hidden viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
          </Link>
          {user && <NotificationBell />}
          {loading ? null : user ? (
            <details ref={accountRef} className="relative">
              <summary className="flex h-10 cursor-pointer list-none items-center gap-2 rounded-full px-3 font-semibold text-white ring-1 ring-inset ring-white/30 hover:bg-white/10">
                <span aria-hidden className="grid h-6 w-6 place-items-center rounded-full bg-saffron text-xs text-ink-deep">{user.name.slice(0, 1).toUpperCase()}</span>
                <span className="hidden max-w-[10ch] truncate sm:inline">{user.name.split(" ")[0]}</span>
              </summary>
              <div className="absolute right-0 mt-2 w-56 rounded-xl bg-white p-1.5 text-ink shadow-lg ring-1 ring-mist">
                <p className="truncate px-3 py-2 text-sm text-slate">{user.email}</p>
                <Link href="/profile" className="block rounded-lg px-3 py-2 hover:bg-paper">Profil</Link>
                <Link href={panelHref} className="block rounded-lg px-3 py-2 hover:bg-paper">{panelText}</Link>
                <button onClick={() => void logout()} className="block w-full rounded-lg px-3 py-2 text-left hover:bg-paper">Keluar</button>
              </div>
            </details>
          ) : (
            <Link href={`/login?next=${encodeURIComponent(path)}`} className="hidden rounded-full px-3 py-2 text-sm font-medium text-white hover:bg-white/10 sm:inline">Masuk</Link>
          )}
          <Link href="/rooms" className="inline-flex items-center gap-2 rounded-full bg-saffron px-4 py-2 text-sm font-semibold text-ink-deep hover:bg-[#f0c677] max-sm:hidden">
            Reservasi<ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <button className="grid h-10 w-10 place-items-center rounded-full text-white ring-1 ring-inset ring-white/30 md:hidden" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
            <svg aria-hidden viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">{menu ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}</svg>
          </button>
        </div>
      </Container>
      {menu && (
        <nav aria-label="Menu seluler" className="border-t border-white/10 bg-ink-deep px-5 pb-5 pt-2 md:hidden">
          <div className="flex flex-col text-lg text-white">
            {NAV.map((n) => <Link key={n.href} href={n.href} className="py-2.5">{n.label}</Link>)}
            {!user && !loading && <Link href={`/login?next=${encodeURIComponent(path)}`} className="py-2.5">Masuk</Link>}
            <Link href="/rooms" className="mt-3 inline-flex items-center justify-center gap-2 rounded-full bg-saffron px-5 py-3 text-base font-semibold text-ink-deep">Reservasi sekarang<ArrowRight /></Link>
          </div>
        </nav>
      )}
    </header>
  );
}
