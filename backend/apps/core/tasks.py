from celery import shared_task
from django.core.mail import send_mail


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_email_task(self, subject, body, to_email):
    # Jangan log isi email (berisi link/token).
    send_mail(subject, body, None, [to_email], fail_silently=False)
