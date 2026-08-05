import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles, get_current_user
from app.database import get_db
from app.models.user import UserRole, User
from app.models.delivery import Delivery, DeliveryStatus, DeliveryPriority
from app.models.assignment import Assignment, DeliveryStatusHistory
from app.models.driver import Driver, DriverAvailability
from app.models.vehicle import Vehicle, VehicleStatus
from app.schemas.delivery import (
    DeliveryCreate, DeliveryUpdate, DeliveryOut, AssignmentCreate, AssignmentOut,
)
from app.services.delivery_status import validate_transition
from app.services.geo import haversine_km, estimate_delivery_minutes
from app.services.notifications import queue_notification

router = APIRouter(prefix="/deliveries", tags=["Deliveries"])


@router.post("", response_model=DeliveryOut, status_code=status.HTTP_201_CREATED)
def create_delivery(
    payload: DeliveryCreate,
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
):
    existing = db.query(Delivery).filter(Delivery.order_number == payload.order_number).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order number already exists")

    delivery = Delivery(**payload.model_dump())
    db.add(delivery)
    db.flush()
    db.add(DeliveryStatusHistory(delivery_id=delivery.id, status=DeliveryStatus.PENDING.value))
    db.commit()
    db.refresh(delivery)
    return delivery


@router.get("", response_model=List[DeliveryOut])
def list_deliveries(
    order_number: Optional[str] = None,
    driver_id: Optional[uuid.UUID] = None,
    vehicle_id: Optional[uuid.UUID] = None,
    delivery_status: Optional[DeliveryStatus] = None,
    priority: Optional[DeliveryPriority] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Delivery)

    if order_number:
        query = query.filter(Delivery.order_number.ilike(f"%{order_number}%"))
    if delivery_status:
        query = query.filter(Delivery.status == delivery_status)
    if priority:
        query = query.filter(Delivery.priority == priority)
    if date_from:
        query = query.filter(Delivery.scheduled_time >= date_from)
    if date_to:
        query = query.filter(Delivery.scheduled_time <= date_to)
    if driver_id or vehicle_id:
        query = query.join(Assignment, Assignment.delivery_id == Delivery.id)
        if driver_id:
            query = query.filter(Assignment.driver_id == driver_id)
        if vehicle_id:
            query = query.filter(Assignment.vehicle_id == vehicle_id)

    # Drivers only see their own assigned deliveries
    if current_user.role == UserRole.DRIVER:
        driver_record = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver_record:
            return []
        query = query.join(Assignment, Assignment.delivery_id == Delivery.id).filter(
            Assignment.driver_id == driver_record.id
        )

    return query.order_by(Delivery.created_at.desc()).all()


@router.get("/optimize-route", response_model=dict)
def optimize_route_for_driver(
    driver_id: uuid.UUID,
    start_lat: float,
    start_lng: float,
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
):
    """
    Suggests an efficient visiting order for a driver's currently-assigned,
    not-yet-delivered deliveries using a nearest-neighbor route heuristic
    starting from (start_lat, start_lng) — e.g. the driver's current position
    or depot location.
    """
    from app.services.route_optimization import optimize_route

    assignments = db.query(Assignment).filter(Assignment.driver_id == driver_id).all()
    delivery_ids = [a.delivery_id for a in assignments]
    if not delivery_ids:
        return {"driver_id": str(driver_id), "route": [], "total_distance_km": 0}

    deliveries = db.query(Delivery).filter(
        Delivery.id.in_(delivery_ids),
        Delivery.status.in_([DeliveryStatus.ASSIGNED, DeliveryStatus.PICKED_UP, DeliveryStatus.IN_TRANSIT]),
    ).all()

    ordered, total_distance_km = optimize_route(start_lat, start_lng, deliveries)

    return {
        "driver_id": str(driver_id),
        "total_distance_km": total_distance_km,
        "route": [
            {
                "stop_number": i + 1,
                "delivery_id": str(d.id),
                "order_number": d.order_number,
                "pickup_address": d.pickup_address,
                "pickup_lat": d.pickup_lat,
                "pickup_lng": d.pickup_lng,
            }
            for i, d in enumerate(ordered)
        ],
    }


@router.get("/{delivery_id}", response_model=DeliveryOut)
def get_delivery(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found")
    return delivery


@router.put("/{delivery_id}", response_model=DeliveryOut)
def update_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryUpdate,
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
):
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found")

    update_data = payload.model_dump(exclude_unset=True)
    new_status = update_data.pop("status", None)

    for field, value in update_data.items():
        setattr(delivery, field, value)

    if new_status and new_status != delivery.status:
        validate_transition(delivery.status, new_status)
        delivery.status = new_status
        db.add(DeliveryStatusHistory(delivery_id=delivery.id, status=new_status.value))
        queue_notification(delivery, new_status)

    db.commit()
    db.refresh(delivery)
    return delivery


@router.delete("/{delivery_id}", response_model=DeliveryOut)
def cancel_delivery(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
):
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found")

    validate_transition(delivery.status, DeliveryStatus.CANCELLED)
    delivery.status = DeliveryStatus.CANCELLED
    db.add(DeliveryStatusHistory(delivery_id=delivery.id, status=DeliveryStatus.CANCELLED.value))
    queue_notification(delivery, DeliveryStatus.CANCELLED)
    db.commit()
    db.refresh(delivery)
    return delivery


@router.post("/{delivery_id}/assign", response_model=AssignmentOut)
def assign_delivery(
    delivery_id: uuid.UUID,
    payload: AssignmentCreate,
    db: Session = Depends(get_db),
    _=Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
):
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found")

    driver = db.query(Driver).filter(Driver.id == payload.driver_id).first()
    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")
    if driver.availability_status not in (DriverAvailability.AVAILABLE,):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Driver is not available")

    vehicle = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
    if vehicle.status != VehicleStatus.AVAILABLE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Vehicle is not available")

    distance = haversine_km(delivery.pickup_lat, delivery.pickup_lng, delivery.delivery_lat, delivery.delivery_lng)
    eta_minutes = estimate_delivery_minutes(distance)

    existing_assignment = db.query(Assignment).filter(Assignment.delivery_id == delivery_id).first()
    if existing_assignment:
        prev_driver = db.query(Driver).filter(Driver.id == existing_assignment.driver_id).first()
        prev_vehicle = db.query(Vehicle).filter(Vehicle.id == existing_assignment.vehicle_id).first()
        if prev_driver:
            prev_driver.availability_status = DriverAvailability.AVAILABLE
        if prev_vehicle:
            prev_vehicle.status = VehicleStatus.AVAILABLE
        db.delete(existing_assignment)
        db.flush()

    assignment = Assignment(
        delivery_id=delivery_id,
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        estimated_distance_km=distance,
        estimated_delivery_time_minutes=eta_minutes,
    )
    db.add(assignment)

    driver.availability_status = DriverAvailability.ON_TRIP
    vehicle.status = VehicleStatus.IN_USE

    validate_transition(delivery.status, DeliveryStatus.ASSIGNED)
    delivery.status = DeliveryStatus.ASSIGNED
    db.add(DeliveryStatusHistory(delivery_id=delivery.id, status=DeliveryStatus.ASSIGNED.value))
    queue_notification(delivery, DeliveryStatus.ASSIGNED)

    db.commit()
    db.refresh(assignment)
    return assignment