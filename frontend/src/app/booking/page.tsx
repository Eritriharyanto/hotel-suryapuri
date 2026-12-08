"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { PriceBreakdown } from "@/components/PriceBreakdown";
import { RequireAuth } from "@/components/RequireAuth";
import { RoomArt } from "@/components/RoomRow";
import { Button, Container, Field, Input, Notice, PageLoading, Textarea } from "@/components/ui";
import { api, ApiError, newIdempotencyKey } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, nightsBetween } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import type { AvailabilityResponse, Quote, Reservation } from "@/lib/types";

function BookingForm() {
  const sp = useSearchParams();
  const router = useRouter();
  const { user } = useAuth();
  const roomTypeId = Number(sp.get("room_type"));
  const check_in = sp.get("check_in") ?? "";
  const check_out = sp.get("check_out") ?? "";
  const valid = Boolean(roomTypeId && check_in && check_out && nightsBetween(check_in, check_out) >= 1);

  const [guests, setGuests] = useState(Number(sp.get("guests")) || 1);
  const [qty, setQty] = useState(1);
  const [promoInput, setPromoInput] = useState("");
  const [promo, setPromo] = useState("");
  const [guest, setGuest] = useState({ name: user?.name ?? "", email: user?.email ?? "", phone: user?.phone ?? "", notes: "" });
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteError, setQuoteError] = useState<string | null>(null);
  const [quoting, setQuoting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<{ code: string; message: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const key = useRef<{ sig: string; value: string } | null>(null);

  const avail = useResource<AvailabilityResponse>(valid ? "/rooms/availability/" : null, { check_in_date: check_in, check_out_date: check_out, guests });
  const entry = avail.data?.results.find((r) => r.room_type.id === roomTypeId);
  const room = entry?.room_type;
  const maxQty = Math.max(1, Math.min(entry?.available_rooms ?? 1, 5, guests));

  useEffect(() => { if (qty > maxQty) setQty(maxQty); }, [maxQty, qty]);

  const body = useMemo(() => ({
    check_in_date: check_in, check_out_date: check_out, guest_count: guests,
    items: [{ room_type: roomTypeId, quantity: qty }], ...(promo ? { promo_code: promo } : {}),
  }), [check_in, check_out, guests, roomTypeId, qty, promo]);

  // Harga SELALU dihitung backend; di sini hanya ditampilkan.
  useEffect(() => {
    if (!valid) return;
    const c = new AbortController();
    const t = setTimeout(async () => {
      setQuoting(true);
      try { setQuote(await api<Quote>("/reservations/quote/", { method: "POST", body, signal: c.signal })); setQuoteError(null); }
      catch (e) {
        if (c.signal.aborted) return;
        setQuote(null);
        setQuoteError(e instanceof ApiError ? Object.values(e.fields).join(" ") || e.message : "Harga belum bisa dihitung.");
      } finally { if (!c.signal.aborted) setQuoting(false); }
    }, 350);
    return () => { clearTimeout(t); c.abort(); };
  }, [body, valid]);

  if (!valid) {
    return <Container className="py-16"><Notice tone="error" title="Data pemesanan tidak lengkap">Pilih kamar dan tanggal dulu. <Link href="/rooms" className="font-semibold underline">Cari kamar</Link></Notice></Container>;
  }
  if (user && !user.email_verified) {
    return <Container className="py-16"><Notice tone="warn" title="Verifikasi email dulu">Kami mengirim tautan verifikasi ke {user.email}. Setelah email terverifikasi, Anda bisa memesan kamar.</Notice></Container>;
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setSubmitError(null);
    const sig = JSON.stringify([body, guest]);
    if (!key.current || key.current.sig !== sig) key.current = { sig, value: newIdempotencyKey() };
    try {
      const r = await api<Reservation>("/reservations/", {
        method: "POST", headers: { "Idempotency-Key": key.current.value },
        body: { ...body, guest_name: guest.name.trim(), guest_email: guest.email.trim(), guest_phone: guest.phone, notes: guest.notes },
      });
      router.push(`/payment/${r.id}`);
    } catch (err) {
      if (err instanceof ApiError) { setErrors(err.fields); setSubmitError({ code: err.code, message: err.code === "validation_error" ? "Periksa kembali isian yang ditandai." : err.message }); }
      else setSubmitError({ code: "error", message: "Terjadi kesalahan. Coba lagi." });
      setBusy(false);
    }
  }

  const nights = nightsBetween(check_in, check_out);
  return (
    <Container className="py-10">
      <h1 className="text-4xl sm:text-5xl">Pesan kamar</h1>
      {avail.loading && !room && <PageLoading />}
      {avail.error && <div className="mt-6"><Notice tone="error">{avail.error.message}</Notice></div>}
      {!avail.loading && avail.data && !room && <div className="mt-6"><Notice tone="error" title="Kamar tidak ditemukan">Tipe kamar ini tidak tersedia. <Link href="/rooms" className="underline">Pilih kamar lain</Link></Notice></div>}
      {room && (
        <form onSubmit={submit} className="mt-8 grid gap-10 lg:grid-cols-[1fr_24rem]" noValidate>
          <div className="space-y-8">
            <section className="grid gap-5 rounded-lg bg-white p-5 ring-1 ring-mist sm:grid-cols-[10rem_1fr]">
              <RoomArt room={room} className="h-32 w-full rounded sm:h-full" />
              <div>
                <h2 className="text-2xl">{room.name}</h2>
                <p className="mt-1 font-medium">{formatDate(check_in)} – {formatDate(check_out)} · {nights} malam</p>
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <Field label="Jumlah tamu" error={errors.guest_count}>
                    {(p) => <Input {...p} type="number" min={1} max={50} value={guests} onChange={(e) => setGuests(Math.max(1, Number(e.target.value) || 1))} />}
                  </Field>
                  <Field label="Jumlah kamar" hint={`Tersedia ${entry?.available_rooms ?? 0} kamar. Minimal satu tamu per kamar.`}>
                    {(p) => <Input {...p} type="number" min={1} max={maxQty} value={qty} onChange={(e) => setQty(Math.min(maxQty, Math.max(1, Number(e.target.value) || 1)))} />}
                  </Field>
                </div>
                <p className="mt-2 text-sm"><Link href={`/rooms?${new URLSearchParams({ check_in, check_out, guests: String(guests) })}`} className="underline">Ubah tanggal atau kamar</Link></p>
              </div>
            </section>

            <section className="space-y-5">
              <h2 className="text-2xl">Data tamu</h2>
              <div className="grid gap-5 sm:grid-cols-2">
                <Field label="Nama tamu" error={errors.guest_name}>{(p) => <Input {...p} required value={guest.name} onChange={(e) => setGuest({ ...guest, name: e.target.value })} />}</Field>
                <Field label="Email konfirmasi" error={errors.guest_email}>{(p) => <Input {...p} type="email" required value={guest.email} onChange={(e) => setGuest({ ...guest, email: e.target.value })} />}</Field>
                <Field label="Nomor telepon" error={errors.guest_phone} hint="Dipakai resepsionis bila perlu menghubungi Anda.">{(p) => <Input {...p} type="tel" value={guest.phone} onChange={(e) => setGuest({ ...guest, phone: e.target.value })} />}</Field>
              </div>
              <Field label="Permintaan khusus (opsional)" error={errors.notes} hint="Permintaan tidak dijamin, tetapi kami usahakan.">{(p) => <Textarea {...p} rows={3} maxLength={1000} value={guest.notes} onChange={(e) => setGuest({ ...guest, notes: e.target.value })} />}</Field>
            </section>
          </div>

          <aside className="space-y-5 lg:sticky lg:top-24 lg:self-start">
            <div className="rounded-lg bg-white p-5 ring-1 ring-mist">
              <h2 className="mb-4 text-xl">Rincian harga</h2>
              <div className="mb-4 flex items-end gap-2">
                <Field label="Kode promo">{(p) => <Input {...p} value={promoInput} onChange={(e) => setPromoInput(e.target.value.toUpperCase())} autoCapitalize="characters" />}</Field>
                <Button type="button" variant="quiet" onClick={() => setPromo(promoInput.trim())} disabled={!promoInput.trim() && !promo}>{promo && !promoInput.trim() ? "Lepas" : "Pakai"}</Button>
              </div>
              <div aria-live="polite" className={quoting ? "opacity-60" : ""}>
                {quoteError && <Notice tone="error">{quoteError}</Notice>}
                {quote && (
                  <PriceBreakdown
                    lines={quote.lines.map((l) => ({ label: `${l.room_type_name} × ${l.quantity} · ${l.nights} malam`, amount: l.subtotal }))}
                    subtotal={quote.subtotal} discount={quote.discount} tax={quote.tax} taxRate={quote.tax_rate}
                    service={quote.service_charge} serviceRate={quote.service_rate} total={quote.total} promoCode={quote.promo_code}
                  />
                )}
                {!quote && !quoteError && <p className="text-slate">Menghitung harga…</p>}
              </div>
            </div>
            {submitError && (
              <Notice tone="error" title={submitError.code === "rooms_unavailable" ? "Kamar baru saja terisi" : "Pemesanan belum berhasil"}>
                {submitError.message}{submitError.code === "rooms_unavailable" && <> <Link href={`/rooms?${new URLSearchParams({ check_in, check_out, guests: String(guests) })}`} className="font-semibold underline">Cari kamar lain</Link></>}
              </Notice>
            )}
            <Button type="submit" loading={busy} disabled={!quote || quoting} className="w-full !py-3.5 text-lg">Pesan dan lanjut bayar</Button>
            <p className="text-sm text-slate">Kamar ditahan selama waktu pembayaran. Harga final dihitung server.</p>
          </aside>
        </form>
      )}
    </Container>
  );
}

export default function BookingPage() {
  return <Suspense fallback={<PageLoading />}><RequireAuth><BookingForm /></RequireAuth></Suspense>;
}
