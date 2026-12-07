# notifications/services.py
import logging

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Handles dispatching operational and clinical alerts to hospital staff.
    """

    @staticmethod
    def send_alert(recipient_role: str, subject: str, message: str):
        """
        Dispatches an alert to relevant hospital personnel.
        """
        # In a production environment, this would integrate with Django's send_mail,
        # Twilio SMS API, or Firebase push notifications.
        logger.info(f"ALERT DISPATCHED [{recipient_role.upper()}] - {subject}: {message}")

        # Simulated successful transmission
        return {
            "status": "sent",
            "recipient_role": recipient_role,
            "subject": subject
        }