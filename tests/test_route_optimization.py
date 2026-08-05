from types import SimpleNamespace

from app.services.route_optimization import optimize_route


def make_delivery(order_number, lat, lng):
    return SimpleNamespace(id=order_number, order_number=order_number, pickup_lat=lat, pickup_lng=lng)


def test_optimize_route_visits_nearest_first():
    # Start at (0,0). Deliveries at increasing distance should be visited nearest-first.
    far = make_delivery("FAR", 10.0, 10.0)
    near = make_delivery("NEAR", 0.01, 0.01)
    mid = make_delivery("MID", 1.0, 1.0)

    ordered, total_km = optimize_route(0.0, 0.0, [far, near, mid])

    assert [d.order_number for d in ordered] == ["NEAR", "MID", "FAR"]
    assert total_km > 0


def test_optimize_route_empty_list():
    ordered, total_km = optimize_route(0.0, 0.0, [])
    assert ordered == []
    assert total_km == 0


def test_optimize_route_skips_deliveries_without_coordinates():
    valid = make_delivery("VALID", 1.0, 1.0)
    invalid = make_delivery("INVALID", None, None)

    ordered, _ = optimize_route(0.0, 0.0, [valid, invalid])

    assert len(ordered) == 1
    assert ordered[0].order_number == "VALID"