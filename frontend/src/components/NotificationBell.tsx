"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { AppNotification, Paginated } from "@/lib/types";

export function NotificationBell() {
  const [count, setCount] = useState(0);
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  const refreshCount = useCallback(async () => {
    try { setCount((await api<{ count: number }>("/notifications/unread-count/")).count); } catch { /* diam: coba lagi pada interval berikutnya */ }
  }, []);

  useEffect(() => {
    void refreshCount();
    const t = setInterval(() => { if (document.visibilityState === "visible") void refreshCount(); }, 30_000);
    return () => clearInterval(t);
  }, [refreshCount]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent) { if (e.key === "Escape") setOpen(false); return; }
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [open]);

  async function toggle() {
    const next = !open;
    setOpen(next);
    if (next) {
      try { setItems((await api<Paginated<AppNotification>>("/notifications/", { query: { page_size: 10 } })).results); } catch { setItems([]); }
    }
  }
  async function markRead(n: AppNotification) {
    if (n.is_read) return;
    setItems((cur) => cur?.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)) ?? null);
    setCount((c) => Math.max(0, c - 1));
    try { await api(`/notifications/${n.id}/read/`, { method: "POST" }); } catch { void refreshCount(); }
  }
  async function readAll() {
    try { await api("/notifications/read-all/", { method: "POST" }); setItems((cur) => cur?.map((x) => ({ ...x, is_read: true })) ?? null); setCount(0); } catch { /* abaikan */ }
  }

  return (
    <div ref={box} className="relative">
      <button onClick={() => void toggle()} aria-label={count ? `Notifikasi, ${count} belum dibaca` : "Notifikasi"} aria-expanded={open}
        className="relative grid h-10 w-10 place-items-center rounded-full ring-1 ring-inset ring-white/30 hover:bg-white/10">
        <svg aria-hidden width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9Z" /><path d="M10 20a2 2 0 0 0 4 0" />
        </svg>
        {count > 0 && <span className="absolute -right-1 -top-1 grid min-w-5 place-items-center rounded-full bg-saffron px-1 text-xs font-bold text-ink-deep">{count > 9 ? "9+" : count}</span>}
      </button>
      {open && (
        <div className="fixed inset-x-3 top-[4.25rem] z-50 rounded-xl bg-white text-ink shadow-xl ring-1 ring-mist sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-96">
          <div className="flex items-center justify-between border-b border-mist px-4 py-3">
            <p className="font-display text-lg font-bold">Notifikasi</p>
            {count > 0 && <button onClick={() => void readAll()} className="text-sm font-semibold underline">Tandai semua dibaca</button>}
          </div>
          <ul className="max-h-[60vh] overflow-y-auto">
            {items === null && <li className="px-4 py-6 text-slate">Memuat…</li>}
            {items?.length === 0 && <li className="px-4 py-8 text-center text-slate">Belum ada notifikasi.</li>}
            {items?.map((n) => {
              const rid = typeof n.data?.reservation_id === "string" ? n.data.reservation_id : null;
              const body = (
                <>
                  <span className="flex items-start gap-2">
                    {!n.is_read && <span aria-label="Belum dibaca" className="mt-2 h-2 w-2 shrink-0 rounded-full bg-saffron-deep" />}
                    <span className="font-semibold">{n.title}</span>
                  </span>
                  <span className="mt-0.5 block text-sm text-slate">{n.message}</span>
                  <span className="mt-1 block text-xs text-slate">{formatDateTime(n.created_at)}</span>
                </>
              );
              return (
                <li key={n.id} className="border-b border-mist last:border-0">
                  {rid ? (
                    <Link href={`/reservations/${rid}`} onClick={() => { void markRead(n); setOpen(false); }} className="block px-4 py-3 hover:bg-paper">{body}</Link>
                  ) : (
                    <button onClick={() => void markRead(n)} className="block w-full px-4 py-3 text-left hover:bg-paper">{body}</button>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
