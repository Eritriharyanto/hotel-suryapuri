import Link from "next/link";
import { formatDate } from "@/lib/format";
import type { StaffReservation } from "@/lib/types";
import { ReservationBadge, RoomChip } from "./ui";

export function ReservationRow({ r, extra }: { r: StaffReservation; extra?: React.ReactNode }) {
  return (
    <li className="grid gap-2 border-b border-mist px-4 py-3 last:border-0 sm:grid-cols-[1fr_auto] sm:items-center">
      <div>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Link href={`/receptionist/reservations/${r.id}`} className="font-display text-lg font-bold hover:underline">{r.guest_name}</Link>
          <span className="text-sm text-slate">{r.reservation_code}</span>
          <ReservationBadge status={r.status} />
        </p>
        <p className="text-sm text-slate">
          {formatDate(r.check_in_date)} – {formatDate(r.check_out_date)} · {r.nights} malam · {r.guest_count} tamu
        </p>
        <p className="mt-1 flex flex-wrap gap-2 text-sm">
          {r.rooms.filter((x) => x.is_active || r.status === "checked_out").map((x) => (
            <span key={x.room_id} className="inline-flex items-center gap-1.5"><strong>{x.room_number}</strong> {x.room_type} <RoomChip status={x.room_status} /></span>
          ))}
        </p>
      </div>
      {extra}
    </li>
  );
}
