import Link from "next/link";
import { config } from "@/lib/config";
import { site } from "@/lib/site";
import { ArrowRight } from "./Ornament";
import { Mark } from "./Header";
import { Container } from "./ui";

const icons: Record<string, React.ReactNode> = {
  instagram: <><rect x="4" y="4" width="16" height="16" rx="5" /><circle cx="12" cy="12" r="3.6" /><circle cx="17" cy="7" r=".6" fill="currentColor" /></>,
  facebook: <path d="M14 8h3V4h-3a4 4 0 00-4 4v3H7v4h3v6h4v-6h3l1-4h-4V8z" />,
  youtube: <><rect x="3" y="6" width="18" height="12" rx="4" /><path d="M10.5 9.5v5l4-2.5z" fill="currentColor" /></>,
  tiktok: <path d="M14 4v10.5a3.5 3.5 0 11-3.5-3.5M14 4c.4 2.6 2 4.2 5 4.4" />,
};

function Row({ icon, children }: { icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <li className="flex items-start gap-3">
      <svg aria-hidden viewBox="0 0 24 24" className="mt-0.5 h-5 w-5 shrink-0 text-saffron" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{icon}</svg>
      <span>{children}</span>
    </li>
  );
}

export function Footer() {
  const socials = (Object.entries(site.social) as [string, string][]).filter(([, url]) => url);
  const link = "hover:text-white hover:underline underline-offset-4";
  return (
    <footer id="kontak" className="batik relative mt-24 scroll-mt-20 bg-soga text-white/85">
      <Container className="grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-[1.3fr_1fr_1fr_1.5fr_auto] lg:items-start">
        <div>
          <Link href="/" className="flex items-center gap-2.5" aria-label={`${config.hotelName}, beranda`}>
            <Mark className="h-11 w-11" />
            <span className="max-w-[9.5rem] font-display text-xl font-semibold leading-[1.15] text-white">{config.hotelName}</span>
          </Link>
          <p className="mt-4 text-sm">{site.tagline}</p>
          {socials.length > 0 && (
            <ul className="mt-5 flex gap-3" aria-label="Media sosial">
              {socials.map(([name, url]) => (
                <li key={name}>
                  <a href={url} target="_blank" rel="noopener noreferrer" aria-label={name} className="grid h-9 w-9 place-items-center rounded-full ring-1 ring-inset ring-saffron/70 text-saffron hover:bg-saffron hover:text-ink-deep">
                    <svg aria-hidden viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{icons[name]}</svg>
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
        <nav aria-label="Navigasi footer">
          <h2 className="mb-3 font-body! text-base font-semibold text-white">Navigasi</h2>
          <ul className="space-y-2 text-sm">
            <li><Link href="/" className={link}>Beranda</Link></li>
            <li><Link href="/rooms" className={link}>Kamar</Link></li>
            <li><Link href="/#tentang" className={link}>Tentang</Link></li>
            <li><Link href="/#destinasi" className={link}>Destinasi</Link></li>
            <li><Link href="/#kontak" className={link}>Kontak</Link></li>
          </ul>
        </nav>
        <div>
          <h2 className="mb-3 font-body! text-base font-semibold text-white">Informasi</h2>
          <ul className="space-y-2 text-sm">
            <li><Link href="/reservations" className={link}>Reservasi saya</Link></li>
            <li><Link href="/profile" className={link}>Profil</Link></li>
            <li>Check-in mulai 14.00</li>
            <li>Check-out sebelum 12.00</li>
          </ul>
        </div>
        <div>
          <h2 className="mb-3 font-body! text-base font-semibold text-white">Hubungi Kami</h2>
          <ul className="space-y-2.5 text-sm not-italic">
            {site.phone && <Row icon={<path d="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z" />}><a href={`tel:${site.phone.replace(/[^\d+]/g, "")}`} className={link}>{site.phone}</a></Row>}
            {site.email && <Row icon={<><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3 7l9 6 9-6" /></>}><a href={`mailto:${site.email}`} className={link}>{site.email}</a></Row>}
            <Row icon={<><path d="M12 21s7-6.2 7-11.5A7 7 0 005 9.5C5 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></>}>{site.address || "Yogyakarta, Daerah Istimewa Yogyakarta"}</Row>
          </ul>
        </div>
        <div className="lg:justify-self-end">
          <Link href="/rooms" className="inline-flex items-center gap-2 rounded-full border border-saffron px-5 py-2.5 text-sm font-semibold text-saffron hover:bg-saffron hover:text-ink-deep">
            Reservasi Sekarang<ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </Container>
      <div className="border-t border-saffron/40">
        <Container className="flex flex-wrap items-center justify-between gap-2 py-4 text-xs text-white/70">
          <p>© {new Date().getFullYear()} {config.hotelName}. Hak cipta dilindungi.</p>
          <p>Dibuat dengan <span aria-label="cinta" className="text-red-400">♥</span> di Yogyakarta</p>
        </Container>
      </div>
    </footer>
  );
}
