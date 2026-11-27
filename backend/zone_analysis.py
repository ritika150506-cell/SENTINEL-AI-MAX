
import time

monitoring_zones = []
zone_history = {}

DEFAULT_DWELL_TIME = 3
ALERT_COOLDOWN = 30


def set_monitoring_zones(zones):
    global monitoring_zones

    validated_zones = []

    for zone in zones:
        points = zone.get("points", [])

        if len(points) < 3:
            continue

        valid_points = []

        for point in points:
            if len(point) != 2:
                continue

            x, y = point

            if not (0 <= x <= 1 and 0 <= y <= 1):
                continue

            valid_points.append([float(x), float(y)])

        if len(valid_points) < 3:
            continue

        validated_zones.append({
            "id": str(zone.get("id", len(validated_zones) + 1)),
            "name": str(zone.get("name", "Restricted Area")),
            "points": valid_points,
            "restricted": bool(zone.get("restricted", True)),
            "min_dwell_seconds": max(
                1,
                float(zone.get(
                    "min_dwell_seconds",
                    DEFAULT_DWELL_TIME
                ))
            )
        })

    monitoring_zones = validated_zones

    return monitoring_zones


def point_inside_polygon(point, polygon):
    x, y = point
    inside = False

    previous = len(polygon) - 1

    for current in range(len(polygon)):
        x1, y1 = polygon[current]
        x2, y2 = polygon[previous]

        intersects = (
            (y1 > y) != (y2 > y)
            and x < (
                (x2 - x1) * (y - y1)
                / ((y2 - y1) or 0.000001)
                + x1
            )
        )

        if intersects:
            inside = not inside

        previous = current

    return inside


def analyse_zones(people, width, height):
    now = time.monotonic()
    events = []
    active_keys = set()

    if width <= 0 or height <= 0:
        return events

    for person in people:
        track_id = person.get("id")

        if track_id is None:
            continue

        x1, y1, x2, y2 = person["box"]

        center_x = ((x1 + x2) / 2) / width
        center_y = ((y1 + y2) / 2) / height

        center = (center_x, center_y)

        for zone in monitoring_zones:
            if not zone["restricted"]:
                continue

            zone_id = zone["id"]

            key = (zone_id, track_id)
            active_keys.add(key)

            inside = point_inside_polygon(
                center,
                zone["points"]
            )

            state = zone_history.setdefault(
                key,
                {
                    "inside_since": None,
                    "last_alert": 0
                }
            )

            if not inside:
                state["inside_since"] = None
                continue

            if state["inside_since"] is None:
                state["inside_since"] = now

            duration = now - state["inside_since"]

            if duration < zone["min_dwell_seconds"]:
                continue

            if now - state["last_alert"] < ALERT_COOLDOWN:
                continue

            state["last_alert"] = now

            events.append({
                "type": "restricted_zone_presence",
                "confidence": 0.80,
                "track_ids": [track_id],
                "zone_id": zone_id,
                "zone_name": zone["name"],
                "duration_seconds": round(duration, 1),
                "evidence": (
                    f"Tracked person {track_id} remained inside "
                    f"the restricted area '{zone['name']}' "
                    f"for {duration:.1f} seconds."
                ),
                "human_review_required": True,
                "automatic_dispatch": False
            })

    for key in list(zone_history):
        if key not in active_keys:
            del zone_history[key]

    return events


def reset_zone_analysis():
    zone_history.clear()
