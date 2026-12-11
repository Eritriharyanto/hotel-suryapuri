import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import { AuthProvider } from "@/lib/auth";
import { config } from "@/lib/config";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { WhatsAppButton } from "@/components/WhatsAppButton";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: `${config.hotelName} · Reservasi kamar`,
    template: `%s · ${config.hotelName}`,
  },
  description: `Pesan kamar di ${config.hotelName}: cek ketersediaan, bayar online, dan kelola reservasi Anda.`,
};
export const viewport: Viewport = {
  themeColor: "#0f3f3b",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang='id'>
      <body>
        <AuthProvider>
          <a
            href='#isi'
            className='sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-saffron focus:px-4 focus:py-2'
          >
            Lewati ke konten
          </a>
          <Suspense fallback={null}>
            <Header />
          </Suspense>
          <main id='isi' className='flex-1'>
            {children}
          </main>
          <Footer />
          <WhatsAppButton />
        </AuthProvider>
      </body>
    </html>
  );
}
