"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { RoomArt } from "@/components/RoomRow";
import { SearchBar } from "@/components/SearchBar";
import { Container, Notice, PageLoading } from "@/components/ui";
import { RoomReviews } from "@/components/RoomReviews";
import { useResource } from "@/lib/hooks";
import { rupiah } from "@/lib/format";
import type { RoomType } from "@/lib/types";

export default function RoomDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: room, error, loading } = useResource<RoomType>(`/rooms/${id}/`);

  if (loading) return <PageLoading />;
  if (error || !room) {
    return (
      <Container className="py-16">
        <Notice tone="error" title={error?.status === 404 ? "Kamar tidak ditemukan" : "Kamar belum bisa dimuat"}>
          {error?.status === 404 ? "Tipe kamar ini tidak ada atau sudah tidak ditawarkan." : error?.message}
        </Notice>
        <p className="mt-6"><Link href="/rooms" className="font-semibold underline">Kembali ke daftar kamar</Link></p>
      </Container>
    );
  }
  return (
    <Container className="py-10">
      <p className="mb-4 text-sm"><Link href="/rooms" className="underline">Kamar</Link> / {room.name}</p>
      <div className="grid gap-10 lg:grid-cols-[1.4fr_1fr]">
        <div>
          <RoomArt room={room} className="h-72 w-full rounded-lg sm:h-96" />
          {room.images.length > 1 && (
            <ul className="mt-3 grid grid-cols-4 gap-3">
              {room.images.slice(1, 5).map((im) => (
                // eslint-disable-next-line @next/next/no-img-element
                <li key={im.id}><img src={im.image_url} alt={im.alt_text || room.name} loading="lazy" className="aspect-[4/3] w-full rounded object-cover" /></li>
              ))}
            </ul>
          )}
          <h1 className="mt-8 text-4xl sm:text-5xl">{room.name}</h1>
          <p className="mt-2 font-medium">Maks. {room.capacity} tamu{room.size ? ` · ${Number(room.size)} m²` : ""}</p>
          <p className="mt-5 max-w-[62ch] whitespace-pre-line text-lg text-slate">{room.description}</p>
          {room.facilities.length > 0 && (
            <>
              <h2 className="mt-10 text-2xl">Fasilitas</h2>
              <ul className="mt-4 grid gap-x-8 gap-y-2 sm:grid-cols-2">
                {room.facilities.map((f) => (
                  <li key={f.id} className="border-b border-mist py-2"><span className="font-semibold">{f.name}</span>{f.description && <span className="block text-sm text-slate">{f.description}</span>}</li>
                ))}
              </ul>
            </>
          )}
          <RoomReviews roomTypeId={room.id} />
        </div>
        <aside className="lg:sticky lg:top-24 lg:self-start">
          <div className="rounded-lg bg-ink-deep p-6 text-white">
            <p className="font-display text-3xl font-bold">{rupiah(room.price_per_night)}</p>
            <p className="text-sm text-white/70">per malam, belum termasuk pajak dan layanan</p>
          </div>
          <h2 className="mb-3 mt-6 text-xl">Cek tanggal</h2>
          <SearchBar submitLabel="Cek ketersediaan" onSearch={(v) => router.push(`/rooms?${new URLSearchParams(v as unknown as Record<string, string>)}`)} />
        </aside>
      </div>
    </Container>
  );
}
