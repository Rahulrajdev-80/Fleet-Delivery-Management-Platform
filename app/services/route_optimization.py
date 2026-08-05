from typing import List, Optional, Tuple

from app.models.delivery import Delivery
from app.services.geo import haversine_km


def optimize_route(
    start_lat: float,
    start_lng: float,
    deliveries: List[Delivery],
) -> Tuple[List[Delivery], float]:
    """
    Orders a list of deliveries into a route starting from (start_lat, start_lng)
    using a nearest-neighbor heuristic over each delivery's pickup location.

    This is a greedy approximation, not a guaranteed-optimal TSP solution — at each
    step it picks the nearest remaining unvisited delivery. Good enough for small
    daily route lists (a handful to a few dozen stops) without needing an external
    routing/optimization service.

    Returns (ordered_deliveries, total_distance_km).
    """
    remaining = [d for d in deliveries if d.pickup_lat is not None and d.pickup_lng is not None]
    ordered: List[Delivery] = []
    total_distance = 0.0
    current_lat, current_lng = start_lat, start_lng

    while remaining:
        nearest_idx = 0
        nearest_dist = None
        for i, d in enumerate(remaining):
            dist = haversine_km(current_lat, current_lng, d.pickup_lat, d.pickup_lng)
            if dist is not None and (nearest_dist is None or dist < nearest_dist):
                nearest_dist = dist
                nearest_idx = i

        chosen = remaining.pop(nearest_idx)
        ordered.append(chosen)
        total_distance += nearest_dist or 0
        current_lat, current_lng = chosen.pickup_lat, chosen.pickup_lng

    return ordered, round(total_distance, 2)