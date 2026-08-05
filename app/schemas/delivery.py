import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.delivery import DeliveryPriority, DeliveryStatus


class DeliveryCreate(BaseModel):
    order_number: str = Field(..., max_length=50)
    customer_name: str = Field(..., max_length=150)
    customer_email: Optional[str] = Field(None, max_length=150)
    pickup_address: str
    pickup_lat: Optional[float] = None
    pickup_lng: Optional[float] = None
    delivery_address: str
    delivery_lat: Optional[float] = None
    delivery_lng: Optional[float] = None
    package_weight_kg: float = Field(..., gt=0)
    priority: DeliveryPriority = DeliveryPriority.MEDIUM
    scheduled_time: datetime


class DeliveryUpdate(BaseModel):
    customer_name: Optional[str] = None
    pickup_address: Optional[str] = None
    delivery_address: Optional[str] = None
    package_weight_kg: Optional[float] = Field(None, gt=0)
    priority: Optional[DeliveryPriority] = None
    scheduled_time: Optional[datetime] = None
    status: Optional[DeliveryStatus] = None


class DeliveryOut(BaseModel):
    id: uuid.UUID
    order_number: str
    customer_name: str
    customer_email: Optional[str] = None
    pickup_address: str
    delivery_address: str
    package_weight_kg: float
    priority: DeliveryPriority
    scheduled_time: datetime
    status: DeliveryStatus
    created_at: datetime

    class Config:
        from_attributes = True


class AssignmentCreate(BaseModel):
    driver_id: uuid.UUID
    vehicle_id: uuid.UUID


class AssignmentOut(BaseModel):
    id: uuid.UUID
    delivery_id: uuid.UUID
    driver_id: uuid.UUID
    vehicle_id: uuid.UUID
    assigned_at: datetime
    estimated_distance_km: Optional[float]
    estimated_delivery_time_minutes: Optional[float]

    class Config:
        from_attributes = True


class LocationUpdate(BaseModel):
    delivery_id: uuid.UUID
    latitude: float
    longitude: float
    speed_kmh: Optional[float] = None


class LocationOut(BaseModel):
    id: uuid.UUID
    delivery_id: uuid.UUID
    driver_id: uuid.UUID
    latitude: float
    longitude: float
    speed_kmh: Optional[float]
    recorded_at: datetime

    class Config:
        from_attributes = True