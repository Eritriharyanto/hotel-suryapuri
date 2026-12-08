"use client";

import Link from "next/link";
import { useRef } from "react";
import { rupiah } from "@/lib/format";
import type { RoomType } from "@/lib/types";
import { RoomArt } from "./RoomRow";

/** Kartu kamar yang bisa digeser (scroll-snap native + tombol panah). */
export function RoomCarousel({ rooms }: { rooms: RoomType[] }) {
  const ref = useRef<HTMLUListElement>(null);
  const move = (dir: 1 | -1) => {
    const el = ref.current;
    if (el) el.scrollBy({ left: dir * Math.max(el.clientWidth * 0.8, 280), behavior: "smooth" });
  };
  return (
    <div className="relative">
      <ul ref={ref} tabIndex={0} aria-label="Daftar kamar, geser untuk melihat lainnya"
        className="flex snap-x snap-mandatory gap-5 overflow-x-auto scroll-smooth pb-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {rooms.map((r) => (
          <li key={r.id} className="w-[min(82vw,21rem)] shrink-0 snap-start">
            <article className="flex h-full flex-col overflow-hidden bg-white ring-1 ring-mist">
              <Link href={`/rooms/${r.id}`} tabIndex={-1} aria-hidden><RoomArt room={r} className="h-52 w-full" /></Link>
              <div className="flex flex-1 flex-col gap-2 p-5">
                <h3 className="text-2xl"><Link href={`/rooms/${r.id}`} className="hover:underline">{r.name}</Link></h3>
                <p className="line-clamp-2 text-sm text-slate">{r.description}</p>
                <p className="text-sm">Maks. {r.capacity} tamu{r.size ? ` · ${Number(r.size)} m²` : ""}</p>
                <p className="mt-auto pt-3"><span className="font-display text-2xl font-bold">{rupiah(r.price_per_night)}</span> <span className="text-sm text-slate">/ malam</span></p>
                <Link href={`/rooms/${r.id}`} className="mt-2 border border-ink px-4 py-2 text-center text-sm font-semibold uppercase tracking-wider text-ink transition hover:bg-ink hover:text-white">Periksa detailnya</Link>
              </div>
            </article>
          </li>
        ))}
      </ul>
      {rooms.length > 1 && (
        <div className="mt-4 flex justify-center gap-3">
          {([-1, 1] as const).map((d) => (
            <button key={d} type="button" onClick={() => move(d)} aria-label={d < 0 ? "Kamar sebelumnya" : "Kamar berikutnya"}
              className="grid h-10 w-10 place-items-center rounded-full border border-ink/30 text-ink hover:bg-ink hover:text-white">
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7"} /></svg>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
