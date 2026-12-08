"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { GalleryImage } from "@/lib/types";

/**
 * Carousel foto yang bisa digeser: swipe (sentuh), drag (mouse), tombol panah, keyboard ←/→, dan indikator.
 * Basis: scroll-snap native (halus & tersedia bagi teknologi bantu), bukan transform JS.
 * Autoplay berhenti saat disentuh/hover/fokus dan tidak berjalan bila pengguna memilih "kurangi gerakan".
 */
export function PhotoCarousel({ slides, autoplayMs = 6500, className = "", children }: {
  slides: GalleryImage[]; autoplayMs?: number; className?: string; children?: React.ReactNode;
}) {
  const track = useRef<HTMLDivElement>(null);
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [reduced, setReduced] = useState(true);
  const drag = useRef<{ x: number; left: number; moved: boolean; dx: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const count = slides.length;

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const on = () => setReduced(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  const goTo = useCallback((i: number) => {
    const el = track.current;
    if (!el || count === 0) return;
    const n = (i + count) % count;
    el.scrollTo({ left: n * el.clientWidth, behavior: reduced ? "auto" : "smooth" });
  }, [count, reduced]);

  function onScroll() {
    const el = track.current;
    if (el && el.clientWidth) setIndex(Math.round(el.scrollLeft / el.clientWidth));
  }

  useEffect(() => {
    if (count < 2 || paused || reduced) return;
    const t = setInterval(() => goTo(index + 1), autoplayMs);
    return () => clearInterval(t);
  }, [count, paused, reduced, index, autoplayMs, goTo]);

  function onPointerDown(e: React.PointerEvent) {
    if (e.pointerType !== "mouse" || e.button !== 0 || !track.current) return;
    drag.current = { x: e.clientX, left: track.current.scrollLeft, moved: false, dx: 0 };
  }
  function onPointerMove(e: React.PointerEvent) {
    const d = drag.current, el = track.current;
    if (!d || !el) return;
    const dx = e.clientX - d.x;
    d.dx = dx;
    if (!d.moved && Math.abs(dx) > 5) { d.moved = true; setDragging(true); }
    if (d.moved) el.scrollLeft = d.left - dx;
  }
  function endDrag() {
    const d = drag.current, el = track.current;
    drag.current = null;
    if (!d?.moved || !el) return;
    setDragging(false);
    // Geser lebih dari 12% lebar -> pindah satu slide; kurang dari itu kembali ke slide awal.
    const start = Math.round(d.left / el.clientWidth);
    const step = d.dx < -el.clientWidth * 0.12 ? 1 : d.dx > el.clientWidth * 0.12 ? -1 : 0;
    goTo(Math.max(0, Math.min(count - 1, start + step)));
  }
  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowRight") { e.preventDefault(); goTo(index + 1); }
    if (e.key === "ArrowLeft") { e.preventDefault(); goTo(index - 1); }
  }

  if (count === 0) return null;
  const current = slides[Math.min(index, count - 1)];

  return (
    <section
      aria-roledescription="carousel" aria-label="Foto hotel"
      className={`group relative isolate overflow-hidden bg-ink-deep ${className}`}
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}
      onTouchStart={() => setPaused(true)} onTouchEnd={() => setPaused(false)}
    >
      <div
        ref={track} tabIndex={0} onKeyDown={onKeyDown} onScroll={onScroll}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={endDrag} onPointerLeave={endDrag}
        aria-label="Geser untuk melihat foto lainnya"
        className={`flex h-full w-full overflow-x-auto overscroll-x-contain [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${dragging ? "cursor-grabbing select-none" : "cursor-grab snap-x snap-mandatory"}`}
      >
        {slides.map((s, i) => (
          <figure key={s.id} role="group" aria-roledescription="slide" aria-label={`${i + 1} dari ${count}`} className="relative h-full w-full shrink-0 snap-center">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={s.image_url} alt={s.alt_text || s.title || "Foto hotel"} draggable={false}
              loading={i === 0 ? "eager" : "lazy"} className="h-full w-full object-cover" />
          </figure>
        ))}
      </div>

      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[linear-gradient(to_top,rgba(10,15,45,.82),rgba(10,15,45,.15)_45%,rgba(10,15,45,.35))]" />
      {children}

      {count > 1 && (
        <>
          <button type="button" onClick={() => goTo(index - 1)} aria-label="Foto sebelumnya"
            className="absolute left-3 top-1/2 hidden h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow transition hover:bg-white sm:grid">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M15 5l-7 7 7 7" /></svg>
          </button>
          <button type="button" onClick={() => goTo(index + 1)} aria-label="Foto berikutnya"
            className="absolute right-3 top-1/2 hidden h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow transition hover:bg-white sm:grid">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M9 5l7 7-7 7" /></svg>
          </button>
          <div className="absolute bottom-[4.5rem] right-4 flex items-center gap-1.5 sm:right-8" role="tablist" aria-label="Pilih foto">
            {slides.map((s, i) => (
              <button key={s.id} type="button" role="tab" aria-selected={i === index} aria-label={`Foto ${i + 1}`} onClick={() => goTo(i)}
                className="grid h-6 place-items-center px-0.5">
                <span className={`block h-1.5 rounded-full transition-all ${i === index ? "w-8 bg-saffron" : "w-3 bg-white/60 hover:bg-white"}`} />
              </button>
            ))}
          </div>
        </>
      )}
      <p className="sr-only" aria-live="polite">{current.caption || current.title}</p>
    </section>
  );
}
