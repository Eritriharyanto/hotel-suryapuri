"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useResource } from "@/lib/hooks";
import type { Paginated } from "@/lib/types";
import { Button, Notice, Textarea } from "./ui";

interface Mine { id: number; rating: number; comment: string; status: string }

/** Form review di halaman reservasi yang sudah check-out. Satu review per reservasi; boleh diubah sendiri. */
export function ReviewForm({ reservationId }: { reservationId: string }) {
  const { data, loading, reload } = useResource<Paginated<Mine>>("/reviews/mine/", { reservation: reservationId });
  const existing = data?.results[0] ?? null;
  const [rating, setRating] = useState<number | null>(null);
  const [comment, setComment] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  if (loading && !data) return null;

  const r = rating ?? existing?.rating ?? 0;
  const c = comment ?? existing?.comment ?? "";
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!r) return setMsg({ tone: "error", text: "Pilih rating 1 sampai 5 bintang." });
    setBusy(true); setMsg(null);
    try {
      if (existing) await api(`/reviews/mine/${existing.id}/`, { method: "PATCH", body: { rating: r, comment: c } });
      else await api("/reviews/mine/", { method: "POST", body: { reservation_id: reservationId, rating: r, comment: c } });
      setMsg({ tone: "success", text: existing ? "Review diperbarui." : "Terima kasih, review Anda tersimpan." });
      reload();
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof ApiError ? (err.fields.reservation_id ?? err.fields.rating ?? err.message) : "Review gagal disimpan." });
    } finally { setBusy(false); }
  }
  return (
    <section aria-labelledby="rev">
      <h2 id="rev" className="text-2xl">{existing ? "Review Anda" : "Bagaimana menginap Anda?"}</h2>
      <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
        <fieldset>
          <legend className="mb-1 text-sm font-semibold">Rating</legend>
          <div className="flex gap-1">
            {[1, 2, 3, 4, 5].map((i) => (
              <label key={i} className="cursor-pointer">
                <input type="radio" name="rating" value={i} checked={r === i} onChange={() => setRating(i)} className="peer sr-only" />
                <span className="sr-only">{i} bintang</span>
                <svg viewBox="0 0 20 20" aria-hidden className={`h-9 w-9 rounded transition peer-focus-visible:outline peer-focus-visible:outline-[3px] peer-focus-visible:outline-saffron ${i <= r ? "text-saffron-deep" : "text-mist"}`} fill="currentColor"><path d="M10 2l2.4 5 5.4.7-4 3.8 1 5.4L10 14.3 5.2 16.9l1-5.4-4-3.8L7.6 7z" /></svg>
              </label>
            ))}
          </div>
        </fieldset>
        <Textarea rows={4} maxLength={2000} value={c} onChange={(e) => setComment(e.target.value)} placeholder="Ceritakan pengalaman Anda (opsional)" aria-label="Komentar" />
        {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
        <Button type="submit" loading={busy}>{existing ? "Perbarui review" : "Kirim review"}</Button>
      </form>
    </section>
  );
}
