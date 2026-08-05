import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.driver import DriverAvailability


class DriverCreate(BaseModel):
    driver_name: str = Field(..., max_length=150)
    license_number: str = Field(..., max_length=50)
    phone_number: str = Field(..., max_length=20)
    vehicle_id: Optional[uuid.UUID] = None


class DriverUpdate(BaseModel):
    driver_name: Optional[str] = None
    phone_number: Optional[str] = None
    vehicle_id: Optional[uuid.UUID] = None
    availability_status: Optional[DriverAvailability] = None


class DriverOut(BaseModel):
    id: uuid.UUID
    driver_name: str
    license_number: str
    phone_number: str
    vehicle_id: Optional[uuid.UUID]
    availability_status: DriverAvailability
    created_at: datetime

    class Config:
        from_attributes = True
