# Hotel Suryaputri — reservasi hotel (Backend sampai Phase 6 + Frontend pelanggan, resepsionis, admin)

Django + DRF + PostgreSQL. Status: **Phase 1** desain, **Phase 2** fondasi/akun/kamar, **Phase 3** reservasi,
availability, harga, promo, pembatalan, expiry, dan anti double booking, **Phase 4** pembayaran Midtrans (Snap) + webhook,
refund, rekonsiliasi, notifikasi in-app/email.
Semua fase selesai (Phase 1-6). Yang belum: lihat "Belum terverifikasi" di bawah.

## Menjalankan semuanya (development, 3 terminal)

```bash
# 1) Database + Redis + backend (Docker)
cp backend/.env.example backend/.env           # isi DJANGO_SECRET_KEY
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_hotel_rooms   # 15 kamar tetap sesuai daftar harga (aman diulang)
docker compose exec web python manage.py seed_dev     # akun: customer@example.com / example.coadmin@m
# 2) Frontend
cd frontend && cp .env.example .env.local && npm install && npm run dev      # http://localhost:3000
```
Pembayaran: lihat bagian "Phase 4" di bawah. Tanpa akun Midtrans, pakai simulator: di `backend/.env` set
`PAYMENT_GATEWAY_CLASS=apps.payments.tests.fake.FileBackedFakeGateway` (DEBUG=True), di `frontend/.env.local` set
`NEXT_PUBLIC_PAYMENT_MODE=fake`; halaman bayar akan menampilkan perintah `dev_simulate_payment` untuk dijalankan
(`docker compose exec web python manage.py dev_simulate_payment <kode> settlement`). Email verifikasi di development
tercetak di log backend (`docker compose logs web`). Detail frontend: `frontend/README.md`.

## Setup (Docker)

```bash
cp backend/.env.example backend/.env      # isi DJANGO_SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(64))"
docker compose up -d --build              # db, redis, web, worker, beat
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_dev   # HANYA development
```

API: http://localhost:8000/api/ · Django Admin (dev saja): /django-admin/

Tanpa Docker: butuh PostgreSQL ≥ 13 dan Redis. Jalankan `runserver`, `celery -A config worker -l info`,
dan `celery -A config beat -l info` (beat menjalankan job expiry tiap menit).

## Test

```bash
cd backend && DJANGO_SETTINGS_MODULE=config.settings.test python manage.py test apps
```

**Test WAJIB memakai PostgreSQL** (default: `postgres://hotel:hotel@localhost:5432/hotel`, ganti lewat `DATABASE_URL`;
user DB harus boleh membuat database test). Sebabnya: exclusion constraint dan test concurrency tidak bisa dijalankan di SQLite.
283 test, termasuk test race condition dengan koneksi DB nyata (thread paralel).

Migrasi membuat extension `btree_gist` (bawaan PostgreSQL contrib; tersedia di Postgres Docker image dan trusted extension
di managed PostgreSQL modern). Jika DB user tidak berhak, aktifkan sekali oleh owner: `CREATE EXTENSION btree_gist;`.

## Endpoint

| Method | Endpoint | Role |
|--------|----------|------|
| GET | /api/auth/csrf/ | Publik |
| POST | /api/auth/register/, /verify-email/, /login/, /google/, /forgot-password/, /reset-password/ | Publik |
| POST | /api/auth/refresh/, /logout/ | Cookie refresh + CSRF |
| GET/PATCH | /api/auth/me/ · POST /api/auth/change-password/ | Login |
| GET | /api/rooms/, /api/rooms/{id}/ | Publik |
| GET | /api/rooms/availability/?check_in_date=&check_out_date=&guests= | Publik |
| POST | /api/reservations/quote/ | Customer (pratinjau harga + cek ketersediaan) |
| POST | /api/reservations/ | Customer, header `Idempotency-Key` wajib, email harus terverifikasi |
| GET | /api/reservations/, /api/reservations/{id}/ | Customer (milik sendiri; milik orang lain = 404) |
| GET | /api/reservations/{id}/cancellation-preview/ | Customer |
| POST | /api/reservations/{id}/cancel/ | Customer |
| POST | /api/payments/create/ `{"reservation_id"}` | Customer (membuat/memakai ulang transaksi Snap; harga dari DB) |
| GET | /api/payments/{id}/ · POST /api/payments/{id}/sync/ | Customer pemilik (sync = tanya status ke gateway) |
| POST | /api/payments/webhook/ | Publik, **diverifikasi** (signature + cek ulang ke Status API) |
| GET | /api/notifications/, /unread-count/ · POST /{id}/read/, /read-all/ | Login (hanya milik sendiri) |
| GET | /api/admin/payments/ · POST /{id}/sync/ | Admin (tidak ada "tandai lunas" manual) |
| GET/POST | /api/admin/refunds/ · POST /{id}/complete-manual/, /{id}/retry/ | Admin |
| GET/PATCH | /api/admin/users/ · POST /api/admin/receptionists/ | Admin |
| CRUD | /api/admin/room-types/, /facilities/, /rooms/ | Admin |
| GET/POST/DELETE | /api/admin/room-blocks/ | Admin |
| CRUD | /api/admin/promotions/ (tanpa delete) | Admin |
| GET/PATCH | /api/admin/settings/ (pajak, service, hold, batas) | Admin |
| GET/POST/PATCH | /api/admin/cancellation-policies/ | Admin |

Body reservasi/quote:

```json
{"check_in_date": "2026-11-10", "check_out_date": "2026-11-12", "guest_count": 2,
 "items": [{"room_type": 1, "quantity": 1}], "promo_code": "WELCOME10"}
```

Field harga dari klien diabaikan; harga selalu dihitung ulang backend. Format error: `{"code","message","details"}`.
Kode error penting: `rooms_unavailable` (409), `invalid_transition` (409), `cancellation_not_allowed` (409),
`email_not_verified` (403), `validation_error` (400).

## Phase 5: resepsionis (check-in, check-out, status kamar)

Semua endpoint di `/api/receptionist/` (role receptionist atau admin; backend yang memeriksa, bukan frontend).

| Endpoint | Fungsi |
|---|---|
| `GET dashboard/` | okupansi, kedatangan/keberangkatan hari ini, terlambat |
| `GET reservations/?scope=arrivals_today\|late_arrivals\|departures_today\|overdue_departures\|in_house\|upcoming&search=` | daftar reservasi staf |
| `GET reservations/lookup/?code=` | cari by kode |
| `POST check-in/` | check-in (identitas wajib) |
| `POST check-out/` | check-out, kamar jadi `cleaning` |
| `POST reservations/{id}/no-show/`, `POST reservations/{id}/reassign-room/` | no-show, pindah kamar |
| `GET rooms/`, `PATCH rooms/{id}/status/` | papan status kamar |

Aturan: check-in hanya untuk reservasi `confirmed` dengan pembayaran lunas, hari ini dalam rentang menginap, dan semua kamar `available`.
Check-in lebih awal hanya admin + `override_reason`. Resepsionis hanya boleh mengubah kamar cleaning<->available; maintenance hanya admin.
Setiap aksi dicatat di `audit_logs`.

**Wajib:** `FIELD_ENCRYPTION_KEY` (kunci Fernet; boleh banyak, dipisah koma, untuk rotasi). Nomor identitas dienkripsi, hanya 4 digit terakhir
yang tampil. Hilang kunci = data identitas lama tak terbaca. Buat: `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`.
Login dev: `receptionist@example.com` (password seed).
login dev: `admin@example.com`,

ASSUMPTION: tanpa walk-in; no-show tidak refund otomatis; check-in boleh sepanjang hari tanggal check-in (jam 14.00 tidak dipaksa);
pindah kamar hanya dalam tipe yang sama.

## Phase 6: admin, laporan, review, upload gambar

**Landing page** menampilkan carousel foto hotel (geser/swipe, drag mouse, panah, keyboard, indikator) dari `GET /api/gallery/`.
Foto diunggah admin di `/admin/gallery`. Selama galeri kosong, beranda menampilkan latar fajar polos (bukan foto palsu).
Development: `python manage.py seed_demo_gallery` membuat 5 gambar CONTOH (gradien). Ganti dengan foto asli hotel.

| Endpoint (admin) | Fungsi |
|---|---|
| `GET dashboard/` | ringkasan: reservasi, check-in/out hari ini, kamar, pendapatan, status pembayaran |
| `GET reports/?range=today\|week\|month\|custom&start=&end=` | pendapatan, reservasi, okupansi, pembatalan, pembayaran, tipe terlaris (maks 366 hari) |
| `GET audit-logs/` | log audit (filter `action`, `actor_role`, `target_type`) |
| `POST/PATCH/DELETE gallery/`, `room-images/` | unggah gambar (multipart) |
| `GET/PATCH reviews/` | moderasi: hanya status published/hidden |
| (sudah ada) `users/`, `receptionists/`, `rooms/`, `room-types/`, `facilities/`, `promotions/`, `payments/`, `refunds/`, `settings/` | |

Publik/pelanggan: `GET /api/reviews/` (+`?room_type=`), `GET /api/reviews/summary/`, `GET|POST|PATCH /api/reviews/mine/`.

**Upload gambar (aman):** tipe ditentukan dari isi berkas (Pillow), hanya JPEG/PNG/WEBP, maks 5 MB (`IMAGE_MAX_UPLOAD_MB`), min 400 px, tanpa animasi;
gambar di-encode ulang ke WEBP (membuang EXIF/GPS dan payload tersembunyi), nama berkas UUID dari server. SVG ditolak.
Storage: `IMAGE_STORAGE_CLASS` = `LocalImageStorage` (dev, `MEDIA_ROOT`) atau `S3ImageStorage` (production: `S3_BUCKET`, `S3_REGION`, `IMAGE_PUBLIC_BASE_URL`; butuh `pip install boto3`).

**Review:** hanya pemilik reservasi berstatus `checked_out`, satu per reservasi, boleh diedit pemiliknya. Nama publik disingkat ("Budi S."), email tidak pernah tampil.

**Definisi laporan** (lihat docstring `apps/reports/services.py`): pendapatan = tanggal pembayaran (cash basis), bersih = bruto - refund selesai;
okupansi = malam-kamar terjual / (kamar aktif sekarang x hari).

ASSUMPTION: Cloudinary tidak diimplementasikan (S3 saja); integrasi S3 belum diuji ke bucket sungguhan. Pengaturan pajak, jam, batas pesanan, dan kebijakan pembatalan bisa diubah di `/admin/settings`.

## Cara anti double booking bekerja

1. **Lapisan 1 (aplikasi):** booking berjalan di `transaction.atomic()`, mengunci (`select_for_update`) semua kamar aktif
   pada tipe yang diminta, diurutkan berdasarkan id (tidak deadlock). Booking lain untuk tipe yang sama menunggu,
   lalu melihat data terbaru.
2. **Lapisan 2 (database):** `reservation_rooms` punya exclusion constraint
   `EXCLUDE USING gist (room WITH =, stay_range WITH &&) WHERE is_active`. Walau lapisan 1 pernah salah, PostgreSQL menolak
   baris yang tumpang tindih (dikonversi menjadi 409 `rooms_unavailable`).
3. Rentang `[check_in, check_out)`: tanggal check-out bukan malam yang dihuni, sehingga 10-12 lalu 12-14 diizinkan,
   sedangkan 10-12 dan 11-13 ditolak.
4. Hold pembayaran yang sudah lewat waktu tidak dihitung sebagai blokir (query availability), dan disapu di dalam
   transaksi booking, sehingga tidak menunggu job. Job Celery Beat menandainya `expired` tiap menit.

Trade-off: booking untuk tipe kamar yang sama diserialisasi (antri), bukan paralel. Untuk satu hotel dengan puluhan
kamar ini tidak masalah dan jauh lebih sederhana dan benar daripada skema lock halus.

Bukti: `test_concurrency.py` (8 thread, 1 kamar → tepat 1 berhasil; N pelanggan, K kamar → tepat K berhasil di kamar berbeda;
kuota promo terakhir → tepat 1; constraint saja tanpa lock aplikasi → tepat 1). Saya juga mencopot kedua pengaman
sebagai uji mutasi: 8 dari 8 customer berhasil memesan kamar yang sama, jadi test ini memang mendeteksi double booking.

## Phase 4: pembayaran (Midtrans Snap)

### Alur
1. `POST /api/payments/create/` → backend membuat baris `payments` (jumlah dari reservasi di DB), meminta token Snap
   ke Midtrans **di luar transaksi DB**, lalu menyimpan token. Frontend membuka Snap dengan token itu.
2. Midtrans mengirim notifikasi ke `/api/payments/webhook/`. Backend **tidak mempercayai isi notifikasi**: signature hanya
   filter awal, lalu status diambil ulang dari Status API (sumber kebenaran) sebelum mengubah apa pun.
3. `settlement` / `capture` + `fraud_status=accept` → payment `paid`, reservasi `confirmed`. `capture` + `challenge` tetap pending.
4. Jika webhook hilang: tombol/endpoint `sync` dan job `reconcile_pending_payments` (tiap 5 menit) menanyakan status ke gateway.

### Menjalankan dengan sandbox Midtrans
1. Daftar di https://dashboard.sandbox.midtrans.com → Settings → Access Keys → isi `MIDTRANS_SERVER_KEY` dan `MIDTRANS_CLIENT_KEY` di `backend/.env`.
2. Webhook butuh URL publik. Saat development pakai tunnel, mis. `cloudflared tunnel --url http://localhost:8000` atau `ngrok http 8000`.
3. Dashboard Sandbox → Settings → Payment → **Notification URL**: `https://<tunnel>/api/payments/webhook/`.
4. Pastikan `ALLOWED_HOSTS` memuat host tunnel. Buat reservasi → bayar di Snap → simulasikan pembayaran dengan
   Midtrans Payment Simulator → status berubah lewat webhook.

### Simulasi lokal tanpa akun Midtrans (hanya development)
```bash
# backend/.env
DEBUG=True
PAYMENT_GATEWAY_CLASS=apps.payments.tests.fake.FileBackedFakeGateway
# setelah membuat pembayaran, "bayar" lewat command:
python manage.py dev_simulate_payment <payment_code> settlement     # juga: pending|deny|cancel|expire|capture
```
Command menolak jalan jika `DEBUG=False` atau gateway bukan fake, dan `settings.prod` menolak start bila gateway fake dipakai.
Ini **bukan** pengganti uji sandbox: tidak membuktikan format signature Midtrans.

### Refund
- Refund mengikuti policy yang di-snapshot pada reservasi (lihat Phase 3) dan dieksekusi oleh task Celery dengan `refund_key`
  tetap, sehingga percobaan ulang tidak membuat refund ganda. Maksimal satu refund otomatis per payment.
- Refund otomatis penuh dibuat bila: pembayaran terlambat dan kamar sudah terisi, pembayaran masuk setelah reservasi dibatalkan,
  atau ada pembayaran ganda. Admin mendapat notifikasi in-app.
- Metode yang tidak bisa direfund lewat API (mis. transfer bank/VA), penolakan gateway, atau gateway tidak terjangkau setelah
  beberapa kali percobaan → status `manual_required`: admin transfer manual lalu `complete-manual` dengan nomor referensi.

### Job Celery Beat
`expire_stale_payments` (tiap menit), `reconcile_pending_payments` (5 menit), `retry_stuck_refunds` (10 menit), plus job expiry reservasi dari Phase 3.

### Keamanan & konsistensi
- Urutan kunci global **payment → room → reservation** dipakai webhook, pembatalan, dan sinkronisasi. `create_payment` memakai
  advisory lock per reservasi (bukan kunci baris reservasi lebih dulu). Test concurrency menemukan deadlock di sini sebelum diperbaiki.
- Webhook idempoten (`event_hash` unik), notifikasi usang/terbalik urutan tidak menurunkan status `paid`.
- Payload kartu dan `signature_key` tidak disimpan. Server key tidak pernah dikirim ke frontend.

### Yang BELUM terverifikasi (wajib dicek sebelum production)
- **Rumus signature Midtrans** (`SHA512(order_id + status_code + gross_amount + ServerKey)`) ditulis dari pengetahuan umum,
  halaman dokumentasi resminya gagal diambil saat pengerjaan. Karena status tetap dikonfirmasi lewat Status API, notifikasi palsu
  tidak bisa melunasi, tetapi notifikasi **asli bisa ditolak** jika rumusnya keliru. Uji dengan satu pembayaran sandbox nyata dan
  cek log `webhook_invalid_signature`.
- Perilaku refund per metode bayar (mis. capture kartu vs settlement, batas waktu refund) mengikuti dokumentasi yang dibaca, belum diuji ke sandbox.

## Keputusan Phase 3 (dan asumsinya)

- Customer memilih **tipe kamar**; sistem mengalokasikan nomor kamar (dan membagi tamu antar kamar).
- Pajak 10%, service 10% dihitung dari `subtotal - diskon`, dibulatkan ke Rupiah (half-up). Semua bisa diubah lewat `/api/admin/settings/`.
- Hold pembayaran 60 menit. Batas 30 malam per booking, 365 hari ke depan, 5 kamar per reservasi (configurable).
- Pembatalan: ≥7 hari sebelum check-in refund 100%, ≥3 hari 50%, sisanya 0%; boleh sampai jam check-in. Aturan **di-snapshot**
  ke reservasi, sehingga perubahan policy hanya berlaku untuk reservasi baru.
- Reservasi `waiting_payment` yang dibatalkan tidak ada refund (belum dibayar). Perhitungan refund sudah dikembalikan oleh
  `cancel`; pencatatan dan eksekusi refund ke gateway sudah dikerjakan di Phase 4.
- Status `confirmed` hanya dicapai lewat pembayaran terverifikasi. Satu-satunya pengecualian adalah data `seed_dev`.
- Pembayaran terlambat (reservasi sudah `expired`): `expired → confirmed` hanya berhasil jika kamar masih bebas (sudah diuji);
  jika tidak, refund penuh dibuat otomatis (Phase 4).
- Quota promo diklaim atomik, dikembalikan saat expired/cancelled. Jika pembayaran terlambat mengaktifkan kembali reservasi
  berdiskon saat kuota sudah penuh, diskon tetap dihormati (pelanggan sudah membayar harga itu) dan dicatat di log.
- Email wajib terverifikasi untuk membuat reservasi (quote dan availability tidak butuh).
- Idempotency-Key yang sama mengembalikan reservasi yang sama (tanpa membandingkan isi request).

## Deployment production (satu server, Docker + HTTPS otomatis)

File: `docker-compose.prod.yml`, `Caddyfile`, `backend/Dockerfile.prod`, `frontend/Dockerfile`, `.env.production.example`.

1. Server Linux dengan Docker; DNS A-record domain mengarah ke server; port 80 dan 443 terbuka.
2. `cp .env.production.example .env.production`, isi semua nilai (DOMAIN, POSTGRES_PASSWORD, DJANGO_SECRET_KEY, FIELD_ENCRYPTION_KEY, Midtrans, SMTP).
   **Cadangkan `FIELD_ENCRYPTION_KEY`** di tempat aman (hilang = nomor identitas tamu lama tidak terbaca).
3. `docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build`
   (urutan otomatis: db, migrate + collectstatic, web/worker/beat, frontend, caddy).
4. Buat admin pertama: `docker compose --env-file .env.production -f docker-compose.prod.yml run --rm web python manage.py createsuperuser`
   (otomatis berperan `admin`; akun resepsionis dan admin lain dibuat dari `/admin/users`).
5. Midtrans dashboard: Payment Notification URL = `https://DOMAIN/api/payments/webhook/`.
6. Tambahkan foto hotel di `/admin/gallery` (muncul di carousel landing) dan foto tipe kamar di `/admin/room-types`.

Satu domain untuk frontend dan API (Caddy: `/api/*` ke Django, selainnya ke Next.js; `/media` dan `/static` dilayani Caddy), jadi cookie
aman tanpa CORS lintas-domain. Postgres/Redis tidak dibuka ke luar. `beat` harus tepat satu instance. `manage.py check --deploy` bersih.

BELUM diuji: build image dan menjalankan stack ini di server sungguhan (lingkungan pengembangan tidak punya Docker daemon);
`docker compose config` valid dan settings prod lolos `check --deploy`. Coba dulu di staging.

## Catatan production

- `DJANGO_SETTINGS_MODULE=config.settings.prod`, `DEBUG=False`, `ALLOWED_HOSTS`, `COOKIE_DOMAIN` (mis. `.example.com`),
  `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `NUM_PROXIES`. Jalankan gunicorn di belakang Nginx (HTTPS), plus worker dan **beat** Celery
  (satu instance beat saja).
- Django Admin mati di production kecuali `ENABLE_DJANGO_ADMIN=True`.
- Access token yang sudah terbit tetap valid maksimal 15 menit setelah logout/ganti password; refresh token langsung dicabut.
- Versi di `requirements.txt` adalah versi yang terpasang saat dikerjakan; cek pembaruan keamanan sebelum deploy.


## Kamar tetap, status, receipt PDF (revisi terbaru)

- **Kamar tetap** (15 kamar, 5 tipe sesuai daftar harga): dipasang oleh `python manage.py seed_hotel_rooms` (idempoten; di
  production otomatis dijalankan oleh service `migrate` di `docker-compose.prod.yml`). Harga yang sudah diubah admin tidak
  ditimpa kecuali `--reset-prices`. Kamar/tipe lain dinonaktifkan, tidak dihapus.
- Admin/resepsionis **tidak bisa menambah atau menghapus kamar**; hanya mengubah status kamar menjadi `available` /
  `unavailable` (menu Status kamar, ada tampilan per tanggal). Admin hanya mengubah harga/deskripsi/fasilitas/foto tipe.
- Kamar `unavailable` tidak ditawarkan untuk pemesanan baru. Bila semua kamar suatu tipe sudah dipesan pada tanggal yang
  dipilih, tipe itu tetap tampil dengan label **Tidak tersedia** dan tombol Pesan nonaktif.
- Setelah pembayaran terverifikasi (webhook + Status API), backend mengirim **email konfirmasi** (kode booking, nama,
  check-in/check-out, rincian) dengan **receipt PDF terlampir** (ReportLab). Dikirim sekali (`Payment.receipt_emailed_at`);
  pelanggan bisa unduh PDF atau kirim ulang dari halaman reservasi, staf bisa unduh dari detail reservasi.
  Email ini dikirim oleh backend kita, bukan oleh Midtrans. Pastikan `EMAIL_*`, `DEFAULT_FROM_EMAIL`, Celery worker, dan
  `HOTEL_NAME/CITY/ADDRESS/PHONE/EMAIL` terisi.
