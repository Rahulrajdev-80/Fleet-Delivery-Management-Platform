from app.models.delivery import Delivery, DeliveryStatus

STATUS_TO_NOTIFICATION = {
    DeliveryStatus.ASSIGNED: "delivery_assigned",
    DeliveryStatus.PICKED_UP: "trip_started",
    DeliveryStatus.DELIVERED: "delivery_completed",
    DeliveryStatus.CANCELLED: "delivery_cancelled",
}

STATUS_TO_MESSAGE = {
    DeliveryStatus.ASSIGNED: "Your delivery has been assigned to a driver.",
    DeliveryStatus.PICKED_UP: "Your driver has started the trip.",
    DeliveryStatus.DELIVERED: "Your delivery has been completed.",
    DeliveryStatus.CANCELLED: "Your delivery has been cancelled.",
}


def queue_notification(delivery: Delivery, new_status: DeliveryStatus) -> None:
    notification_type = STATUS_TO_NOTIFICATION.get(new_status)
    if not notification_type:
        return
    message = STATUS_TO_MESSAGE[new_status]

    try:
        from app.services.tasks import send_notification
        send_notification.delay(str(delivery.id), notification_type, message)
    except Exception:
        # If Redis/Celery isn't running (e.g. during early dev), don't block the request.
        print(f"[NOTIFY-SKIPPED] Celery unavailable: {notification_type} for delivery {delivery.id}")
