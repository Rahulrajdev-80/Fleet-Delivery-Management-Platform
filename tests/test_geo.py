from app.services.geo import check_geofence


def test_geofence_triggers_when_within_radius():
    # Same point, distance = 0, well within 200m radius
    assert check_geofence(13.05, 80.25, 13.05, 80.25) is True


def test_geofence_does_not_trigger_when_far():
    # ~6km apart, well outside 200m radius
    assert check_geofence(13.0827, 80.2707, 13.0850, 80.2101) is False


def test_geofence_false_when_target_missing():
    assert check_geofence(13.05, 80.25, None, None) is False