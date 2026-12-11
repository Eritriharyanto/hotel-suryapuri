import Link from "next/link";

/** Pembatas bermotif belah ketupat kecil (terinspirasi kawung); dekoratif. */
export function Ornament({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 120 12" className={`mx-auto h-3 w-28 text-saffron ${className}`} fill="none" stroke="currentColor" strokeWidth="1">
      <path d="M0 6h46M74 6h46" />
      <path d="M60 1l5 5-5 5-5-5z" fill="currentColor" />
      <path d="M50 6l3-3 3 3-3 3zM64 6l3-3 3 3-3 3z" />
    </svg>
  );
}

export function ArrowRight({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
  );
}

/** Judul seksi rata kiri: label emas kecil, judul serif, dan tautan "lihat semua" di kanan. */
export function SectionTitle({ id, children, kicker, action }: {
  id?: string; children: React.ReactNode; kicker?: string; action?: { href: string; label: string };
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-x-4 gap-y-2 sm:mb-8">
      <div className="min-w-0 max-sm:w-full">
        {kicker && <p className="mb-1 text-xs font-semibold uppercase tracking-[0.18em] text-saffron-deep">{kicker}</p>}
        <h2 id={id} className="text-3xl text-ink sm:text-4xl">{children}</h2>
      </div>
      {action && (
        <Link href={action.href} className="inline-flex shrink-0 items-center gap-2 text-sm sm:pb-1 font-medium text-ink hover:text-saffron-deep">
          {action.label}<ArrowRight />
        </Link>
      )}
    </div>
  );
}
