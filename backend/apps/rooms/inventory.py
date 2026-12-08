"""Daftar kamar TETAP Hotel Suryaputri (sumber: daftar harga hotel, kolom "HARGA NORMAL").

Kamar tidak bisa ditambah/dihapus lewat aplikasi; staf hanya mengatur available/unavailable.
Mengubah daftar ini = mengubah kode (disengaja), lalu jalankan `python manage.py seed_hotel_rooms`.

ASSUMPTION: nama tipe di bawah dibuat dari fasilitas pada daftar harga (gambar tidak memberi nama tipe).
ASSUMPTION: kapasitas 2 tamu per kamar (tidak tertera di daftar harga); admin dapat mengubahnya di /admin/room-types.
"""

DEFAULT_CAPACITY = 2

# nama tipe, harga normal per malam (Rp), nomor kamar, fasilitas (nama, ikon)
FIXED_INVENTORY = [
    ("AC Standar", 180_000, ["1", "2", "3"], [("AC", "snowflake"), ("Kamar Mandi Dalam", "bath")]),
    ("AC Hemat", 150_000, ["5", "7"], [("AC", "snowflake"), ("Kamar Mandi Dalam", "bath")]),
    ("AC + TV", 200_000, ["9", "16"], [("AC", "snowflake"), ("Kamar Mandi Dalam", "bath"), ("TV", "tv")]),
    ("AC + TV + Air Panas", 285_000, ["11", "12", "14", "15"],
     [("AC", "snowflake"), ("Kamar Mandi Dalam", "bath"), ("TV", "tv"), ("Air Panas", "flame")]),
    ("Ekonomi (Kipas)", 115_000, ["10", "17", "18", "19"], [("Kamar Mandi Luar", "door-open"), ("Kipas", "fan")]),
]

ALL_ROOM_NUMBERS = [n for _, _, numbers, _ in FIXED_INVENTORY for n in numbers]
