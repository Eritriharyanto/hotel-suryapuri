from apps.accounts.models import Role, User

from .channels import CHANNELS, Message


def notify(user, type, title, body, data=None, *, channels=("inapp",)):
    """Kirim notifikasi lewat kanal terpilih. Dipanggil di dalam transaksi bisnis yang sama,
    sehingga notifikasi ada jika dan hanya jika perubahan datanya ter-commit."""
    msg = Message(user=user, type=type, title=title, body=body, data=data or {})
    for name in channels:
        CHANNELS[name].send(msg)


def notify_admins(type, title, body, data=None):
    for admin in User.objects.filter(role=Role.ADMIN, is_active=True):
        notify(admin, type, title, body, data, channels=("inapp",))
