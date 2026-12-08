"use client";

import { useRef, useState } from "react";
import { Badge, ListTable, useAction } from "@/components/admin";
import { Button, Container, Field, Input, Modal, Notice, Select, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { rupiah } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { Facility, Paginated, RoomImage } from "@/lib/types";

interface Row { room_numbers?: string[]; id: number; name: string; description: string; capacity: number; size: string | null; price_per_night: string; status: string; facilities: Facility[]; images: RoomImage[] }
const EMPTY = { name: "", description: "", capacity: "2", size: "", price_per_night: "", status: "active", facility_ids: [] as number[] };

function ImageManager({ roomTypeId, images, onChange }: { roomTypeId: number; images: RoomImage[]; onChange: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const act = useAction();
  async function upload(file: File) {
    const fd = new FormData();
    fd.append("room_type", String(roomTypeId)); fd.append("image", file); fd.append("sort_order", String(images.length));
    const r = await act.run(() => api("/admin/room-images/", { method: "POST", body: fd }));
    if (r) onChange();
    if (input.current) input.current.value = "";
  }
  async function remove(id: number) {
    const r = await act.run(() => api(`/admin/room-images/${id}/`, { method: "DELETE" }));
    if (r !== undefined || !act.error) onChange();
  }
  return (
    <div className="space-y-3">
      <p className="text-sm font-semibold">Foto kamar ({images.length}/10)</p>
      <ul className="grid grid-cols-3 gap-3">
        {images.map((im) => (
          <li key={im.id} className="relative overflow-hidden rounded-md ring-1 ring-mist">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={im.image_url} alt={im.alt_text || "Foto kamar"} className="aspect-[4/3] w-full object-cover" />
            <button type="button" onClick={() => remove(im.id)} aria-label="Hapus foto" className="absolute right-1 top-1 rounded bg-white/95 px-2 py-0.5 text-xs font-semibold text-danger">Hapus</button>
          </li>
        ))}
      </ul>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" aria-label="Unggah foto kamar" disabled={act.busy || images.length >= 10}
        onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} className="block text-sm" />
      <p className="text-sm text-slate">JPEG, PNG, atau WEBP, maksimal 5 MB, minimal 400 px. Foto diproses ulang di server.</p>
      {act.error && <Notice tone="error">{act.fields.image ?? act.error.message}</Notice>}
    </div>
  );
}

function Facilities() {
  const [tick, setTick] = useState(0);
  const { data } = useResource<Paginated<Facility>>("/admin/facilities/", { page_size: 100, _r: tick });
  const [name, setName] = useState("");
  const act = useAction();
  async function add(e: React.FormEvent) {
    e.preventDefault();
    const r = await act.run(() => api("/admin/facilities/", { method: "POST", body: { name: name.trim() } }));
    if (r) { setName(""); setTick((t) => t + 1); }
  }
  async function del(id: number) {
    await act.run(() => api(`/admin/facilities/${id}/`, { method: "DELETE" }));
    setTick((t) => t + 1);
  }
  return (
    <section className="mt-14" aria-labelledby="fas">
      <h2 id="fas" className="text-3xl">Fasilitas</h2>
      <form onSubmit={add} className="mt-4 flex max-w-md gap-3">
        <Input aria-label="Nama fasilitas baru" placeholder="mis. Kolam renang" value={name} onChange={(e) => setName(e.target.value)} required />
        <Button type="submit" loading={act.busy}>Tambah</Button>
      </form>
      {act.error && <div className="mt-3"><Notice tone="error">{act.fields.name ?? act.error.message}</Notice></div>}
      <ul className="mt-4 flex flex-wrap gap-2">
        {data?.results.map((f) => (
          <li key={f.id} className="flex items-center gap-2 rounded-full bg-white py-1 pl-3.5 pr-1.5 ring-1 ring-mist">
            {f.name}
            <button onClick={() => del(f.id)} aria-label={`Hapus fasilitas ${f.name}`} className="grid h-6 w-6 place-items-center rounded-full text-slate hover:bg-danger-soft hover:text-danger">×</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function RoomTypes() {
  const [tick, setTick] = useState(0);
  const [editing, setEditing] = useState<Row | "new" | null>(null);
  const [f, setF] = useState(EMPTY);
  const act = useAction();
  const facilities = useResource<Paginated<Facility>>("/admin/facilities/", { page_size: 100 });
  const current = useResource<Paginated<Row>>("/admin/room-types/", { page_size: 100, _r: tick });
  const live = editing && editing !== "new" ? current.data?.results.find((r) => r.id === editing.id) ?? editing : null;

  function open(row: Row | "new") {
    setEditing(row);
    act.run(async () => undefined);
    setF(row === "new" ? EMPTY : { name: row.name, description: row.description, capacity: String(row.capacity), size: row.size ?? "", price_per_night: String(Number(row.price_per_night)), status: row.status, facility_ids: row.facilities.map((x) => x.id) });
  }
  async function save(e: React.FormEvent) {
    e.preventDefault();
    const body = { name: f.name.trim(), description: f.description, capacity: Number(f.capacity), size: f.size === "" ? null : f.size, price_per_night: f.price_per_night, status: f.status, facility_ids: f.facility_ids };
    const isNew = editing === "new";
    const r = await act.run(() => api(isNew ? "/admin/room-types/" : `/admin/room-types/${(editing as Row).id}/`, { method: isNew ? "POST" : "PATCH", body }));
    if (r) { setTick((t) => t + 1); if (isNew) setEditing(r as Row); else setEditing(null); }
  }
  const toggleFacility = (id: number) => setF((cur) => ({ ...cur, facility_ids: cur.facility_ids.includes(id) ? cur.facility_ids.filter((x) => x !== id) : [...cur.facility_ids, id] }));

  return (
    <Container className="py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-4xl sm:text-5xl">Tipe kamar</h1>
      </div>
      <p className="mb-4 max-w-[70ch] text-slate">Jenis dan nomor kamar hotel bersifat tetap sesuai daftar harga, jadi tipe kamar tidak bisa ditambah atau dihapus. Anda dapat mengubah harga, deskripsi, fasilitas, dan foto.</p>
      <ListTable<Row> path="/admin/room-types/" searchable={false} reloadKey={tick} empty="Belum ada tipe kamar." columns={[
        { header: "Foto", cell: (r) => r.images[0] ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={r.images[0].image_url} alt="" className="h-12 w-16 rounded object-cover" /> : <span className="text-slate">-</span> },
        { header: "Nama", cell: (r) => <span className="font-semibold">{r.name}</span> },
        { header: "Kamar", cell: (r) => <span className="text-sm">{r.room_numbers?.length ? r.room_numbers.join(", ") : "-"}</span> },
        { header: "Harga/malam", cell: (r) => rupiah(r.price_per_night) },
        { header: "Kapasitas", cell: (r) => `${r.capacity} tamu` },
        { header: "Status", cell: (r) => <Badge tone={r.status === "active" ? "ok" : "mist"}>{r.status === "active" ? "Aktif" : "Nonaktif"}</Badge> },
        { header: "", cell: (r) => <Button variant="quiet" className="!px-3 !py-1.5 text-sm" onClick={() => open(r)}>Ubah</Button> },
      ]} />
      <Facilities />
      <Modal open={editing !== null} onClose={() => setEditing(null)} title="Ubah tipe kamar">
        <form onSubmit={save} className="space-y-4" noValidate>
          <Field label="Nama" error={act.fields.name}>{(p) => <Input {...p} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />}</Field>
          <Field label="Deskripsi" error={act.fields.description}>{(p) => <Textarea {...p} rows={3} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />}</Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Harga per malam (Rp)" error={act.fields.price_per_night}>{(p) => <Input {...p} inputMode="numeric" value={f.price_per_night} onChange={(e) => setF({ ...f, price_per_night: e.target.value })} required />}</Field>
            <Field label="Kapasitas (tamu)" error={act.fields.capacity}>{(p) => <Input {...p} type="number" min={1} value={f.capacity} onChange={(e) => setF({ ...f, capacity: e.target.value })} required />}</Field>
            <Field label="Luas (m²)" error={act.fields.size}>{(p) => <Input {...p} inputMode="decimal" value={f.size} onChange={(e) => setF({ ...f, size: e.target.value })} />}</Field>
            <Field label="Status">{(p) => <Select {...p} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="active">Aktif</option><option value="inactive">Nonaktif</option></Select>}</Field>
          </div>
          <fieldset><legend className="mb-1.5 text-sm font-semibold">Fasilitas</legend>
            <div className="flex flex-wrap gap-2">
              {facilities.data?.results.map((fa) => (
                <label key={fa.id} className="cursor-pointer rounded-full px-3 py-1 text-sm ring-1 ring-inset ring-mist has-[:checked]:bg-ink has-[:checked]:text-white">
                  <input type="checkbox" className="sr-only" checked={f.facility_ids.includes(fa.id)} onChange={() => toggleFacility(fa.id)} />{fa.name}
                </label>
              ))}
            </div>
          </fieldset>
          {act.error && !Object.keys(act.fields).length && <Notice tone="error">{act.error.message}</Notice>}
          <div className="flex justify-end gap-3"><Button type="button" variant="quiet" onClick={() => setEditing(null)}>Tutup</Button><Button type="submit" loading={act.busy}>Simpan</Button></div>
        </form>
        {live && <div className="border-t border-mist pt-4"><ImageManager roomTypeId={live.id} images={live.images} onChange={() => setTick((t) => t + 1)} /></div>}
        {editing === "new" && <p className="text-sm text-slate">Simpan dulu untuk mengunggah foto.</p>}
      </Modal>
    </Container>
  );
}
