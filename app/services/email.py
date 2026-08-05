import smtplib
from email.mime.text import MIMEText

from app.config import settings

SUBJECT_MAP = {
    "delivery_assigned": "Your delivery has been assigned",
    "trip_started": "Your driver is on the way",
    "delivery_delayed": "Update on your delivery",
    "delivery_completed": "Your delivery has been completed",
    "delivery_cancelled": "Your delivery has been cancelled",
    "arrived_at_pickup": "Driver arrived at pickup location",
    "arrived_at_delivery": "Driver has arrived",
}


def send_email(to_email: str, notification_type: str, message: str) -> bool:
    """
    Sends a real email via SMTP if credentials are configured in the environment
    (SMTP_HOST, SMTP_USER, SMTP_PASSWORD). If not configured, logs the email
    content instead of sending, so the notification pipeline still works end-to-end
    in local development without requiring live SMTP credentials.

    Returns True if an email was actually sent, False if simulated/skipped.
    """
    if not to_email:
        print(f"[EMAIL-SKIPPED] No customer_email set for this delivery: {message}")
        return False

    if not settings.smtp_host or not settings.smtp_user or not settings.smtp_password:
        print(f"[EMAIL-SIMULATED] To: {to_email} | Subject: {SUBJECT_MAP.get(notification_type, 'Delivery update')} | Body: {message}")
        return False

    try:
        msg = MIMEText(message)
        msg["Subject"] = SUBJECT_MAP.get(notification_type, "Delivery update")
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())

        print(f"[EMAIL-SENT] To: {to_email} | {notification_type}")
        return True
    except Exception as exc:
        print(f"[EMAIL-FAILED] To: {to_email} | {notification_type} | Error: {exc}")
        return False