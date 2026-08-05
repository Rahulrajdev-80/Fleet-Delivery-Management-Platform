"""Run with: python seed.py
Creates one admin, one dispatcher, one driver user, a vehicle, a driver record, and a sample delivery.
"""
import datetime
import uuid

from app.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle, VehicleType, FuelType, VehicleStatus
from app.models.driver import Driver, DriverAvailability
from app.models.delivery import Delivery, DeliveryPriority, DeliveryStatus


def seed():
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "admin@fleet.com").first():
            print("Seed data already exists, skipping.")
            return

        admin = User(full_name="Admin User", email="admin@fleet.com",
                     hashed_password=hash_password("Admin@123"), role=UserRole.ADMIN)
        dispatcher = User(full_name="Dispatch User", email="dispatcher@fleet.com",
                           hashed_password=hash_password("Dispatch@123"), role=UserRole.DISPATCHER)
        driver_user = User(full_name="Driver User", email="driver@fleet.com",
                            hashed_password=hash_password("Driver@123"), role=UserRole.DRIVER)
        db.add_all([admin, dispatcher, driver_user])
        db.flush()

        vehicle = Vehicle(vehicle_number="TN-01-AB-1234", vehicle_type=VehicleType.VAN,
                           capacity_kg=500, fuel_type=FuelType.DIESEL, status=VehicleStatus.AVAILABLE)
        db.add(vehicle)
        db.flush()

        driver = Driver(user_id=driver_user.id, driver_name="Driver User", license_number="DL123456",
                         phone_number="9876543210", vehicle_id=vehicle.id,
                         availability_status=DriverAvailability.AVAILABLE)
        db.add(driver)

        delivery = Delivery(
            order_number="ORD-1001",
            customer_name="Sample Customer",
            pickup_address="123 Warehouse Rd, Chennai",
            pickup_lat=13.0827, pickup_lng=80.2707,
            delivery_address="45 Anna Nagar, Chennai",
            delivery_lat=13.0850, delivery_lng=80.2101,
            package_weight_kg=12.5,
            priority=DeliveryPriority.HIGH,
            scheduled_time=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=3),
            status=DeliveryStatus.PENDING,
        )
        db.add(delivery)

        db.commit()
        print("Seed data created:")
        print("  admin@fleet.com / Admin@123")
        print("  dispatcher@fleet.com / Dispatch@123")
        print("  driver@fleet.com / Driver@123")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
