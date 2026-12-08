"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { addDays, nightsBetween, todayIso } from "@/lib/format";
import { Button, Field, Input, Select } from "./ui";

export interface SearchValues { check_in: string; check_out: string; guests: string }

export function defaultSearch(): SearchValues {
  const t = todayIso();
  return { check_in: addDays(t, 1), check_out: addDays(t, 2), guests: "2" };
}

export function SearchBar({ initial, onSearch, submitLabel = "Cari kamar kosong" }:
  { initial?: Partial<SearchValues>; onSearch?: (v: SearchValues) => void; submitLabel?: string }) {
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
  return (
    <form onSubmit={submit} noValidate className="grid gap-4 rounded-lg bg-white p-5 shadow-[0_1px_0_var(--color-mist),0_12px_32px_-18px_rgba(17,26,66,.35)] sm:grid-cols-[1fr_1fr_8rem_auto] sm:items-end">
      <Field label="Check-in">{(p) => <Input {...p} type="date" min={today} value={v.check_in} onChange={(e) => set("check_in", e.target.value)} required />}</Field>
      <Field label="Check-out">
        {(p) => <Input {...p} type="date" min={v.check_in ? addDays(v.check_in, 1) : today} value={v.check_out} onChange={(e) => set("check_out", e.target.value)} required />}
      </Field>
      <Field label="Tamu">
        {(p) => <Select {...p} value={v.guests} onChange={(e) => set("guests", e.target.value)}>{Array.from({ length: 10 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1} tamu</option>)}</Select>}
      </Field>
      <Button type="submit" className="h-[2.75rem]">{submitLabel}</Button>
      {!error && nights > 0 && <p className="text-sm text-slate sm:col-span-4">Menginap {nights} malam</p>}
      {error && <p role="alert" className="text-sm font-medium text-danger sm:col-span-4">{error}</p>}
    </form>
  );
}
