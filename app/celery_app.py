from celery import Celery

from app.config import settings

celery_app = Celery(
    "fleet_delivery",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.services.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

celery_app.conf.beat_schedule = {
    "check-delayed-deliveries-every-5-minutes": {
        "task": "app.services.tasks.check_delayed_deliveries",
        "schedule": 300.0,
    },
}
