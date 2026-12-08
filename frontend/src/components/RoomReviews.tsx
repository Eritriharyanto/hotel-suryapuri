"use client";

import { useResource } from "@/lib/hooks";
import type { Paginated, PublicReview, ReviewSummary } from "@/lib/types";

export function RoomReviews({ roomTypeId }: { roomTypeId: number }) {
  const list = useResource<Paginated<PublicReview>>("/reviews/", { room_type: roomTypeId, page_size: 5 });
  const sum = useResource<ReviewSummary>("/reviews/summary/", { room_type: roomTypeId });
  if (!list.data || list.data.results.length === 0) return null;
  return (
    <section aria-labelledby="ulasan-kamar" className="mt-10">
      <h2 id="ulasan-kamar" className="text-2xl">Ulasan tamu{sum.data?.average != null && <span className="ml-3 text-lg font-normal text-slate">{sum.data.average.toFixed(1)} dari 5 · {sum.data.count} ulasan</span>}</h2>
      <ul className="mt-4 space-y-3">
        {list.data.results.map((r) => (
          <li key={r.id} className="rounded-lg bg-white p-4 ring-1 ring-mist">
            <p className="text-saffron-deep" role="img" aria-label={`${r.rating} dari 5 bintang`}>{"★".repeat(r.rating)}<span className="text-mist">{"★".repeat(5 - r.rating)}</span></p>
            {r.comment && <p className="mt-1">{r.comment}</p>}
            <p className="mt-2 text-sm text-slate">{r.reviewer}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
