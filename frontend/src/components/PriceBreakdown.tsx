import { rupiah } from "@/lib/format";

interface Props {
  lines?: { label: string; amount: string }[];
  subtotal: string; discount: string; tax: string; taxRate: string; service: string; serviceRate: string; total: string;
  promoCode?: string | null;
}

export function PriceBreakdown({ lines, subtotal, discount, tax, taxRate, service, serviceRate, total, promoCode }: Props) {
  const row = (label: string, value: string, strong = false) => (
    <div className={`flex items-baseline justify-between gap-4 ${strong ? "font-display text-2xl font-bold" : ""}`}>
      <dt className={strong ? "" : "text-slate"}>{label}</dt><dd className="tabular-nums">{value}</dd>
    </div>
  );
  return (
    <dl className="space-y-2">
      {lines?.map((l) => row(l.label, rupiah(l.amount)))}
      {row("Subtotal", rupiah(subtotal))}
      {Number(discount) > 0 && row(`Diskon${promoCode ? ` (${promoCode})` : ""}`, `− ${rupiah(discount)}`)}
      {row(`Pajak ${Number(taxRate)}%`, rupiah(tax))}
      {row(`Layanan ${Number(serviceRate)}%`, rupiah(service))}
      <div className="border-t border-mist pt-3">{row("Total", rupiah(total), true)}</div>
    </dl>
  );
}
