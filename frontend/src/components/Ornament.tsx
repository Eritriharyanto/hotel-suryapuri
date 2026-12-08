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

export function SectionTitle({ id, children, kicker }: { id?: string; children: React.ReactNode; kicker?: string }) {
  return (
    <div className="mb-10 text-center">
      {kicker && <p className="mb-2 text-xs font-semibold uppercase tracking-[0.25em] text-saffron-deep">{kicker}</p>}
      <h2 id={id} className="text-4xl text-ink sm:text-5xl">{children}</h2>
      <Ornament className="mt-4" />
    </div>
  );
}
