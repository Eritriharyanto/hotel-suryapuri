"""Teks notifikasi per event (Bahasa Indonesia). Tidak berisi data sensitif (token, nomor identitas, dsb.)."""
from .models import NotificationType as T
from .services import notify

EMAIL = ("inapp", "email")
INAPP = ("inapp",)


def _data(reservation, **extra):
    return {"reservation_id": str(reservation.pk), "reservation_code": reservation.reservation_code, **extra}


def reservation_created(reservation):
    notify(
        reservation.user, T.RESERVATION_CREATED, "Reservasi dibuat",
        f"Reservasi {reservation.reservation_code} dibuat. Selesaikan pembayaran sebelum batas waktu agar kamar Anda aman.",
        _data(reservation), channels=INAPP,
    )


def on_status_changed(reservation, from_status, to_status):
    code = reservation.reservation_code
    if to_status == "confirmed":
        notify(reservation.user, T.RESERVATION_CONFIRMED, "Reservasi dikonfirmasi",
               f"Pembayaran diterima. Reservasi {code} telah dikonfirmasi. Sampai jumpa!", _data(reservation),
               channels=INAPP)  # email konfirmasi + receipt PDF dikirim terpisah oleh payments.services.receipt_email
    elif to_status == "cancelled":
        notify(reservation.user, T.RESERVATION_CANCELLED, "Reservasi dibatalkan",
               f"Reservasi {code} telah dibatalkan.", _data(reservation), channels=EMAIL)
    elif to_status == "expired":
        notify(reservation.user, T.RESERVATION_EXPIRED, "Batas pembayaran habis",
               f"Reservasi {code} kedaluwarsa karena belum dibayar. Silakan buat reservasi baru bila masih berminat.",
               _data(reservation), channels=INAPP)
    elif to_status == "checked_in":
        notify(reservation.user, T.CHECK_IN, "Check-in berhasil", f"Selamat datang! Check-in untuk {code} tercatat.",
               _data(reservation), channels=INAPP)
    elif to_status == "checked_out":
        notify(reservation.user, T.CHECK_OUT, "Check-out berhasil",
               f"Terima kasih telah menginap. Check-out {code} tercatat. Anda dapat memberi ulasan.",
               _data(reservation), channels=INAPP)


def payment_paid(reservation, payment):
    notify(reservation.user, T.PAYMENT_PAID, "Pembayaran berhasil",
           f"Pembayaran untuk reservasi {reservation.reservation_code} telah kami terima.",
           _data(reservation, payment_id=str(payment.pk)), channels=INAPP)


def payment_failed(reservation, payment):
    notify(reservation.user, T.PAYMENT_FAILED, "Pembayaran gagal",
           f"Pembayaran untuk reservasi {reservation.reservation_code} tidak berhasil. Anda dapat mencoba lagi selama batas waktu belum habis.",
           _data(reservation, payment_id=str(payment.pk)), channels=INAPP)


def refund_requested(reservation, refund):
    notify(reservation.user, T.REFUND_REQUESTED, "Refund diproses",
           f"Refund untuk reservasi {reservation.reservation_code} sedang diproses.",
           _data(reservation, refund_id=refund.pk), channels=EMAIL)


def refund_completed(reservation, refund):
    notify(reservation.user, T.REFUND_COMPLETED, "Refund selesai",
           f"Refund untuk reservasi {reservation.reservation_code} telah selesai diproses.",
           _data(reservation, refund_id=refund.pk), channels=EMAIL)


def refund_manual(reservation, refund):
    notify(reservation.user, T.REFUND_MANUAL, "Refund diproses manual",
           f"Refund untuk reservasi {reservation.reservation_code} diproses manual oleh tim kami. Kami akan menghubungi Anda.",
           _data(reservation, refund_id=refund.pk), channels=EMAIL)
