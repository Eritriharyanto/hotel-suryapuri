"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { addDays, nightsBetween, todayIso } from "@/lib/format";
import { ArrowRight } from "./Ornament";
import { Button, Field, Input, Select } from "./ui";

export interface SearchValues { check_in: string; check_out: string; guests: string }

export function defaultSearch(): SearchValues {
  const t = todayIso();
  return { check_in: addDays(t, 1), check_out: addDays(t, 2), guests: "2" };
}

const cardField = "w-full rounded-none! bg-transparent! p-0! text-sm text-slate shadow-none! ring-0! focus:ring-0!";

function Icon({ d }: { d: React.ReactNode }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className="h-6 w-6 shrink-0 text-ink" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{d}</svg>
  );
}
const calendar = <><rect x="4" y="5" width="16" height="15" rx="2" /><path d="M4 10h16M8 3v4M16 3v4" /></>;
const person = <><circle cx="12" cy="8" r="3.5" /><path d="M5 20c.8-4 3.5-6 7-6s6.2 2 7 6" /></>;

/** variant "card": kartu pemesanan melayang di hero. variant "bar": baris horizontal (halaman kamar). */
export function SearchBar({ initial, onSearch, submitLabel = "Cari kamar kosong", variant = "bar" }:
  { initial?: Partial<SearchValues>; onSearch?: (v: SearchValues) => void; submitLabel?: string; variant?: "bar" | "card" }) {
  const router = useRouter();
  const [v, setV] = useState<SearchValues>({ ...defaultSearch(), ...initial });
  const [error, setError] = useState<string | null>(null);
  const today = todayIso();

  function set<K extends keyof SearchValues>(k: K, val: string) {
    setV((cur) => {
      const next = { ...cur, [k]: val };
      if (k === "check_in" && val && nightsBetween(val, next.check_out) < 1) next.check_out = addDays(val, 1);
      return next;
    });
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!v.check_in || !v.check_out) return setError("Pilih tanggal check-in dan check-out.");
    if (v.check_in < today) return setError("Tanggal check-in tidak boleh sebelum hari ini.");
    if (nightsBetween(v.check_in, v.check_out) < 1) return setError("Check-out harus setelah check-in.");
    setError(null);
    if (onSearch) onSearch(v);
    else router.push(`/rooms?${new URLSearchParams(v as unknown as Record<string, string>)}`);
  }

  const nights = v.check_in && v.check_out ? nightsBetween(v.check_in, v.check_out) : 0;
  const status = (
    <>
      {!error && nights > 0 && <p className="text-sm text-slate sm:col-span-4">Menginap {nights} malam</p>}
      {error && <p role="alert" className="text-sm font-medium text-danger sm:col-span-4">{error}</p>}
    </>
  );

  if (variant === "card") {
    const row = "flex items-center gap-4 border-b border-mist py-3";
    const label = "block text-sm font-semibold text-ink";
    return (
      <form onSubmit={submit} noValidate className="w-full rounded-2xl bg-white p-5 text-ink shadow-[0_20px_50px_-20px_rgba(0,0,0,.5)]">
        <div className={row}><Icon d={calendar} /><div className="min-w-0 flex-1"><label htmlFor="hero-checkin" className={label}>Check-in</label>
          <Input id="hero-checkin" type="date" min={today} value={v.check_in} onChange={(e) => set("check_in", e.target.value)} required className={cardField} /></div></div>
        <div className={row}><Icon d={calendar} /><div className="min-w-0 flex-1"><label htmlFor="hero-checkout" className={label}>Check-out</label>
          <Input id="hero-checkout" type="date" min={v.check_in ? addDays(v.check_in, 1) : today} value={v.check_out} onChange={(e) => set("check_out", e.target.value)} required className={cardField} /></div></div>
        <div className={row}><Icon d={person} /><div className="min-w-0 flex-1"><label htmlFor="hero-guests" className={label}>Tamu</label>
          <Select id="hero-guests" value={v.guests} onChange={(e) => set("guests", e.target.value)} className={cardField}>{Array.from({ length: 10 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1} Tamu</option>)}</Select></div></div>
        <Button type="submit" variant="ink" className="mt-4 w-full">{submitLabel}<ArrowRight className="h-4 w-4" /></Button>
        <div className="mt-2 grid">{status}</div>
      </form>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-4 rounded-2xl bg-white p-5 shadow-[0_1px_0_var(--color-mist),0_12px_32px_-18px_rgba(8,40,37,.35)] sm:grid-cols-[1fr_1fr_8rem_auto] sm:items-end">
      <Field label="Check-in">{(p) => <Input {...p} type="date" min={today} value={v.check_in} onChange={(e) => set("check_in", e.target.value)} required />}</Field>
      <Field label="Check-out">
        {(p) => <Input {...p} type="date" min={v.check_in ? addDays(v.check_in, 1) : today} value={v.check_out} onChange={(e) => set("check_out", e.target.value)} required />}
      </Field>
      <Field label="Tamu">
        {(p) => <Select {...p} value={v.guests} onChange={(e) => set("guests", e.target.value)}>{Array.from({ length: 10 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1} tamu</option>)}</Select>}
      </Field>
      <Button type="submit" className="h-[2.75rem]">{submitLabel}</Button>
      {status}
    </form>
  );
}
