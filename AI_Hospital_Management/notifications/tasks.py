import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger("notifications")

try:
    from twilio.rest import Client as TwilioClient
    from twilio.base.exceptions import TwilioRestException
except ImportError:
    TwilioClient = None
    TwilioRestException = Exception


def _send_email(notification):
    if not notification.user.email:
        raise ValueError(f"User {notification.user_id} has no email on file")
    send_mail(
        subject=notification.subject or "AI Hospital Management notification",
        message=notification.message,
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@aihospital.local"),
        recipient_list=[notification.user.email],
        fail_silently=False,
    )


def _send_sms(notification):
    if TwilioClient is None:
        raise RuntimeError("twilio package not installed")
    account_sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
    auth_token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
    from_number = getattr(settings, "TWILIO_FROM_NUMBER", "")
    to_number = getattr(notification.user, "phone", "")

    if not (account_sid and auth_token and from_number):
        raise RuntimeError("Twilio is not configured (TWILIO_ACCOUNT_SID/AUTH_TOKEN/FROM_NUMBER)")
    if not to_number:
        raise ValueError(f"User {notification.user_id} has no phone number on file")

    client = TwilioClient(account_sid, auth_token)
    client.messages.create(body=notification.message, from_=from_number, to=to_number)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_appointment_reminder(self, notification_id):
    """Deliver a single Notification over its configured channel.

    IN_APP notifications need no external delivery - they're "sent" the
    moment they exist in the inbox, so we mark them sent immediately.
    EMAIL/SMS are dispatched through real providers and retried on
    transient failure via Celery's own retry mechanism.
    """
    try:
        notification = Notification.objects.select_related("user").get(id=notification_id)
    except Notification.DoesNotExist:
        logger.warning("send_appointment_reminder: notification %s no longer exists", notification_id)
        return

    try:
        if notification.channel == Notification.Channel.EMAIL:
            _send_email(notification)
        elif notification.channel == Notification.Channel.SMS:
            _send_sms(notification)
        # IN_APP: nothing to dispatch, just mark as sent below.
        notification.mark_sent()
        logger.info("Notification %s delivered via %s", notification_id, notification.channel)
    except Exception as exc:  # noqa: BLE001 - provider SDKs raise varied exception types
        logger.error("Notification %s failed via %s: %s", notification_id, notification.channel, exc)
        notification.mark_failed(str(exc))
        # Retry transient failures (network blips, provider 5xx) a few times before giving up.
        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            logger.error("Notification %s exhausted retries; leaving as FAILED", notification_id)


@shared_task
def send_bulk_notifications(notification_ids):
    """Fan out a batch of notifications (e.g. a daily appointment-reminder run)."""
    for notification_id in notification_ids:
        send_appointment_reminder.delay(notification_id)
