import Link from "next/link";
import { rupiah } from "@/lib/format";
import type { RoomType } from "@/lib/types";
import { LinkButton } from "./ui";

export function RoomArt({ room, className = "" }: { room: RoomType; className?: string }) {
  const img = room.images[0];
  if (img) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={img.image_url} alt={img.alt_text || room.name} loading="lazy" className={`object-cover ${className}`} />;
  }
  // Belum ada foto: placeholder bergaya fasad. Dekoratif, nama kamar tetap ada sebagai teks di halaman.
  return (
    <div role="img" aria-label={`Foto ${room.name} belum tersedia`} className={`room-art relative grid place-items-center overflow-hidden ${className}`}>
      <svg aria-hidden viewBox="0 0 24 24" className="h-9 w-9 text-ink/25" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="9" cy="10" r="1.6" /><path d="M21 16l-5-5-8 8" /></svg>
    </div>
  );
}

interface Props {
  room: RoomType;
  stay?: { check_in: string; check_out: string; guests: string; nights: number; available: number; canAccommodate: boolean };
}

export function RoomRow({ room, stay }: Props) {
  const total = stay ? Number(room.price_per_night) * stay.nights : null;
  const bookable = stay && stay.canAccommodate && stay.available > 0;
  const bookHref = stay ? `/booking?${new URLSearchParams({ room_type: String(room.id), check_in: stay.check_in, check_out: stay.check_out, guests: stay.guests })}` : "";
  return (
    <article className="grid overflow-hidden rounded-lg bg-white ring-1 ring-mist sm:grid-cols-[17rem_1fr_auto]">
      <Link href={`/rooms/${room.id}`} tabIndex={-1} aria-hidden className="block">
        <RoomArt room={room} className="h-48 w-full sm:h-full" />
      </Link>
      <div className="flex flex-col gap-3 p-5">
        <h3 className="text-2xl"><Link href={`/rooms/${room.id}`} className="hover:underline">{room.name}</Link></h3>
        <p className="line-clamp-2 max-w-[60ch] text-slate">{room.description}</p>
        <p className="text-sm font-medium">
          Maks. {room.capacity} tamu{room.size ? ` · ${Number(room.size)} m²` : ""}
        </p>
        {room.room_numbers && room.room_numbers.length > 0 && <p className="text-sm text-slate">Kamar nomor {room.room_numbers.join(", ")}</p>}
        {room.facilities.length > 0 && (
          <p className="text-sm text-slate">{room.facilities.slice(0, 5).map((f) => f.name).join(", ")}{room.facilities.length > 5 ? ` +${room.facilities.length - 5}` : ""}</p>
        )}
      </div>
      <div className="flex items-end justify-between gap-4 border-t border-mist bg-paper/60 p-5 sm:min-w-56 sm:flex-col sm:items-end sm:justify-between sm:border-l sm:border-t-0">
        <div className="sm:text-right">
          <p className="font-display text-2xl font-bold">{rupiah(room.price_per_night)}</p>
          <p className="text-sm text-slate">per malam, belum termasuk pajak</p>
          {stay && total !== null && <p className="mt-1 text-sm font-medium">{rupiah(total)} untuk {stay.nights} malam</p>}
          {stay && bookable && stay.available <= 2 && <p className="mt-1 text-sm font-semibold text-danger">Sisa {stay.available} kamar</p>}
        </div>
        {!stay ? (
          <LinkButton href={`/rooms/${room.id}`} variant="quiet">Lihat detail</LinkButton>
        ) : bookable ? (
          <LinkButton href={bookHref}>Pesan</LinkButton>
        ) : (
          <p className="max-w-48 text-right text-sm font-semibold text-danger">
            {stay.available > 0 && !stay.canAccommodate ? "Tidak muat untuk jumlah tamu ini" : "Tidak tersedia: semua kamar sudah dipesan di tanggal ini"}
          </p>
        )}
      </div>
    </article>
  );
}
