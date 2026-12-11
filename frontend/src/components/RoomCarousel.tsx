"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { rupiah } from "@/lib/format";
import type { RoomType } from "@/lib/types";
import { ArrowRight } from "./Ornament";
import { RoomArt } from "./RoomRow";

const chevron = (d: "l" | "r") => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d === "l" ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7"} /></svg>
);

/** Kartu kamar yang bisa digeser (scroll-snap native). Tiga kartu terlihat di desktop; titik penanda di ponsel. */
export function RoomCarousel({ rooms }: { rooms: RoomType[] }) {
  const ref = useRef<HTMLUListElement>(null);
  const [active, setActive] = useState(0);
  const move = (dir: 1 | -1) => {
    const el = ref.current;
    if (el) el.scrollBy({ left: dir * Math.max(el.clientWidth * 0.8, 280), behavior: "smooth" });
  };
  const onScroll = () => {
    const el = ref.current;
    if (!el || el.scrollWidth <= el.clientWidth) return;
    const ratio = el.scrollLeft / (el.scrollWidth - el.clientWidth);
    setActive(Math.round(ratio * (rooms.length - 1)));
  };
  return (
    <div className="relative">
      <ul ref={ref} tabIndex={0} onScroll={onScroll} aria-label="Daftar kamar, geser untuk melihat lainnya"
        className="-mx-1 flex snap-x snap-mandatory gap-5 overflow-x-auto scroll-smooth px-1 pb-5 pt-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {rooms.map((r) => (
          <li key={r.id} className="w-[min(86%,21rem)] shrink-0 snap-start sm:w-[calc((100%-2.5rem)/3)]">
            <article className="flex h-full flex-col overflow-hidden rounded-xl bg-white shadow-[0_6px_24px_-12px_rgba(8,40,37,.25)] ring-1 ring-mist">
              <Link href={`/rooms/${r.id}`} tabIndex={-1} aria-hidden className="relative block">
                <RoomArt room={r} className="h-44 w-full sm:h-48" />
                <span className="absolute bottom-3 right-3 grid h-8 w-8 place-items-center rounded-full bg-saffron text-ink-deep shadow">{chevron("r")}</span>
              </Link>
              <div className="flex flex-1 flex-col gap-2 p-4">
                <h3 className="font-body! text-base font-semibold"><Link href={`/rooms/${r.id}`} className="hover:underline">{r.name}</Link></h3>
                <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate">
                  <span className="inline-flex items-center gap-1.5">
                    <svg aria-hidden viewBox="0 0 24 24" className="h-4 w-4 text-ink" fill="currentColor"><circle cx="12" cy="7.5" r="3.5" /><path d="M5 20c.7-4.2 3.4-6 7-6s6.3 1.8 7 6z" /></svg>
                    {r.capacity} Tamu
                  </span>
                  {r.facilities[0] && (
                    <span className="inline-flex items-center gap-1.5">
                      <svg aria-hidden viewBox="0 0 24 24" className="h-4 w-4 text-ink" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M2.5 9a14 14 0 0119 0M5.5 12.5a9.5 9.5 0 0113 0M9 16a4.5 4.5 0 016 0" /><circle cx="12" cy="19" r=".8" fill="currentColor" /></svg>
                      {r.facilities[0].name}
                    </span>
                  )}
                </p>
                <div className="mt-auto flex items-end justify-between gap-3 pt-3">
                  <p><span className="text-lg font-bold">{rupiah(r.price_per_night)}</span> <span className="text-xs text-slate">/ malam</span></p>
                  <Link href={`/rooms/${r.id}`} className="inline-flex items-center gap-1 text-xs font-medium text-saffron-deep underline underline-offset-4 hover:text-ink">Lihat Detail<ArrowRight className="h-3 w-3" /></Link>
                </div>
              </div>
            </article>
          </li>
        ))}
      </ul>
      {rooms.length > 1 && (
        <div className="mt-2 flex items-center justify-center gap-4">
          <button type="button" onClick={() => move(-1)} aria-label="Kamar sebelumnya" className="hidden h-9 w-9 place-items-center rounded-full border border-ink/30 text-ink hover:bg-ink hover:text-white sm:grid">{chevron("l")}</button>
          <div className="flex gap-2" aria-hidden>
            {rooms.map((r, i) => <span key={r.id} className={`h-2 w-2 rounded-full ${i === active ? "bg-saffron" : "bg-ink/20"}`} />)}
          </div>
          <button type="button" onClick={() => move(1)} aria-label="Kamar berikutnya" className="hidden h-9 w-9 place-items-center rounded-full border border-ink/30 text-ink hover:bg-ink hover:text-white sm:grid">{chevron("r")}</button>
        </div>
      )}
    </div>
  );
}
