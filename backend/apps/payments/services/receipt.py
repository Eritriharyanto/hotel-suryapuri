"""Receipt pembayaran hotel dalam bentuk PDF (reportlab, tanpa dependensi sistem).

Seluruh isi dibaca dari database pada saat dibuat; frontend tidak pernah memberi angka/teks untuk receipt.
Teks dari pengguna (nama tamu dsb.) selalu di-escape sebelum masuk Paragraph reportlab.
"""
import io
from datetime import date
from decimal import Decimal
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.payments.models import Payment, PaymentStatus
from apps.reservations.models import HotelSettings, ReservationStatus

INDIGO = colors.HexColor("#1d2352")
GOLD = colors.HexColor("#e0a63a")
CREAM = colors.HexColor("#faf6ee")
LINE = colors.HexColor("#e8dfcf")
INK = colors.HexColor("#1b1b2f")
MUTED = colors.HexColor("#5c5766")
OK = colors.HexColor("#1f7a45")

DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
METHODS = {
    "gopay": "GoPay", "qris": "QRIS", "shopeepay": "ShopeePay", "dana": "DANA", "ovo": "OVO",
    "bank_transfer": "Transfer Bank (Virtual Account)", "echannel": "Mandiri Bill", "credit_card": "Kartu Kredit/Debit",
    "cstore": "Gerai Retail", "akulaku": "Akulaku PayLater", "kredivo": "Kredivo",
}
RECEIPT_OK = (ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN, ReservationStatus.CHECKED_OUT)


def rupiah(value) -> str:
    return "Rp " + f"{Decimal(value):,.0f}".replace(",", ".")


def fmt_date(d: date) -> str:
    return f"{DAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]} {d.year}"


def fmt_time(t) -> str:
    return f"{t.hour:02d}.{t.minute:02d} WIB"


def fmt_datetime(dt) -> str:
    dt = timezone.localtime(dt)
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}, {dt.hour:02d}.{dt.minute:02d} WIB"


def payment_method_label(raw: str) -> str:
    return METHODS.get(raw, raw.replace("_", " ").title() if raw else "-")


def receipt_number(payment) -> str:
    """Stabil dan unik: diturunkan dari payment_code (unik) dan tanggal bayar."""
    stamp = timezone.localtime(payment.paid_at).strftime("%Y%m%d") if payment.paid_at else "00000000"
    return f"RCP-{stamp}-{payment.payment_code.rsplit('-', 1)[-1].upper()}"


def receipt_filename(payment) -> str:
    return f"Receipt-{payment.reservation.reservation_code}.pdf"


def receipt_payment_for(reservation):
    """Pembayaran lunas yang menjadi dasar receipt, atau None bila reservasi belum/tidak berhak punya receipt."""
    if reservation.status not in RECEIPT_OK:
        return None
    return reservation.payments.filter(status=PaymentStatus.PAID).order_by("-paid_at").first()


def receipt_data(payment: Payment) -> dict:
    r = payment.reservation
    cfg = HotelSettings.get()
    rooms = [
        {"number": x.room.room_number, "type": x.room.room_type.name, "guests": x.guests,
         "price": x.price_per_night, "subtotal": x.subtotal}
        for x in r.reservation_rooms.select_related("room__room_type").order_by("room__room_number")
    ]
    rooms.sort(key=lambda x: (0, int(x["number"])) if x["number"].isdigit() else (1, 0))
    return {
        "number": receipt_number(payment), "code": r.reservation_code, "guest_name": r.guest_name, "guest_email": r.guest_email,
        "guest_phone": r.guest_phone, "guest_count": r.guest_count, "nights": r.nights,
        "check_in": fmt_date(r.check_in_date), "check_in_time": fmt_time(cfg.check_in_time),
        "check_out": fmt_date(r.check_out_date), "check_out_time": fmt_time(cfg.check_out_time),
        "rooms": rooms, "subtotal": r.subtotal, "discount": r.discount, "promo": r.promotion.code if r.promotion_id else "",
        "tax": r.tax, "tax_rate": r.tax_rate, "service": r.service_charge, "service_rate": r.service_rate, "total": r.total_price,
        "paid_amount": payment.amount, "method": payment_method_label(payment.payment_method),
        "payment_code": payment.payment_code, "transaction_id": payment.gateway_transaction_id or "",
        "paid_at": fmt_datetime(payment.paid_at) if payment.paid_at else "-",
    }


def _pct(v) -> str:
    text = f"{Decimal(v):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _hotel_lines():
    lines = [x for x in (settings.HOTEL_ADDRESS, settings.HOTEL_CITY) if x]
    contact = " · ".join(x for x in (settings.HOTEL_PHONE, settings.HOTEL_EMAIL) if x)
    return [", ".join(lines)] + ([contact] if contact else [])


def build_receipt_pdf(payment: Payment, *, compress: bool = True) -> bytes:
    d = receipt_data(payment)
    e = escape
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=13, textColor=INK)
    muted = ParagraphStyle("muted", parent=base, textColor=MUTED, fontSize=8.5)
    label = ParagraphStyle("label", parent=muted, fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=MUTED)
    h2 = ParagraphStyle("h2", parent=base, fontName="Times-Bold", fontSize=13, leading=16, textColor=INDIGO, spaceBefore=10, spaceAfter=4)
    right = ParagraphStyle("right", parent=base, alignment=TA_RIGHT)
    code_style = ParagraphStyle("code", parent=base, fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INDIGO)

    def kv(k, v, style=base):
        return [Paragraph(e(k).upper(), label), Paragraph(v, style)]

    story = []
    stamp = Table([[Paragraph("<b>LUNAS</b>", ParagraphStyle("st", parent=base, fontSize=14, leading=16, textColor=OK, alignment=1))]],
                  colWidths=[28 * mm])
    stamp.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.4, OK), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    top = Table([[[Paragraph("NO. RECEIPT", label), Paragraph(f"<b>{e(d['number'])}</b>", base),
                   Paragraph("DIBAYAR PADA", label), Paragraph(e(d["paid_at"]), base)], stamp]],
                colWidths=[None, 32 * mm])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [top, Spacer(1, 8)]

    story.append(Paragraph("Detail booking", h2))
    left = [Paragraph("KODE BOOKING", label), Paragraph(e(d["code"]), code_style), Spacer(1, 4),
            *kv("Nama tamu", e(d["guest_name"])), *kv("Email", e(d["guest_email"]))]
    if d["guest_phone"]:
        left += kv("Telepon", e(d["guest_phone"]))
    rightcol = [*kv("Check-in", f"<b>{e(d['check_in'])}</b><br/>mulai pukul {e(d['check_in_time'])}"),
                *kv("Check-out", f"<b>{e(d['check_out'])}</b><br/>sebelum pukul {e(d['check_out_time'])}"),
                *kv("Lama menginap", f"{d['nights']} malam · {d['guest_count']} tamu")]
    info = Table([[left, rightcol]], colWidths=[None, None])
    info.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), CREAM), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                              ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [info, Paragraph("Rincian kamar", h2)]

    head = ParagraphStyle("th", parent=base, fontName="Helvetica-Bold", fontSize=8, textColor=colors.white)
    rows = [[Paragraph("KAMAR", head), Paragraph("TAMU", head), Paragraph("MALAM", head), Paragraph("HARGA / MALAM", head), Paragraph("SUBTOTAL", head)]]
    for x in d["rooms"]:
        rows.append([Paragraph(f"Kamar {e(x['number'])} · {e(x['type'])}", base), Paragraph(str(x["guests"]), base), Paragraph(str(d["nights"]), base),
                     Paragraph(rupiah(x["price"]), right), Paragraph(rupiah(x["subtotal"]), right)])
    rooms_t = Table(rows, colWidths=[None, 16 * mm, 16 * mm, 34 * mm, 34 * mm], repeatRows=1)
    rooms_t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), INDIGO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story += [rooms_t, Spacer(1, 6)]

    tot = [["Subtotal kamar", rupiah(d["subtotal"])]]
    if Decimal(d["discount"]) > 0:
        tot.append([f"Diskon{' (' + d['promo'] + ')' if d['promo'] else ''}", "- " + rupiah(d["discount"])])
    tot += [[f"Pajak ({_pct(d['tax_rate'])}%)", rupiah(d["tax"])], [f"Biaya layanan ({_pct(d['service_rate'])}%)", rupiah(d["service"])]]
    trows = [[Paragraph(e(a), base), Paragraph(e(b), right)] for a, b in tot]
    big = ParagraphStyle("big", parent=base, fontName="Helvetica-Bold", fontSize=11, textColor=colors.white)
    trows.append([Paragraph("TOTAL DIBAYAR", big), Paragraph(rupiah(d["paid_amount"]), ParagraphStyle("bigr", parent=big, alignment=TA_RIGHT))])
    totals = Table(trows, colWidths=[55 * mm, 40 * mm], hAlign="RIGHT")
    totals.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -3), 0.4, LINE), ("BACKGROUND", (0, -1), (-1, -1), INDIGO),
                                ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story += [totals, Paragraph("Informasi pembayaran", h2)]

    pay = [[kv("Metode pembayaran", e(d["method"])), kv("Kode pembayaran", e(d["payment_code"]))]]
    if d["transaction_id"]:
        pay.append([kv("ID transaksi gateway", e(d["transaction_id"])), kv("Status", "<b>LUNAS</b>")])
    else:
        pay.append([kv("Status", "<b>LUNAS</b>"), ""])
    pt = Table(pay, colWidths=[None, None])
    pt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [pt, Spacer(1, 6)]
    note = Table([[Paragraph("Tunjukkan <b>kode booking</b> dan identitas asli (KTP/Paspor) saat check-in. "
                             "Pembatalan dan refund mengikuti kebijakan yang berlaku saat pemesanan dibuat.", muted)]], colWidths=[None])
    note.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, GOLD), ("BACKGROUND", (0, 0), (-1, -1), CREAM),
                              ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    story.append(note)

    hotel_lines = _hotel_lines()

    def page(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setFillColor(INDIGO)
        canvas.rect(0, h - 30 * mm, w, 30 * mm, stroke=0, fill=1)
        canvas.setFillColor(GOLD)
        canvas.rect(0, h - 30 * mm - 1.6 * mm, w, 1.6 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Times-Bold", 26)
        canvas.drawString(18 * mm, h - 17 * mm, settings.HOTEL_NAME)
        canvas.setFillColor(GOLD)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(18 * mm, h - 23 * mm, (settings.HOTEL_CITY or "").upper())
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawRightString(w - 18 * mm, h - 15 * mm, "BUKTI PEMBAYARAN")
        canvas.setFont("Helvetica", 8.5)
        canvas.drawRightString(w - 18 * mm, h - 20.5 * mm, "Payment Receipt")
        canvas.setStrokeColor(LINE)
        canvas.line(18 * mm, 24 * mm, w - 18 * mm, 24 * mm)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawString(18 * mm, 19.5 * mm, settings.HOTEL_NAME)
        canvas.setFont("Helvetica", 7.5)
        y = 15.5 * mm
        for line in hotel_lines:
            if line:
                canvas.drawString(18 * mm, y, line)
                y -= 3.6 * mm
        canvas.drawRightString(w - 18 * mm, 19.5 * mm, "Dokumen ini dibuat otomatis dan sah tanpa tanda tangan.")
        canvas.restoreState()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=40 * mm, bottomMargin=30 * mm,
                            title=f"Receipt {d['code']}", author=settings.HOTEL_NAME, subject="Bukti pembayaran", pageCompression=1 if compress else 0)
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()
