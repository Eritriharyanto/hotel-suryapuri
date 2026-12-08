"use client";

/** Grafik batang SVG sederhana. Selalu disertai tabel data (di <details>) agar bisa dibaca teknologi bantu & disalin. */
export function BarChart({ title, data, format = (n) => String(n), max, unit }: {
  title: string; data: { label: string; value: number }[]; format?: (n: number) => string; max?: number; unit?: string;
}) {
  const W = 720, H = 180, pad = 4;
  const top = Math.max(max ?? 0, ...data.map((d) => d.value), 1);
  const bw = (W - pad * 2) / Math.max(data.length, 1);
  const total = data.reduce((s, d) => s + d.value, 0);
  const peak = data.reduce((a, b) => (b.value > a.value ? b : a), data[0] ?? { label: "-", value: 0 });
  return (
    <figure className="rounded-lg bg-white p-5 ring-1 ring-mist">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-display text-xl font-bold">{title}</span>
        <span className="text-sm text-slate">Puncak {format(peak.value)}{unit ?? ""} pada {peak.label}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H + 28}`} role="img" aria-label={`${title}: total ${format(total)}${unit ?? ""}, puncak ${format(peak.value)} pada ${peak.label}`} className="mt-4 w-full">
        <line x1="0" x2={W} y1={H} y2={H} stroke="var(--color-mist)" strokeWidth="1.5" />
        {data.map((d, i) => {
          const h = (d.value / top) * (H - 8);
          return (
            <rect key={d.label} x={pad + i * bw + bw * 0.12} width={Math.max(bw * 0.76, 1)} y={H - h} height={h} rx={Math.min(3, bw / 4)} fill="var(--color-ink)">
              <title>{`${d.label}: ${format(d.value)}${unit ?? ""}`}</title>
            </rect>
          );
        })}
        {data.length > 0 && <text x={pad} y={H + 22} fontSize="18" fill="var(--color-slate)">{data[0].label}</text>}
        {data.length > 1 && <text x={W - pad} y={H + 22} fontSize="18" textAnchor="end" fill="var(--color-slate)">{data[data.length - 1].label}</text>}
      </svg>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer font-semibold">Lihat data</summary>
        <div className="mt-2 max-h-56 overflow-auto">
          <table className="w-full text-left"><tbody>
            {data.map((d) => <tr key={d.label} className="border-b border-mist/60"><th scope="row" className="py-1 pr-4 font-normal text-slate">{d.label}</th><td className="py-1 text-right font-medium">{format(d.value)}{unit ?? ""}</td></tr>)}
          </tbody></table>
        </div>
      </details>
    </figure>
  );
}
