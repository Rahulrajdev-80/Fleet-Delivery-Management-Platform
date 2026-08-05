import math
from typing import Optional

GEOFENCE_RADIUS_METERS = 200


def haversine_km(lat1: Optional[float], lng1: Optional[float], lat2: Optional[float], lng2: Optional[float]) -> Optional[float]:
    if None in (lat1, lng1, lat2, lng2):
        return None
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def estimate_delivery_minutes(distance_km: Optional[float], avg_speed_kmh: float = 30.0) -> Optional[float]:
    if distance_km is None:
        return None
    return round((distance_km / avg_speed_kmh) * 60, 1)


def check_geofence(current_lat: float, current_lng: float, target_lat: Optional[float], target_lng: Optional[float]) -> bool:
    """Returns True if current position is within GEOFENCE_RADIUS_METERS of the target point."""
    distance_km = haversine_km(current_lat, current_lng, target_lat, target_lng)
    if distance_km is None:
        return False
    return (distance_km * 1000) <= GEOFENCE_RADIUS_METERS