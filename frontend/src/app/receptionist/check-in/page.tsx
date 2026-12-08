"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ReservationRow } from "@/components/StaffRows";
import { Button, Container, Empty, Field, Input, LinkButton, Notice } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useResource } from "@/lib/hooks";
import type { Paginated, StaffReservation, StaffReservationDetail } from "@/lib/types";

export default function CheckInSearch() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const arrivals = useResource<Paginated<StaffReservation>>("/receptionist/reservations/", { scope: "arrivals_today", page_size: 50 });

  async function lookup(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      const r = await api<StaffReservationDetail>("/receptionist/reservations/lookup/", { query: { code: code.trim() } });
      router.push(`/receptionist/reservations/${r.id}`);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Terjadi kesalahan."); setBusy(false); }
  }

  return (
    <Container className="py-8">
      <h1 className="text-4xl sm:text-5xl">Check-in</h1>
      <form onSubmit={lookup} className="mt-6 grid max-w-xl gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
        <Field label="Kode booking" error={error ?? undefined} hint="Contoh: HTL-AB12CD34">{(p) => <Input {...p} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} autoFocus required autoCapitalize="characters" />}</Field>
        <Button type="submit" loading={busy} className="h-[2.75rem]">Buka reservasi</Button>
      </form>
      <h2 className="mb-3 mt-10 text-2xl">Kedatangan hari ini</h2>
      {arrivals.error && <Notice tone="error">{arrivals.error.message}</Notice>}
      {arrivals.data?.results.length === 0 && <Empty title="Tidak ada kedatangan menunggu" />}
      {arrivals.data && arrivals.data.results.length > 0 && (
        <ul className="rounded-lg bg-white ring-1 ring-mist">
          {arrivals.data.results.map((r) => <ReservationRow key={r.id} r={r} extra={<LinkButton href={`/receptionist/reservations/${r.id}`} className="!py-1.5">Proses</LinkButton>} />)}
        </ul>
      )}
    </Container>
  );
}
