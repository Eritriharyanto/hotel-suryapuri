from django.db import transaction

from .tasks import send_email_task


def queue_email(subject: str, body: str, to_email: str) -> None:
    """Kirim email lewat Celery setelah transaksi commit (tidak terkirim bila rollback)."""
    transaction.on_commit(lambda: send_email_task.delay(subject, body, to_email))
