# Hotel Suryaputri — Frontend (pelanggan, resepsionis, admin)

Next.js (App Router, TypeScript strict) + Tailwind 4. Terhubung ke backend Django lewat cookie httpOnly + header CSRF.
Tidak ada rahasia di frontend: hanya `NEXT_PUBLIC_*` (client key Midtrans aman dipublikasikan; **server key hanya di backend**).

## Halaman
`/` beranda · `/rooms` (cari + ketersediaan) · `/rooms/[id]` · `/login` · `/register` · `/forgot-password` ·
`/reset-password` · `/verify-email` · `/auth/google/callback` · `/booking` · `/payment/[id]` (Snap + polling) ·
`/reservations` · `/reservations/[id]` (batal + info refund) · `/profile` · lonceng notifikasi di header.
Panel resepsionis dan admin dibuat di fase berikutnya (akun staf melihat pesan penjelasan di halaman pelanggan).

## Tampilan dan konten landing

Desain: krem hangat, emas, dan indigo; judul serif (Cormorant), motif kawung tipis sebagai pembatas dan latar footer.
Isi yang perlu diganti pemilik hotel ada di `src/lib/site.ts` dan bisa ditimpa lewat env tanpa ubah kode:
`NEXT_PUBLIC_HOTEL_TAGLINE`, `_HOTEL_ABOUT`, `_HOTEL_ADDRESS`, `_HOTEL_PHONE`, `_HOTEL_EMAIL`, `_WHATSAPP` (tombol WhatsApp hanya tampil bila diisi),
`_MAP_QUERY` (embed Google Maps), `_LANDMARKS` (`Nama|jarak, Nama|jarak`; jarak jangan diisi bila belum diukur).
Foto hero dan dua blok gambar diambil dari galeri (`/admin/gallery`). Teks default adalah CONTOH.

## Panel resepsionis (`/receptionist`)

Hari ini, Reservasi (+detail check-in/out/no-show/pindah kamar), Check-in, Check-out, Kamar. Login sebagai `receptionist@example.com`. Guard hanya UX; otorisasi di backend.

## Panel admin (`/admin`)

Ringkasan, Laporan (grafik SVG + tabel data), Reservasi, Pembayaran, Tipe kamar (+fasilitas, upload foto), Kamar, Galeri landing, Promo, Review, Pengguna (+tambah resepsionis), Audit. Khusus role admin; otorisasi di backend.

## Menjalankan
```bash
cd frontend
cp .env.example .env.local        # sesuaikan (lihat di bawah)
npm install
npm run dev                       # http://localhost:3000
# produksi:  npm run build && npm start
```
Backend harus jalan di `NEXT_PUBLIC_API_URL` (default `http://localhost:8000/api`) dan `FRONTEND_URL`,
`CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` di backend harus berisi `http://localhost:3000`.
Gunakan `localhost` di kedua sisi (jangan campur `127.0.0.1`), supaya cookie dianggap satu situs.

## Variabel environment
| Variabel | Fungsi |
|---|---|
| `NEXT_PUBLIC_API_URL` | Alamat API backend (berakhiran `/api`) |
| `NEXT_PUBLIC_HOTEL_NAME` | Nama hotel di header/footer/judul (nama contoh bersifat fiktif) |
| `NEXT_PUBLIC_MIDTRANS_CLIENT_KEY`, `NEXT_PUBLIC_MIDTRANS_ENV` | Snap: client key dan `sandbox`/`production` |
| `NEXT_PUBLIC_PAYMENT_MODE` | `fake` hanya untuk simulasi lokal (halaman bayar menampilkan perintah simulator, bukan Snap) |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID`, `NEXT_PUBLIC_GOOGLE_REDIRECT_URI` | Login Google (opsional; tombol tersembunyi bila kosong). Redirect URI harus sama persis dengan `GOOGLE_REDIRECT_URI` backend dan terdaftar di Google Cloud |

Nilai `NEXT_PUBLIC_*` ditanam saat **build**: ubah env lalu build ulang.

## Catatan teknis
- **Auth:** token ada di cookie httpOnly (tidak terbaca JavaScript). Request tidak-aman mengirim `X-CSRFToken` dari `/api/auth/csrf/`.
  Saat 401, klien mencoba `/auth/refresh/` sekali lalu mengulang request. Penjaga halaman (`RequireAuth`) hanya kenyamanan UX; otorisasi sebenarnya di backend.
- **Harga** selalu dihitung backend (`/reservations/quote/`); frontend hanya menampilkan. `Idempotency-Key` dibuat per isian pemesanan sehingga klik ganda/ulang tidak membuat reservasi ganda.
- **Pembayaran:** callback Snap (`onSuccess` dll.) **tidak** dianggap bukti lunas. Halaman memanggil `/payments/{id}/sync/` dan polling `/payments/{id}/`; status resmi dari backend (yang memverifikasi ke Midtrans).
- Data diambil di sisi klien (cookie auth), jadi halaman publik tidak di-render server. Bila SEO katalog penting, pindahkan `/rooms` ke server component di fase berikutnya.
- Foto kamar memakai `image_url` dari backend; bila belum ada, tampil placeholder CSS.
