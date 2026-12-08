"use client";

import { useRef, useState } from "react";
import { Badge, useAction } from "@/components/admin";
import { Button, Container, Field, Input, Notice, PageLoading } from "@/components/ui";
import { api } from "@/lib/api";
import { useResource } from "@/lib/hooks";

interface Img { id: number; title: string; caption: string; alt_text: string; image_url: string; sort_order: number; is_active: boolean }

export default function AdminGallery() {
  const [tick, setTick] = useState(0);
  const { data, loading, error } = useResource<Img[]>("/admin/gallery/", { _r: tick });
  const file = useRef<HTMLInputElement>(null);
  const [caption, setCaption] = useState("");
  const [alt, setAlt] = useState("");
  const up = useAction();
  const act = useAction();

  async function upload(e: React.FormEvent) {
    e.preventDefault();
    const f = file.current?.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append("image", f); fd.append("caption", caption); fd.append("alt_text", alt); fd.append("sort_order", String(data?.length ?? 0));
    const r = await up.run(() => api("/admin/gallery/", { method: "POST", body: fd }));
    if (r) { setCaption(""); setAlt(""); if (file.current) file.current.value = ""; setTick((t) => t + 1); }
  }
  async function patch(id: number, body: Partial<Img>) {
    await act.run(() => api(`/admin/gallery/${id}/`, { method: "PATCH", body }));
    setTick((t) => t + 1);
  }
  async function move(i: number, dir: -1 | 1) {
    if (!data) return;
    const a = data[i], b = data[i + dir];
    if (!b) return;
    // tukar urutan; jika sort_order sama, beri nilai berurutan
    await act.run(async () => {
      await api(`/admin/gallery/${a.id}/`, { method: "PATCH", body: { sort_order: i + dir } });
      await api(`/admin/gallery/${b.id}/`, { method: "PATCH", body: { sort_order: i } });
    });
    setTick((t) => t + 1);
  }
  async function remove(id: number) {
    if (!confirm("Hapus foto ini dari galeri?")) return;
    await act.run(() => api(`/admin/gallery/${id}/`, { method: "DELETE" }));
    setTick((t) => t + 1);
  }

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Galeri landing page</h1>
      <p className="mt-2 max-w-[70ch] text-slate">Foto/footage hotel yang tampil sebagai carousel di beranda, sesuai urutan di bawah. Gunakan foto lanskap (rasio 16:9 terbaik), minimal 400 px, maksimal 5 MB.</p>

      <form onSubmit={upload} className="mt-8 grid gap-4 rounded-lg bg-white p-5 ring-1 ring-mist sm:grid-cols-2" noValidate>
        <Field label="Berkas foto" error={up.fields.image}>{(p) => <input {...p} ref={file} type="file" accept="image/jpeg,image/png,image/webp" required className="block w-full text-sm" />}</Field>
        <Field label="Keterangan (opsional)" error={up.fields.caption}>{(p) => <Input {...p} value={caption} maxLength={240} onChange={(e) => setCaption(e.target.value)} placeholder="mis. Lobi hotel di sore hari" />}</Field>
        <Field label="Teks alternatif (untuk pembaca layar)" error={up.fields.alt_text}>{(p) => <Input {...p} value={alt} maxLength={200} onChange={(e) => setAlt(e.target.value)} placeholder="Deskripsikan isi foto" />}</Field>
        <div className="flex items-end"><Button type="submit" loading={up.busy}>Unggah foto</Button></div>
        {up.error && !Object.keys(up.fields).length && <div className="sm:col-span-2"><Notice tone="error">{up.error.message}</Notice></div>}
        {up.fields.non_field_errors && <div className="sm:col-span-2"><Notice tone="error">{up.fields.non_field_errors}</Notice></div>}
      </form>

      {act.error && <div className="mt-4"><Notice tone="error">{act.error.message}</Notice></div>}
      {loading && !data && <PageLoading />}
      {error && <div className="mt-4"><Notice tone="error">{error.message}</Notice></div>}
      {data && data.length === 0 && <div className="mt-8"><Notice>Galeri masih kosong. Selama kosong, beranda menampilkan latar fajar polos. Unggah foto hotel untuk mengisinya.</Notice></div>}
      <ul className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((g, i) => (
          <li key={g.id} className="overflow-hidden rounded-lg bg-white ring-1 ring-mist">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={g.image_url} alt={g.alt_text || g.caption || "Foto galeri"} className={`aspect-video w-full object-cover ${g.is_active ? "" : "opacity-40"}`} />
            <div className="space-y-3 p-4">
              <p className="flex items-center gap-2"><span className="font-semibold">{g.caption || "Tanpa keterangan"}</span>{!g.is_active && <Badge tone="mist">Disembunyikan</Badge>}</p>
              <div className="flex flex-wrap gap-2">
                <Button variant="quiet" className="!px-3 !py-1.5 text-sm" disabled={i === 0 || act.busy} onClick={() => move(i, -1)} aria-label="Geser ke depan">Maju</Button>
                <Button variant="quiet" className="!px-3 !py-1.5 text-sm" disabled={i === data.length - 1 || act.busy} onClick={() => move(i, 1)} aria-label="Geser ke belakang">Mundur</Button>
                <Button variant="quiet" className="!px-3 !py-1.5 text-sm" onClick={() => patch(g.id, { is_active: !g.is_active })}>{g.is_active ? "Sembunyikan" : "Tampilkan"}</Button>
                <Button variant="danger" className="!px-3 !py-1.5 text-sm" onClick={() => remove(g.id)}>Hapus</Button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Container>
  );
}
