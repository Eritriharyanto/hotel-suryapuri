"""Email konfirmasi pembayaran + receipt PDF.

Dikirim SETELAH pembayaran terverifikasi (webhook + Status API) dan reservasi berstatus confirmed. Dikirim ke email
konfirmasi yang diisi pada reservasi. Tidak berisi token/identitas sensitif. Idempoten lewat Payment.receipt_emailed_at.
"""
import logging
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from apps.payments.models import Payment, PaymentStatus

from .receipt import build_receipt_pdf, receipt_data, receipt_filename, receipt_payment_for, rupiah

logger = logging.getLogger("payments.events")


def build_receipt_email(payment: Payment) -> EmailMultiAlternatives:
    d = receipt_data(payment)
    r = payment.reservation
    name = settings.HOTEL_NAME
    subject = f"Pembayaran diterima - Booking {d['code']} | {name}"
    rooms = ", ".join(f"Kamar {x['number']} ({x['type']})" for x in d["rooms"])
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reservations/{r.pk}"
    rows = [
        ("Kode booking", d["code"]), ("Nama tamu", d["guest_name"]),
        ("Check-in", f"{d['check_in']}, mulai pukul {d['check_in_time']}"),
        ("Check-out", f"{d['check_out']}, sebelum pukul {d['check_out_time']}"),
        ("Kamar", rooms), ("Total dibayar", rupiah(d["paid_amount"])),
        ("Metode pembayaran", d["method"]), ("No. receipt", d["number"]),
    ]
    text = (
        f"Halo {d['guest_name']},\n\nPembayaran Anda sudah kami terima dan reservasi di {name} telah DIKONFIRMASI.\n\n"
        + "\n".join(f"{k}: {v}" for k, v in rows)
        + f"\n\nReceipt PDF terlampir pada email ini. Tunjukkan kode booking dan identitas asli saat check-in.\n"
        f"Lihat reservasi: {link}\n\nTerima kasih,\n{name}\n"
    )
    e = escape
    tr = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;color:#5c5766;vertical-align:top;white-space:nowrap">{e(k)}</td>'
        f'<td style="padding:6px 0;font-weight:{700 if k in ("Kode booking", "Total dibayar") else 400}">{e(v)}</td></tr>'
        for k, v in rows
    )
    html = f"""<!doctype html><html lang="id"><body style="margin:0;background:#faf6ee;font-family:Arial,Helvetica,sans-serif;color:#1b1b2f">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;background:#fff;border:1px solid #e8dfcf">
<tr><td style="background:#1d2352;padding:22px 24px"><div style="font-family:Georgia,'Times New Roman',serif;font-size:26px;color:#fff;font-weight:700">{e(name)}</div>
<div style="color:#e0a63a;font-size:11px;letter-spacing:2px;margin-top:4px">{e((settings.HOTEL_CITY or '').upper())}</div></td></tr>
<tr><td style="height:4px;background:#e0a63a;font-size:0;line-height:0">&nbsp;</td></tr>
<tr><td style="padding:24px">
<p style="margin:0 0 6px;font-size:18px;font-weight:700">Pembayaran diterima, reservasi dikonfirmasi</p>
<p style="margin:0 0 16px;color:#5c5766">Halo {e(d['guest_name'])}, terima kasih. Berikut ringkasan reservasi Anda.</p>
<table role="presentation" cellpadding="0" cellspacing="0" style="border-top:1px solid #e8dfcf;border-bottom:1px solid #e8dfcf;width:100%;font-size:14px">{tr}</table>
<p style="margin:16px 0 0;font-size:14px">Receipt dalam bentuk <b>PDF terlampir</b> pada email ini. Tunjukkan kode booking dan identitas asli (KTP/Paspor) saat check-in.</p>
<p style="margin:18px 0 0"><a href="{e(link)}" style="display:inline-block;background:#e0a63a;color:#1b1b2f;text-decoration:none;font-weight:700;padding:11px 18px">Lihat reservasi saya</a></p>
</td></tr>
<tr><td style="padding:14px 24px;background:#faf6ee;color:#5c5766;font-size:12px">Email ini dikirim otomatis. {e(' | '.join(x for x in (settings.HOTEL_ADDRESS, settings.HOTEL_PHONE, settings.HOTEL_EMAIL) if x))}</td></tr>
</table></td></tr></table></body></html>"""
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [r.guest_email])
    msg.attach_alternative(html, "text/html")
    msg.attach(receipt_filename(payment), build_receipt_pdf(payment), "application/pdf")
    return msg


def send_receipt_email(payment_id, *, force: bool = False) -> str:
    """Kirim email. Hasil: 'sent' | 'skip_not_eligible' | 'skip_already_sent'.

    `force=True` (kirim ulang oleh pelanggan) mengabaikan penanda 'sudah terkirim'.
    Klaim atomik di awal mencegah dua worker mengirim ganda; bila pengiriman gagal, klaim dilepas agar bisa diulang.
    """
    payment = Payment.objects.select_related("reservation__user", "reservation__promotion").filter(pk=payment_id).first()
    if payment is None or payment.status != PaymentStatus.PAID or receipt_payment_for(payment.reservation) is None:
        return "skip_not_eligible"
    if force:
        previous = payment.receipt_emailed_at
    else:
        claimed = Payment.objects.filter(pk=payment.pk, receipt_emailed_at__isnull=True).update(receipt_emailed_at=timezone.now())
        if not claimed:
            return "skip_already_sent"
        previous = None
    try:
        build_receipt_email(payment).send(fail_silently=False)
    except Exception:
        if not force:
            Payment.objects.filter(pk=payment.pk).update(receipt_emailed_at=previous)
        raise
    if force:
        Payment.objects.filter(pk=payment.pk).update(receipt_emailed_at=timezone.now())
    logger.info("receipt_email_sent payment=%s force=%s", payment.pk, force)
    return "sent"
