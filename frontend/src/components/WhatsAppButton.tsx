import { site } from "@/lib/site";

/** Tombol WhatsApp mengambang. Hanya tampil bila NEXT_PUBLIC_WHATSAPP diisi (nomor tidak ditebak). */
export function WhatsAppButton() {
  if (!site.whatsapp) return null;
  return (
    <a href={`https://wa.me/${site.whatsapp}`} target="_blank" rel="noopener noreferrer"
      className="fixed bottom-4 right-4 z-30 inline-flex items-center gap-2 rounded-full bg-[#1f9d55] px-4 py-3 font-semibold text-white shadow-lg hover:bg-[#188046]">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden><path d="M4 4h16a1 1 0 011 1v11a1 1 0 01-1 1H9l-5 4V5a1 1 0 011-1z" /></svg>
      <span>Hubungi kami</span>
    </a>
  );
}
