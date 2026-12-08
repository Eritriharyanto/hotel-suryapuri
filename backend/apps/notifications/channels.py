"""Abstraksi kanal notifikasi. Tambah kanal baru dengan mengimplementasikan `send` dan mendaftarkannya di CHANNELS."""
from dataclasses import dataclass, field

from apps.core.emailing import queue_email

from .models import Notification


@dataclass(frozen=True)
class Message:
    user: object
    type: str
    title: str
    body: str
    data: dict = field(default_factory=dict)


class InAppChannel:
    name = "inapp"

    def send(self, msg: Message) -> None:
        Notification.objects.create(user=msg.user, type=msg.type, title=msg.title, message=msg.body, data=msg.data)


class EmailChannel:
    name = "email"

    def send(self, msg: Message) -> None:
        if msg.user.email:
            queue_email(msg.title, msg.body, msg.user.email)  # terkirim setelah transaksi commit


class WhatsAppChannel:
    """Belum diimplementasikan (sengaja). Pasang penyedia (mis. API resmi WhatsApp Business) di sini nanti,
    lalu daftarkan di CHANNELS agar bisa dipakai tanpa mengubah kode pemanggil."""

    name = "whatsapp"

    def send(self, msg: Message) -> None:  # pragma: no cover
        raise NotImplementedError("Kanal WhatsApp belum diaktifkan.")


CHANNELS = {c.name: c for c in (InAppChannel(), EmailChannel())}
