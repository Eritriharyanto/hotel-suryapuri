import Link from "next/link";
import { config } from "@/lib/config";
import { site } from "@/lib/site";
import { Container } from "./ui";

export function Footer() {
  return (
    <footer className="batik mt-24 bg-soga text-white/80">
      <Container className="grid gap-10 py-14 sm:grid-cols-3">
        <div>
          <p className="font-display text-3xl font-bold text-saffron">{config.hotelName}</p>
          <p className="mt-3 max-w-xs text-sm">{site.tagline}. Check-in mulai pukul 14.00, check-out sebelum pukul 12.00.</p>
        </div>
        <div>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-[0.2em] text-saffron">Hubungi kami</h2>
          <address className="space-y-1.5 text-sm not-italic">
            {site.address ? <p>{site.address}</p> : <p>Yogyakarta, Daerah Istimewa Yogyakarta</p>}
            {site.phone && <p><a href={`tel:${site.phone.replace(/[^\d+]/g, "")}`} className="hover:text-white">{site.phone}</a></p>}
            {site.email && <p><a href={`mailto:${site.email}`} className="hover:text-white">{site.email}</a></p>}
          </address>
        </div>
        <nav aria-label="Footer">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-[0.2em] text-saffron">Tautan</h2>
          <ul className="space-y-1.5 text-sm">
            <li><Link href="/rooms" className="hover:text-white">Kamar &amp; Suite</Link></li>
            <li><Link href="/reservations" className="hover:text-white">Reservasi saya</Link></li>
            <li><Link href="/profile" className="hover:text-white">Profil</Link></li>
            <li><Link href="/#lokasi" className="hover:text-white">Lokasi</Link></li>
          </ul>
        </nav>
      </Container>
      <div className="border-t border-white/10 py-4 text-center text-xs text-white/60">
        © {new Date().getFullYear()} {config.hotelName}, Yogyakarta. Hak cipta dilindungi.
      </div>
    </footer>
  );
}
