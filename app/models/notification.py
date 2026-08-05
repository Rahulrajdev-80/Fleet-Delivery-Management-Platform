import enum
import uuid

from sqlalchemy import Column, String, Enum, ForeignKey, DateTime, Boolean, func
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class NotificationType(str, enum.Enum):
    DELIVERY_ASSIGNED = "delivery_assigned"
    TRIP_STARTED = "trip_started"
    DELIVERY_DELAYED = "delivery_delayed"
    DELIVERY_COMPLETED = "delivery_completed"
    DELIVERY_CANCELLED = "delivery_cancelled"
    ARRIVED_AT_PICKUP = "arrived_at_pickup"
    ARRIVED_AT_DELIVERY = "arrived_at_delivery"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    delivery_id = Column(UUID(as_uuid=True), ForeignKey("deliveries.id"), nullable=False)
    notification_type = Column(Enum(NotificationType), nullable=False)
    message = Column(String(500), nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())