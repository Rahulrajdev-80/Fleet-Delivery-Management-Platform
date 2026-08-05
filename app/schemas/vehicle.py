import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.vehicle import VehicleType, FuelType, VehicleStatus


class VehicleCreate(BaseModel):
    vehicle_number: str = Field(..., max_length=50)
    vehicle_type: VehicleType
    capacity_kg: int = Field(..., gt=0)
    fuel_type: FuelType
    status: VehicleStatus = VehicleStatus.AVAILABLE


class VehicleUpdate(BaseModel):
    vehicle_type: Optional[VehicleType] = None
    capacity_kg: Optional[int] = Field(None, gt=0)
    fuel_type: Optional[FuelType] = None
    status: Optional[VehicleStatus] = None


class VehicleOut(BaseModel):
    id: uuid.UUID
    vehicle_number: str
    vehicle_type: VehicleType
    capacity_kg: int
    fuel_type: FuelType
    status: VehicleStatus
    created_at: datetime

    class Config:
        from_attributes = True
