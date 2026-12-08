"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo } from "react";
import { RoomRow } from "@/components/RoomRow";
import { SearchBar } from "@/components/SearchBar";
import { Container, Empty, Notice, PageLoading } from "@/components/ui";
import { useResource } from "@/lib/hooks";
import { formatDate } from "@/lib/format";
import type { AvailabilityResponse, Paginated, RoomType } from "@/lib/types";

function Results() {
  const sp = useSearchParams();
  const router = useRouter();
  const check_in = sp.get("check_in") ?? "";
  const check_out = sp.get("check_out") ?? "";
  const guests = sp.get("guests") ?? "2";
  const dated = Boolean(check_in && check_out);

  const avail = useResource<AvailabilityResponse>(dated ? "/rooms/availability/" : null, { check_in_date: check_in, check_out_date: check_out, guests });
  const all = useResource<Paginated<RoomType>>(dated ? null : "/rooms/", { ordering: "price_per_night", page_size: 50 });
  const initial = useMemo(() => (dated ? { check_in, check_out, guests } : undefined), [dated, check_in, check_out, guests]);

  const loading = dated ? avail.loading : all.loading;
  const error = dated ? avail.error : all.error;
  const rows = dated
    ? avail.data?.results.map((r) => ({ room: r.room_type, stay: { check_in, check_out, guests, nights: avail.data!.nights, available: r.available_rooms, canAccommodate: r.can_accommodate } }))
    : all.data?.results.map((room) => ({ room, stay: undefined }));
  const fieldErrors = error?.fields ?? {};

  return (
    <Container className="py-10">
      <h1 className="text-4xl sm:text-5xl">Kamar</h1>
      <div className="mt-6"><SearchBar initial={initial} submitLabel="Perbarui" onSearch={(v) => router.push(`/rooms?${new URLSearchParams(v as unknown as Record<string, string>)}`)} /></div>

      {dated && avail.data && (
        <p className="mt-6 font-medium">{formatDate(check_in)} – {formatDate(check_out)} · {avail.data.nights} malam · {guests} tamu</p>
      )}
      <div className="mt-6 grid gap-5" aria-live="polite">
        {loading && <PageLoading label="Mencari kamar…" />}
        {error && (
          <Notice tone="error" title="Pencarian belum berhasil">
            {Object.values(fieldErrors).length ? Object.values(fieldErrors).join(" ") : error.message}
          </Notice>
        )}
        {!loading && !error && rows?.length === 0 && <Empty title="Tidak ada kamar yang cocok">Coba ubah tanggal atau jumlah tamu.</Empty>}
        {!loading && rows?.map(({ room, stay }) => <RoomRow key={room.id} room={room} stay={stay} />)}
      </div>
    </Container>
  );
}

export default function RoomsPage() {
  return <Suspense fallback={<PageLoading />}><Results /></Suspense>;
}
