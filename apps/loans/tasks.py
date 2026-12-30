import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

try:
    from celery import shared_task
except ImportError:  # Fallback decorator when Celery is not installed on host

    def shared_task(func=None, **_kwargs):
        if func is not None:
            return func
        return lambda f: f


@shared_task(name="apps.loans.tasks.send_loan_status_notification")
def send_loan_status_notification(
    loan_id: int,
    new_status: str,
    username: str,
    email: str,
    item_name: str,
    quantity: int,
    return_date: str,
) -> str:
    """Send asynchronous notification log/email when a loan is approved or rejected."""
    subject = f"[Lab UDINUS] Status Peminjaman #{loan_id}: {new_status.upper()}"
    if new_status == "approved":
        message = (
            f"Halo {username},\n\n"
            f"Pengajuan peminjaman #{loan_id} untuk {quantity}x {item_name} telah DISETUJUI.\n"
            f"Harap kembalikan barang paling lambat pada tanggal {return_date}.\n"
        )
    else:
        message = (
            f"Halo {username},\n\n"
            f"Mohon maaf, pengajuan peminjaman #{loan_id} untuk {quantity}x {item_name} DITOLAK.\n"
        )

    logger.info("Sending loan notification: loan_id=%s status=%s to=%s", loan_id, new_status, email)
    send_mail(
        subject=subject,
        message=message,
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@lab.dinus.ac.id"),
        recipient_list=[email],
        fail_silently=True,
    )
    return f"Notification processed for loan #{loan_id} ({new_status})"


def enqueue_loan_notification(loan) -> None:
    """Dispatch Celery task asynchronously if broker is configured, else run safely."""
    kwargs = {
        "loan_id": loan.id,
        "new_status": loan.status,
        "username": loan.user.username,
        "email": loan.user.email,
        "item_name": loan.item.name,
        "quantity": loan.quantity,
        "return_date": loan.return_date.isoformat(),
    }
    if hasattr(send_loan_status_notification, "delay") and getattr(settings, "CELERY_BROKER_URL", ""):
        try:
            send_loan_status_notification.delay(**kwargs)
            return
        except Exception as exc:  # Avoid failing API request if broker is temporarily unavailable
            logger.warning("Celery dispatch failed, running synchronously: %s", exc)
    send_loan_status_notification(**kwargs)
