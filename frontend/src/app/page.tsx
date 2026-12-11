"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, SectionTitle } from "@/components/Ornament";
import { PhotoCarousel } from "@/components/PhotoCarousel";
import { RoomCarousel } from "@/components/RoomCarousel";
import { SearchBar } from "@/components/SearchBar";
import { Container, Notice, Spinner } from "@/components/ui";
import { config } from "@/lib/config";
import { site } from "@/lib/site";
import { useResource } from "@/lib/hooks";
import type { GalleryImage, Paginated, PublicReview, ReviewSummary, RoomType } from "@/lib/types";

function HeroText() {
  return (
    <div>
      <p className="mb-3 text-xs font-semibold uppercase tracking-[0.22em] text-saffron">Hotel nyaman di Yogyakarta</p>
      <h1 className="max-w-[12ch] text-[clamp(2.6rem,7vw,4.6rem)] font-medium leading-[1.05] text-white">
        Stay Smart in <em className="font-medium text-saffron">Yogyakarta</em>
      </h1>
      <p className="mt-4 max-w-[34ch] text-base text-white/90 sm:text-lg">Penginapan modern dengan harga terjangkau, lokasi strategis di pusat kota Yogyakarta.</p>
      <Link href="/rooms" className="mt-7 inline-flex items-center gap-2 rounded-full bg-saffron px-6 py-3 font-semibold text-ink-deep hover:bg-[#f0c677]">
        Reservasi Sekarang<ArrowRight />
      </Link>
    </div>
  );
}

/** Latar hero kosong (belum ada foto): blok hijau tua dengan motif tipis. Foto datang dari galeri admin. */
function EmptyHeroBackground() {
  return <div aria-hidden className="batik absolute inset-0 bg-[radial-gradient(ellipse_at_70%_20%,#1a5a54,transparent_60%),linear-gradient(160deg,#0d3b37,#082825)]" />;
}

function Hero({ slides, loading }: { slides: GalleryImage[]; loading: boolean }) {
  return (
    <section aria-label={config.hotelName} className="relative isolate overflow-hidden bg-ink-deep">
      <div className="absolute inset-0 -z-10">
        {!loading && slides.length > 0 ? <PhotoCarousel slides={slides} className="h-full" /> : <EmptyHeroBackground />}
      </div>
      <Container className="pointer-events-none grid gap-8 pb-40 pt-32 lg:min-h-[44rem] lg:grid-cols-[1fr_19.5rem] lg:items-center lg:gap-16 lg:pb-44">
        <div className="pointer-events-auto"><HeroText /></div>
        <div className="pointer-events-auto lg:self-start lg:pt-6"><SearchBar variant="card" submitLabel="Cek Ketersediaan" /></div>
      </Container>
      <svg aria-hidden viewBox="0 0 1440 90" preserveAspectRatio="none" className="pointer-events-none absolute inset-x-0 bottom-[-1px] z-10 h-14 w-full text-paper sm:h-20">
        <path d="M0 90C360 24 1080 24 1440 90V90H0Z" fill="currentColor" />
      </svg>
    </section>
  );
}

const FEATURES: { title: string; icon: React.ReactNode }[] = [
  { title: "Kamar Bersih dan Nyaman", icon: <><path d="M3 18V7M3 14h18v4M21 14v-2a3 3 0 00-3-3h-7v5" /><circle cx="7.5" cy="11" r="1.8" /></> },
  { title: "Lokasi Strategis di pusat kota", icon: <><path d="M12 21s7-6.2 7-11.5A7 7 0 005 9.5C5 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></> },
  { title: "Pelayanan 24 Jam", icon: <><path d="M4 14v-2a8 8 0 0116 0v2" /><rect x="3" y="13" width="4" height="6" rx="1.5" /><rect x="17" y="13" width="4" height="6" rx="1.5" /><path d="M19 19c0 1.500-2 2-5 2" /></> },
  { title: "Harga Terjangkau", icon: <><path d="M7 11v9H4v-9zM7 11l4-7c1.6 0 2.5 1.2 2 3l-.7 3H19a2 2 0 012 2.3l-1 6A2 2 0 0118 20H7" /></> },
];

function Why() {
  return (
    <section id="tentang" aria-labelledby="mengapa" className="relative scroll-mt-20 overflow-hidden pb-16 pt-2">
      <div aria-hidden className="batik-strong pointer-events-none absolute bottom-0 left-0 hidden h-32 w-48 [mask-image:radial-gradient(circle_at_bottom_left,black,transparent_70%)] md:block" />
      <div aria-hidden className="batik-strong pointer-events-none absolute bottom-0 right-0 hidden h-32 w-48 [mask-image:radial-gradient(circle_at_bottom_right,black,transparent_70%)] md:block" />
      <Container className="relative">
        <div className="mx-auto flex max-w-3xl items-center gap-5">
          <span aria-hidden className="h-px flex-1 bg-saffron/70" />
          <h2 id="mengapa" className="text-center text-2xl sm:text-3xl">Mengapa Memilih Kami?</h2>
          <span aria-hidden className="h-px flex-1 bg-saffron/70" />
        </div>
        {site.about && <p className="mx-auto mt-4 max-w-[62ch] text-center text-sm leading-relaxed text-slate">{site.about}</p>}
        <ul className="mx-auto mt-8 grid max-w-4xl gap-6 sm:grid-cols-4 sm:gap-0 sm:divide-x sm:divide-saffron/40">
          {FEATURES.map((f) => (
            <li key={f.title} className="flex items-center gap-4 px-2 sm:flex-col sm:gap-3 sm:px-4 sm:text-center">
              <svg aria-hidden viewBox="0 0 24 24" className="h-9 w-9 shrink-0 text-ink" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">{f.icon}</svg>
              <span className="max-w-[16ch] text-sm font-medium leading-snug">{f.title}</span>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  );
}

function Destinations() {
  const list = site.landmarks.slice(0, 5);
  if (list.length === 0) return null;
  return (
    <section id="destinasi" aria-labelledby="destinasi-h" className="scroll-mt-20 pt-20">
      <Container>
        <SectionTitle id="destinasi-h" kicker="Destinasi Jogja" action={{ href: "#lokasi", label: "Lihat Lokasi" }}>Jelajahi Destinasi Ikonik Yogyakarta</SectionTitle>
        <ul className="-mx-5 flex scroll-pl-5 snap-x snap-mandatory gap-3 overflow-x-auto px-5 pb-2 [scrollbar-width:none] sm:mx-0 sm:grid sm:grid-cols-5 sm:overflow-visible sm:px-0 [&::-webkit-scrollbar]:hidden" aria-label="Destinasi wisata">
          {list.map((d) => (
            <li key={d.name} className="w-[62%] shrink-0 snap-start sm:w-auto">
              <a href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${d.name} Yogyakarta`)}`} target="_blank" rel="noopener noreferrer"
                className="group relative block aspect-[3/4] overflow-hidden rounded-xl bg-ink shadow-[0_6px_24px_-12px_rgba(8,40,37,.4)]">
                {d.image ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={d.image} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />
                ) : (
                  <span aria-hidden className="batik absolute inset-0 bg-[linear-gradient(160deg,#17504a,#0a2e2b)]" />
                )}
                <span aria-hidden className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-black/70 to-transparent" />
                <span className="absolute inset-x-3 bottom-3 flex items-end justify-between gap-2 text-white">
                  <span>
                    <span className="block text-sm font-semibold leading-tight">{d.name}</span>
                    {d.distance && <span className="block text-xs text-white/80">{d.distance}</span>}
                  </span>
                  <span aria-hidden className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-saffron text-ink-deep"><ArrowRight className="h-3.5 w-3.5" /></span>
                </span>
                <span className="sr-only"> (buka di Google Maps)</span>
              </a>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  );
}

function Stars({ value }: { value: number }) {
  return (
    <span className="inline-flex gap-0.5 text-saffron-deep" role="img" aria-label={`${value} dari 5 bintang`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <svg key={i} viewBox="0 0 20 20" className="h-4 w-4" fill={i <= value ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" aria-hidden>
          <path d="M10 2l2.4 5 5.4.7-4 3.8 1 5.4L10 14.3 5.2 16.9l1-5.4-4-3.8L7.6 7z" />
        </svg>
      ))}
    </span>
  );
}

function RoundArrow({ dir, onClick, className = "" }: { dir: "l" | "r"; onClick: () => void; className?: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={dir === "l" ? "Ulasan sebelumnya" : "Ulasan berikutnya"}
      className={`h-11 w-11 shrink-0 place-items-center rounded-full bg-saffron/30 text-ink hover:bg-saffron ${className}`}>
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={dir === "l" ? "M19 12H5M11 6l-6 6 6 6" : "M5 12h14M13 6l6 6-6 6"} /></svg>
    </button>
  );
}

function Reviews() {
  const list = useResource<Paginated<PublicReview>>("/reviews/", { page_size: 10 });
  const summary = useResource<ReviewSummary>("/reviews/summary/");
  const reviews = list.data?.results ?? [];
  const [i, setI] = useState(0);
  if (!list.loading && reviews.length === 0) return null;
  const n = reviews.length;
  const go = (d: 1 | -1) => setI((cur) => (cur + d + n) % n);
  const r = reviews[Math.min(i, Math.max(n - 1, 0))];
  return (
    <section className="pt-20" aria-labelledby="ulasan">
      <Container>
        <SectionTitle id="ulasan" kicker="Testimoni">Apa Kata Tamu Kami?</SectionTitle>
        {summary.data?.average != null && (
          <p className="-mt-3 mb-6 flex flex-wrap items-center gap-2 text-sm text-slate">
            <span className="font-display text-2xl font-semibold text-ink">{summary.data.average.toFixed(1)}</span>
            <Stars value={Math.round(summary.data.average)} />
            <span>dari {summary.data.count} ulasan</span>
          </p>
        )}
        {r && (
          <>
            <div className="flex items-center gap-3 sm:gap-5">
              <RoundArrow dir="l" onClick={() => go(-1)} className="hidden sm:grid" />
              <figure aria-live="polite" className="flex min-w-0 flex-1 items-center gap-4 rounded-xl bg-white p-4 shadow-[0_6px_24px_-12px_rgba(8,40,37,.25)] ring-1 ring-mist sm:gap-6 sm:p-6">
                <span aria-hidden className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-saffron/30 font-display text-2xl text-ink sm:h-24 sm:w-24 sm:text-4xl">{r.reviewer.slice(0, 1).toUpperCase()}</span>
                <div className="min-w-0">
                  <Stars value={r.rating} />
                  <blockquote className="mt-2 text-sm text-ink sm:text-base">{r.comment || "Tamu tidak menulis komentar."}</blockquote>
                  <figcaption className="mt-3 text-sm"><span className="font-semibold">{r.reviewer}</span>{r.stay_month && <span className="block text-slate">Menginap {r.stay_month}</span>}</figcaption>
                </div>
              </figure>
              <RoundArrow dir="r" onClick={() => go(1)} className="hidden sm:grid" />
            </div>
            {n > 1 && (
              <div className="mt-5 flex items-center justify-center gap-4">
                <RoundArrow dir="l" onClick={() => go(-1)} className="grid h-9 w-9 sm:hidden" />
                <div className="flex gap-2" role="tablist" aria-label="Pilih ulasan">
                  {reviews.map((x, k) => (
                    <button key={x.id} type="button" role="tab" aria-selected={k === i} aria-label={`Ulasan ${k + 1}`} onClick={() => setI(k)} className="grid h-6 place-items-center px-0.5">
                      <span className={`block h-2 w-2 rounded-full ${k === i ? "bg-saffron" : "bg-ink/20"}`} />
                    </button>
                  ))}
                </div>
                <RoundArrow dir="r" onClick={() => go(1)} className="grid h-9 w-9 sm:hidden" />
              </div>
            )}
          </>
        )}
      </Container>
    </section>
  );
}

export default function Home() {
  const rooms = useResource<Paginated<RoomType>>("/rooms/", { page_size: 12, ordering: "price_per_night" });
  const gallery = useResource<GalleryImage[]>("/gallery/");
  const slides = gallery.data ?? [];
  const roomList = rooms.data?.results ?? [];
  const mapSrc = `https://www.google.com/maps?q=${encodeURIComponent(site.mapQuery)}&output=embed`;
  return (
    <>
      <Hero slides={slides} loading={gallery.loading} />
      <Why />

      <section aria-labelledby="kamar" className="pt-10">
        <Container>
          <SectionTitle id="kamar" kicker="Kamar Pilihan" action={{ href: "/rooms", label: "Lihat Semua Kamar" }}>Temukan Kamar Terbaik untuk Anda</SectionTitle>
          {rooms.loading && <div className="flex justify-center py-12 text-slate"><Spinner /></div>}
          {rooms.error && <Notice tone="error" title="Daftar kamar belum bisa dimuat">{rooms.error.message}</Notice>}
          {roomList.length > 0 && <RoomCarousel rooms={roomList} />}
          {rooms.data && roomList.length === 0 && <Notice>Belum ada kamar yang dipublikasikan.</Notice>}
        </Container>
      </section>

      <Destinations />
      <Reviews />

      <section id="lokasi" aria-labelledby="lokasi-h" className="scroll-mt-20 pt-20">
        <Container>
          <SectionTitle id="lokasi-h" kicker="Lokasi">Temukan Kami di Yogyakarta</SectionTitle>
          <div className="grid gap-6 lg:grid-cols-[1fr_1.6fr]">
            <div className="self-start rounded-xl bg-white p-6 ring-1 ring-mist">
              <p className="font-display text-xl font-semibold">{config.hotelName}</p>
              <p className="mt-2 text-slate">{site.address || "Yogyakarta, Daerah Istimewa Yogyakarta"}</p>
              <a href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(site.mapQuery)}`} target="_blank" rel="noopener noreferrer"
                className="mt-5 inline-flex items-center gap-2 text-sm font-semibold text-saffron-deep underline underline-offset-4 hover:text-ink">Buka di Google Maps<ArrowRight className="h-3.5 w-3.5" /></a>
            </div>
            <div className="min-h-72 overflow-hidden rounded-xl ring-1 ring-mist">
              <iframe title={`Peta lokasi ${config.hotelName}`} src={mapSrc} loading="lazy" referrerPolicy="no-referrer-when-downgrade" className="h-full min-h-72 w-full border-0" />
            </div>
          </div>
        </Container>
      </section>
    </>
  );
}
