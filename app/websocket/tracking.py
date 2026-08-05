import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session

from app.core.deps import require_roles, get_current_user
from app.core.security import decode_token
from app.core.redis_client import redis_client
from app.database import get_db
from app.models.user import UserRole, User
from app.models.driver import Driver
from app.models.delivery import Delivery, DeliveryStatus
from app.models.assignment import LocationPing, Assignment
from app.schemas.delivery import LocationUpdate, LocationOut
from app.services.geo import check_geofence
from app.services.tasks import send_notification
from app.websocket.manager import manager

router = APIRouter(tags=["Tracking"])


@router.post("/tracking/location", response_model=LocationOut, status_code=status.HTTP_201_CREATED)
async def post_location(
    payload: LocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.DRIVER)),
):
    driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver profile not found for this user")

    assignment = db.query(Assignment).filter(
        Assignment.delivery_id == payload.delivery_id, Assignment.driver_id == driver.id
    ).first()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not assigned to this delivery")

    ping = LocationPing(
        delivery_id=payload.delivery_id,
        driver_id=driver.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
    )
    db.add(ping)
    db.commit()
    db.refresh(ping)

    # Cache latest location in Redis for fast reads
    try:
        redis_client.hset(
            f"driver:{driver.id}:location",
            mapping={"lat": payload.latitude, "lng": payload.longitude, "speed": payload.speed_kmh or 0},
        )
    except Exception:
        pass

    # --- Geo-fencing: auto-detect arrival at pickup or delivery point ---
    geofence_event = None
    delivery = db.query(Delivery).filter(Delivery.id == payload.delivery_id).first()
    if delivery:
        if delivery.status == DeliveryStatus.ASSIGNED and check_geofence(
            payload.latitude, payload.longitude, delivery.pickup_lat, delivery.pickup_lng
        ):
            geofence_event = "arrived_at_pickup"
            try:
                send_notification.delay(
                    str(delivery.id), "arrived_at_pickup",
                    f"Driver has arrived at the pickup location for {delivery.order_number}.",
                )
            except Exception:
                pass
        elif delivery.status == DeliveryStatus.IN_TRANSIT and check_geofence(
            payload.latitude, payload.longitude, delivery.delivery_lat, delivery.delivery_lng
        ):
            geofence_event = "arrived_at_delivery"
            try:
                send_notification.delay(
                    str(delivery.id), "arrived_at_delivery",
                    f"Driver has arrived at the delivery location for {delivery.order_number}.",
                )
            except Exception:
                pass

    await manager.broadcast(payload.delivery_id, {
        "delivery_id": str(payload.delivery_id),
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "speed_kmh": payload.speed_kmh,
        "recorded_at": ping.recorded_at.isoformat(),
        "geofence_event": geofence_event,
    })

    return ping


@router.get("/tracking/{delivery_id}", response_model=List[LocationOut])
def get_tracking_history(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    pings = db.query(LocationPing).filter(LocationPing.delivery_id == delivery_id).order_by(
        LocationPing.recorded_at.asc()
    ).all()
    return pings


@router.websocket("/ws/tracking/{delivery_id}")
async def websocket_tracking(websocket: WebSocket, delivery_id: uuid.UUID, token: str = Query(...)):
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        await websocket.close(code=4401)
        return

    await manager.connect(delivery_id, websocket)
    try:
        while True:
            # Dispatchers just listen; drivers could also push via this socket if desired.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(delivery_id, websocket)