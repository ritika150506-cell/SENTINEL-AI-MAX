
import time
import math
import threading
import copy


zone_lock = threading.RLock()

monitoring_zones = []
zone_history = {}

DEFAULT_DWELL_TIME = 3
ALERT_COOLDOWN = 30
PERSON_TIMEOUT = 10


def valid_number(value):
    try:
        number = float(value)
        return math.isfinite(number)
    except (TypeError, ValueError):
        return False


def parse_boolean(value, default=True):
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        normalized = value.strip().lower()

        if normalized in ("true", "1", "yes", "on"):
            return True

        if normalized in ("false", "0", "no", "off"):
            return False

    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)

    return default


def set_monitoring_zones(zones):
    global monitoring_zones

    if not isinstance(zones, list):
        raise ValueError("Zones must be provided as a list.")

    validated_zones = []
    used_ids = set()

    for zone in zones:
        if not isinstance(zone, dict):
            continue

        points = zone.get("points", [])

        if not isinstance(points, list) or len(points) < 3:
            continue

        valid_points = []

        for point in points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                continue

            if not all(valid_number(value) for value in point):
                continue

            x = float(point[0])
            y = float(point[1])

            if not (0 <= x <= 1 and 0 <= y <= 1):
                continue

            valid_points.append([x, y])

        if len(valid_points) < 3:
            continue

        zone_id = str(
            zone.get("id", len(validated_zones) + 1)
        ).strip()

        if not zone_id or zone_id in used_ids:
            continue

        dwell_value = zone.get(
            "min_dwell_seconds",
            DEFAULT_DWELL_TIME
        )

        if not valid_number(dwell_value):
            dwell_time = DEFAULT_DWELL_TIME
        else:
            dwell_time = float(dwell_value)

        if not 1 <= dwell_time <= 3600:
            dwell_time = DEFAULT_DWELL_TIME

        name = str(
            zone.get("name", "Restricted Area")
        ).strip()[:100]

        validated_zones.append({
            "id": zone_id,
            "name": name or "Restricted Area",
            "points": valid_points,
            "restricted": parse_boolean(
                zone.get("restricted", True)
            ),
            "min_dwell_seconds": dwell_time
        })

        used_ids.add(zone_id)

    with zone_lock:
        monitoring_zones = validated_zones

        active_zone_ids = {
            zone["id"] for zone in validated_zones
        }

        for key in list(zone_history):
            if key[0] not in active_zone_ids:
                del zone_history[key]

        return copy.deepcopy(monitoring_zones)


def point_inside_polygon(point, polygon):
    if not isinstance(polygon, list) or len(polygon) < 3:
        return False

    if not isinstance(point, (list, tuple)) or len(point) != 2:
        return False

    if not all(valid_number(value) for value in point):
        return False

    x = float(point[0])
    y = float(point[1])

    inside = False
    previous = len(polygon) - 1

    for current in range(len(polygon)):
        x1, y1 = polygon[current]
        x2, y2 = polygon[previous]

        if (
            (y1 > y) != (y2 > y)
            and x < (
                (x2 - x1) * (y - y1)
                / ((y2 - y1) or 0.000001)
                + x1
            )
        ):
            inside = not inside

        previous = current

    return inside


def analyse_zones(people, width, height):
    now = time.monotonic()
    events = []

    if not valid_number(width) or not valid_number(height):
        return events

    width = float(width)
    height = float(height)

    if width <= 0 or height <= 0:
        return events

    if not isinstance(people, list):
        return events

    with zone_lock:
        zones_snapshot = copy.deepcopy(monitoring_zones)

    for person in people:
        if not isinstance(person, dict):
            continue

        track_id = person.get("id")
        box = person.get("box")

        if track_id is None:
            continue

        if not isinstance(box, (list, tuple)) or len(box) != 4:
            continue

        if not all(valid_number(value) for value in box):
            continue

        x1, y1, x2, y2 = [
            float(value) for value in box
        ]

        if x2 <= x1 or y2 <= y1:
            continue

        center_x = ((x1 + x2) / 2) / width
        center_y = ((y1 + y2) / 2) / height

        if not (
            0 <= center_x <= 1
            and 0 <= center_y <= 1
        ):
            continue

        center = (center_x, center_y)

        for zone in zones_snapshot:
            if not zone["restricted"]:
                continue

            zone_id = zone["id"]
            key = (zone_id, str(track_id))

            inside = point_inside_polygon(
                center,
                zone["points"]
            )

            with zone_lock:
                state = zone_history.setdefault(
                    key,
                    {
                        "inside_since": None,
                        "last_alert": 0,
                        "last_seen": now
                    }
                )

                state["last_seen"] = now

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

    # Keep recent history briefly in case a tracked person
    # disappears for a few frames and then reappears.
    with zone_lock:
        for key in list(zone_history):
            state = zone_history[key]

            if now - state["last_seen"] > PERSON_TIMEOUT:
                del zone_history[key]

    return events


def reset_zone_analysis():
    with zone_lock:
        zone_history.clear()
