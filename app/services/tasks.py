import uuid
from datetime import datetime, timezone

from app.celery_app import celery_app


@celery_app.task(name="app.services.tasks.send_notification")
def send_notification(delivery_id: str, notification_type: str, message: str):
    """Persists a notification row and sends a real email if SMTP is configured
    (falls back to a simulated/logged email otherwise, so this works end-to-end
    in local development). Kept synchronous DB access inside the task process to
    avoid sharing a SQLAlchemy session across the web process and worker process."""
    from app.database import SessionLocal
    from app.models.notification import Notification, NotificationType
    from app.models.delivery import Delivery
    from app.services.email import send_email

    db = SessionLocal()
    try:
        notification = Notification(
            delivery_id=uuid.UUID(delivery_id),
            notification_type=NotificationType(notification_type),
            message=message,
        )
        db.add(notification)
        db.commit()
        print(f"[NOTIFY] {notification_type} -> delivery {delivery_id}: {message}")

        delivery = db.query(Delivery).filter(Delivery.id == uuid.UUID(delivery_id)).first()
        if delivery:
            send_email(delivery.customer_email, notification_type, message)
    finally:
        db.close()


@celery_app.task(name="app.services.tasks.check_delayed_deliveries")
def check_delayed_deliveries():
    """Beat task: flags deliveries still not delivered past their scheduled_time."""
    from app.database import SessionLocal
    from app.models.delivery import Delivery, DeliveryStatus

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        overdue = db.query(Delivery).filter(
            Delivery.scheduled_time < now,
            Delivery.status.notin_([DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED]),
        ).all()
        for delivery in overdue:
            send_notification.delay(
                str(delivery.id),
                "delivery_delayed",
                f"Delivery {delivery.order_number} is past its scheduled time.",
            )
        return len(overdue)
    finally:
        db.close()