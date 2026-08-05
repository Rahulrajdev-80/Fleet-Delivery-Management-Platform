import json

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.core.redis_client import redis_client
from app.database import get_db
from app.models.user import UserRole
from app.models.delivery import Delivery, DeliveryStatus
from app.models.driver import Driver, DriverAvailability
from app.models.vehicle import Vehicle, VehicleStatus
from app.models.assignment import Assignment, DeliveryStatusHistory

router = APIRouter(prefix="/analytics", tags=["Analytics"])

CACHE_TTL_SECONDS = 60


@router.get("/dashboard")
def dashboard(
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN)),
):
    cache_key = "analytics:dashboard"
    try:
        cached = redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    status_counts = dict(
        db.query(Delivery.status, func.count(Delivery.id)).group_by(Delivery.status).all()
    )

    total = sum(status_counts.values())
    active_statuses = {DeliveryStatus.ASSIGNED, DeliveryStatus.PICKED_UP, DeliveryStatus.IN_TRANSIT}
    active = sum(v for k, v in status_counts.items() if k in active_statuses)

    active_drivers = db.query(func.count(Driver.id)).filter(
        Driver.availability_status.in_([DriverAvailability.AVAILABLE, DriverAvailability.ON_TRIP])
    ).scalar()

    total_vehicles = db.query(func.count(Vehicle.id)).scalar() or 0
    in_use_vehicles = db.query(func.count(Vehicle.id)).filter(Vehicle.status == VehicleStatus.IN_USE).scalar() or 0
    vehicle_utilization = round((in_use_vehicles / total_vehicles) * 100, 1) if total_vehicles else 0.0

    delivered_count = status_counts.get(DeliveryStatus.DELIVERED, 0)
    cancelled_count = status_counts.get(DeliveryStatus.CANCELLED, 0)
    success_rate = round((delivered_count / total) * 100, 1) if total else 0.0

    avg_delivery_minutes = _average_delivery_time(db)

    result = {
        "total_deliveries": total,
        "pending_deliveries": status_counts.get(DeliveryStatus.PENDING, 0),
        "active_deliveries": active,
        "completed_deliveries": delivered_count,
        "cancelled_deliveries": cancelled_count,
        "active_drivers": active_drivers or 0,
        "vehicle_utilization_percent": vehicle_utilization,
        "average_delivery_time_minutes": avg_delivery_minutes,
        "delivery_success_rate_percent": success_rate,
    }

    try:
        redis_client.setex(cache_key, CACHE_TTL_SECONDS, json.dumps(result))
    except Exception:
        pass

    return result


def _average_delivery_time(db: Session):
    """Average minutes between 'assigned' and 'delivered' status history entries."""
    rows = db.query(
        DeliveryStatusHistory.delivery_id, DeliveryStatusHistory.status, DeliveryStatusHistory.changed_at
    ).filter(
        DeliveryStatusHistory.status.in_([DeliveryStatus.ASSIGNED.value, DeliveryStatus.DELIVERED.value])
    ).order_by(DeliveryStatusHistory.delivery_id, DeliveryStatusHistory.changed_at).all()

    starts = {}
    durations = []
    for delivery_id, status_value, changed_at in rows:
        if status_value == DeliveryStatus.ASSIGNED.value:
            starts[delivery_id] = changed_at
        elif status_value == DeliveryStatus.DELIVERED.value and delivery_id in starts:
            delta = (changed_at - starts[delivery_id]).total_seconds() / 60
            durations.append(delta)

    if not durations:
        return 0.0
    return round(sum(durations) / len(durations), 1)


@router.get("/drivers")
def driver_analytics(
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN)),
):
    rows = db.query(
        Driver.id, Driver.driver_name, func.count(Assignment.id).label("total_deliveries")
    ).outerjoin(Assignment, Assignment.driver_id == Driver.id).group_by(Driver.id, Driver.driver_name).order_by(
        func.count(Assignment.id).desc()
    ).all()

    return [
        {"driver_id": str(r.id), "driver_name": r.driver_name, "total_deliveries": r.total_deliveries}
        for r in rows
    ]


@router.get("/deliveries")
def delivery_analytics(
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN)),
):
    by_priority = dict(
        db.query(Delivery.priority, func.count(Delivery.id)).group_by(Delivery.priority).all()
    )
    by_status = dict(
        db.query(Delivery.status, func.count(Delivery.id)).group_by(Delivery.status).all()
    )
    return {
        "by_priority": {k.value: v for k, v in by_priority.items()},
        "by_status": {k.value: v for k, v in by_status.items()},
    }
