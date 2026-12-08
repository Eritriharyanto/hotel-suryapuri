"use client";

import { Badge, ListTable } from "@/components/admin";
import { Container, RoomChip } from "@/components/ui";

interface Row { id: number; room_number: string; room_type: number; room_type_name: string; floor: number | null; status: string; is_active: boolean }

export default function AdminRooms() {
  return (
    <Container className="py-8">
      <h1 className="mb-6 text-4xl sm:text-5xl">Kamar</h1>
      <p className="mb-4 max-w-[70ch] text-slate">
        Daftar kamar hotel bersifat tetap (15 kamar sesuai daftar harga), jadi kamar tidak dapat ditambah atau dihapus.
        Untuk menandai kamar Tersedia / Tidak tersedia, buka menu <strong>Status kamar</strong> di panel resepsionis.
      </p>
      <ListTable<Row> path="/admin/rooms/" empty="Belum ada kamar." columns={[
        { header: "Nomor", cell: (r) => <span className="font-semibold">{r.room_number}</span> },
        { header: "Tipe", cell: (r) => r.room_type_name },
        { header: "Kondisi", cell: (r) => <RoomChip status={r.status} /> },
        { header: "Pemesanan", cell: (r) => (r.is_active ? <Badge tone="ok">Aktif</Badge> : <Badge tone="danger">Nonaktif</Badge>) },
      ]} />
    </Container>
  );
}
