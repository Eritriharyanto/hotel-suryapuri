"use client";

import { ListTable } from "@/components/admin";
import { Container } from "@/components/ui";
import { formatDateTime } from "@/lib/format";

interface Row { id: number; actor_email: string | null; actor_role: string; action: string; target_type: string; target_id: string; metadata: Record<string, unknown>; created_at: string }

export default function Audit() {
  return (
    <Container className="py-8">
      <h1 className="mb-2 text-4xl sm:text-5xl">Log audit</h1>
      <p className="mb-6 max-w-[70ch] text-slate">Jejak tindakan staf (check-in, check-out, perubahan status kamar, moderasi, unggahan). Nomor identitas tamu tidak pernah dicatat di sini.</p>
      <ListTable<Row> path="/admin/audit-logs/" empty="Belum ada aktivitas tercatat." columns={[
        { header: "Waktu", cell: (a) => formatDateTime(a.created_at) },
        { header: "Pelaku", cell: (a) => <>{a.actor_email ?? "sistem"}<br /><span className="text-slate">{a.actor_role}</span></> },
        { header: "Aksi", cell: (a) => <span className="font-semibold">{a.action}</span> },
        { header: "Target", cell: (a) => <>{a.target_type} <span className="break-all text-slate">{a.target_id}</span></> },
        { header: "Detail", cell: (a) => <code className="break-all text-xs text-slate">{Object.keys(a.metadata).length ? JSON.stringify(a.metadata) : "-"}</code> },
      ]} />
    </Container>
  );
}
