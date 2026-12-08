/**
 * Konten situs yang sering diganti pemilik hotel. Semua bisa ditimpa lewat env (NEXT_PUBLIC_*), tanpa mengubah kode.
 * NILAI DEFAULT = CONTOH. Isi alamat, telepon, WhatsApp, dan peta dengan data asli sebelum go-live.
 */
const env = (v: string | undefined, d = "") => (v && v.trim() ? v.trim() : d);

function landmarks(raw: string): { name: string; distance?: string }[] {
  return raw.split(",").map((s) => s.trim()).filter(Boolean).map((s) => {
    const [name, distance] = s.split("|").map((x) => x.trim());
    return { name, distance: distance || undefined };
  });
}

export const site = {
  tagline: env(process.env.NEXT_PUBLIC_HOTEL_TAGLINE, "Hangat seperti pagi di Yogyakarta"),
  about: env(
    process.env.NEXT_PUBLIC_HOTEL_ABOUT,
    "Hotel Suryaputri menyambut Anda di Yogyakarta, kota budaya yang dikenal lewat keraton, batik, dan keramahan warganya. Suryaputri, putri matahari, menjadi semangat kami: sambutan yang hangat di setiap pagi dan istirahat yang tenang di setiap malam. Pesan kamar langsung di sini, cek ketersediaan secara real-time, bayar online, dan terima konfirmasi segera.",
  ),
  address: env(process.env.NEXT_PUBLIC_HOTEL_ADDRESS, ""),
  phone: env(process.env.NEXT_PUBLIC_HOTEL_PHONE, ""),
  email: env(process.env.NEXT_PUBLIC_HOTEL_EMAIL, ""),
  whatsapp: env(process.env.NEXT_PUBLIC_WHATSAPP, "").replace(/\D/g, ""), // 628xxxxxxxxxx
  mapQuery: env(process.env.NEXT_PUBLIC_MAP_QUERY, "Hotel Suryaputri Yogyakarta"),
  // Format "Nama|jarak, Nama|jarak". Tanpa jarak = hanya nama (jarak tidak ditebak).
  landmarks: landmarks(env(
    process.env.NEXT_PUBLIC_LANDMARKS,
    "Tugu Yogyakarta, Jalan Malioboro, Keraton Yogyakarta, Taman Sari, Stasiun Tugu, Candi Prambanan",
  )),
};
