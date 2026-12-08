"use client";

import Link from "next/link";
import { Ornament, SectionTitle } from "@/components/Ornament";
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
    <div className="pointer-events-none absolute inset-x-0 bottom-0 z-[1] pb-24 pt-10 sm:pb-28">
      <Container>
        <p className="mb-2 text-xs font-semibold uppercase tracking-[0.3em] text-saffron">Yogyakarta</p>
        <h1 className="max-w-[16ch] text-[clamp(2.8rem,8vw,5.5rem)] text-white">{config.hotelName}</h1>
        <p className="mt-3 max-w-[42ch] text-lg text-white/90 sm:text-xl">{site.tagline}.</p>
      </Container>
    </div>
  );
}

/** Dipakai selama foto belum diunggah admin: langit fajar dari CSS, bukan foto palsu. */
function DawnFallback() {
  return (
    <section aria-label="Hotel Suryaputri" className="relative isolate h-[70vh] min-h-[28rem] overflow-hidden bg-[linear-gradient(to_top,#f0b03a_0%,#e07a3a_18%,#5a3f7a_55%,#111a42_100%)]">
      <div aria-hidden className="absolute bottom-[14%] left-1/2 h-40 w-40 -translate-x-1/2 rounded-full bg-[#ffe7a8] opacity-90 blur-[2px]" />
      <HeroText />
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

function Reviews() {
  const list = useResource<Paginated<PublicReview>>("/reviews/", { page_size: 10 });
  const summary = useResource<ReviewSummary>("/reviews/summary/");
  const reviews = list.data?.results ?? [];
  if (!list.loading && reviews.length === 0) return null;
  return (
    <section className="pt-24" aria-labelledby="ulasan">
      <Container>
        <SectionTitle id="ulasan" kicker="Ulasan">Kata tamu kami</SectionTitle>
        <div className="mb-8 flex flex-wrap items-end justify-center gap-4">
          {summary.data?.average != null && (
            <p className="flex items-center gap-2 text-slate">
              <span className="font-display text-3xl font-bold text-ink">{summary.data.average.toFixed(1)}</span>
              <Stars value={Math.round(summary.data.average)} />
              <span>dari {summary.data.count} ulasan</span>
            </p>
          )}
        </div>
      </Container>
      <div className="flex snap-x snap-mandatory gap-4 overflow-x-auto px-[max(1rem,calc((100vw-72rem)/2))] pb-4 [scrollbar-width:thin]" tabIndex={0} aria-label="Ulasan tamu, geser untuk membaca lainnya">
        {reviews.map((r) => (
          <figure key={r.id} className="w-[min(85vw,22rem)] shrink-0 snap-start border border-mist bg-white p-5">
            <Stars value={r.rating} />
            <blockquote className="mt-3 text-ink">{r.comment || "Tamu tidak menulis komentar."}</blockquote>
            <figcaption className="mt-4 text-sm text-slate">{r.reviewer}</figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}

function Block({ title, kicker, children, image, flip, cta }: {
  title: string; kicker: string; children: React.ReactNode; image?: GalleryImage; flip?: boolean; cta?: React.ReactNode;
}) {
  return (
    <div className="grid overflow-hidden bg-white ring-1 ring-mist md:grid-cols-2">
      <div className={`relative min-h-64 md:min-h-[26rem] ${flip ? "md:order-2" : ""}`}>
        {image ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={image.image_url} alt={image.alt_text || image.title || title} loading="lazy" className="absolute inset-0 h-full w-full object-cover" />
        ) : (
          <div aria-hidden className="batik absolute inset-0 bg-[linear-gradient(135deg,#1d2352,#33201a)]" />
        )}
      </div>
      <div className="flex flex-col justify-center gap-4 p-8 text-center sm:p-12 md:text-left">
        <p className="text-xs font-semibold uppercase tracking-[0.25em] text-saffron-deep">{kicker}</p>
        <h3 className="text-3xl sm:text-4xl">{title}</h3>
        <div className="space-y-3 text-slate">{children}</div>
        {cta}
      </div>
    </div>
  );
}

export default function Home() {
  const rooms = useResource<Paginated<RoomType>>("/rooms/", { page_size: 12, ordering: "price_per_night" });
  const gallery = useResource<GalleryImage[]>("/gallery/");
  const slides = gallery.data ?? [];
  const roomList = rooms.data?.results ?? [];
  const facilities = [...new Map(roomList.flatMap((r) => r.facilities).map((f) => [f.name, f])).values()].slice(0, 8);
  const mapSrc = `https://www.google.com/maps?q=${encodeURIComponent(site.mapQuery)}&output=embed`;
  return (
    <>
      {gallery.loading ? (
        <div className="h-[62vh] min-h-[26rem] bg-ink-deep" aria-hidden />
      ) : slides.length > 0 ? (
        <PhotoCarousel slides={slides} className="h-[68vh] min-h-[28rem] max-h-[46rem]"><HeroText /></PhotoCarousel>
      ) : (
        <DawnFallback />
      )}

      <Container className="relative z-10 -mt-14">
        <SearchBar />
      </Container>

      <section aria-labelledby="umum" className="pt-24">
        <Container>
          <SectionTitle id="umum" kicker="Selamat datang">Gambaran umum</SectionTitle>
          <div className="grid items-start gap-12 lg:grid-cols-[1.2fr_1fr]">
            <div className="space-y-6">
              <p className="max-w-[62ch] text-lg leading-relaxed text-slate">{site.about}</p>
              <Link href="/rooms" className="inline-block border border-ink px-6 py-3 text-sm font-semibold uppercase tracking-wider transition hover:bg-ink hover:text-white">Jelajahi kamar kami</Link>
            </div>
            {facilities.length > 0 && (
              <ul className="grid grid-cols-2 gap-x-4 gap-y-6" aria-label="Fasilitas kamar">
                {facilities.map((f) => (
                  <li key={f.name} className="flex items-center gap-3">
                    <span aria-hidden className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-saffron text-saffron-deep">
                      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
                    </span>
                    <span className="text-sm font-medium">{f.name}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Container>
      </section>

      <section aria-labelledby="kamar" className="pt-24">
        <Container>
          <SectionTitle id="kamar" kicker="Menginap">Kamar &amp; Suite</SectionTitle>
          {rooms.loading && <div className="flex justify-center py-12 text-slate"><Spinner /></div>}
          {rooms.error && <Notice tone="error" title="Daftar kamar belum bisa dimuat">{rooms.error.message}</Notice>}
          {roomList.length > 0 && <RoomCarousel rooms={roomList} />}
          {rooms.data && roomList.length === 0 && <Notice>Belum ada kamar yang dipublikasikan.</Notice>}
          <p className="mt-6 text-center"><Link href="/rooms" className="border border-ink px-6 py-3 text-sm font-semibold uppercase tracking-wider transition hover:bg-ink hover:text-white">Lihat semua kamar</Link></p>
        </Container>
      </section>

      <section aria-label="Yogyakarta dan cara memesan" className="space-y-8 pt-24">
        <Container className="space-y-8">
          <Block kicker="Budaya &amp; wisata" title="Mulai hari di jantung Yogyakarta" image={slides[1]}
            cta={<Link href="#lokasi" className="self-center border border-ink px-5 py-2.5 text-sm font-semibold uppercase tracking-wider hover:bg-ink hover:text-white md:self-start">Lihat lokasi</Link>}>
            <p>Dari keraton dan Taman Sari hingga Malioboro, kuliner gudeg, dan toko batik, Yogyakarta mudah dijelajah dari penginapan yang nyaman.</p>
            <p>Sarapan, jadwal wisata, dan kebutuhan transportasi bisa ditanyakan langsung ke resepsionis kami.</p>
          </Block>
          <Block flip kicker="Pesan langsung" title="Pesan, bayar, dan terima konfirmasi" image={slides[2]}
            cta={<Link href="/rooms" className="self-center bg-saffron px-5 py-2.5 text-sm font-semibold uppercase tracking-wider text-ink-deep hover:bg-[#f0b848] md:self-start">Cek ketersediaan</Link>}>
            <p>Hanya kamar yang benar-benar kosong yang ditampilkan, dan harga akhir sudah termasuk pajak dan layanan.</p>
            <p>Bayar lewat QRIS, e-wallet, kartu, atau transfer bank. Begitu pembayaran terverifikasi, reservasi langsung terkonfirmasi dan Anda mendapat notifikasi serta email.</p>
          </Block>
        </Container>
      </section>

      <Reviews />

      <section id="lokasi" aria-labelledby="lokasi-h" className="scroll-mt-24 pt-24">
        <Container>
          <SectionTitle id="lokasi-h" kicker="Lokasi">Aksesibilitas</SectionTitle>
          <div className="grid gap-8 lg:grid-cols-2">
            <div>
              {site.address && <p className="mb-4 text-lg">{site.address}</p>}
              <p className="mb-3 text-sm font-semibold uppercase tracking-[0.2em] text-saffron-deep">Sekitar Yogyakarta</p>
              <ul className="divide-y divide-mist border-y border-mist">
                {site.landmarks.map((l) => (
                  <li key={l.name} className="flex items-center justify-between gap-4 py-3">
                    <span className="flex items-center gap-3"><span aria-hidden className="h-2 w-2 rotate-45 bg-saffron" />{l.name}</span>
                    {l.distance && <span className="text-sm text-slate">{l.distance}</span>}
                  </li>
                ))}
              </ul>
            </div>
            <div className="min-h-72 overflow-hidden ring-1 ring-mist">
              <iframe title={`Peta lokasi ${config.hotelName}`} src={mapSrc} loading="lazy" referrerPolicy="no-referrer-when-downgrade" className="h-full min-h-72 w-full border-0" />
            </div>
          </div>
        </Container>
      </section>
    </>
  );
}
