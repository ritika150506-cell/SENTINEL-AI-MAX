
import time
import threading
import copy
import math


zone_lock = threading.RLock()

monitoring_zones = []
zone_history = {}

DEFAULT_DWELL_TIME = 3
ALERT_COOLDOWN = 30


def _valid_number(value):
    try:
        number = float(value)
        return math.isfinite(number), number
    except (TypeError, ValueError, OverflowError):
        return False, None


def _copy_zones(zones):
    return copy.deepcopy(zones)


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

            valid_x, x = _valid_number(point[0])
            valid_y, y = _valid_number(point[1])

            if not valid_x or not valid_y:
                continue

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

        valid_dwell, dwell_time = _valid_number(
            zone.get("min_dwell_seconds", DEFAULT_DWELL_TIME)
        )

        if not valid_dwell or not 1 <= dwell_time <= 3600:
            dwell_time = DEFAULT_DWELL_TIME

        name = str(
            zone.get("name", "Restricted Area")
        ).strip()[:100]

        validated_zones.append({
            "id": zone_id,
            "name": name or "Restricted Area",
            "points": valid_points,
            "restricted": bool(zone.get("restricted", True)),
            "min_dwell_seconds": dwell_time
        })

        used_ids.add(zone_id)

    with zone_lock:
        old_zones = {
            zone["id"]: zone
            for zone in monitoring_zones
        }

        new_zones = {
            zone["id"]: zone
            for zone in validated_zones
        }

        changed_ids = set()

        for zone_id, new_zone in new_zones.items():
            old_zone = old_zones.get(zone_id)

            if old_zone != new_zone:
                changed_ids.add(zone_id)

        removed_ids = set(old_zones) - set(new_zones)

        reset_ids = changed_ids | removed_ids

        for key in list(zone_history):
            if key[0] in reset_ids:
                del zone_history[key]

        monitoring_zones = _copy_zones(validated_zones)

        return _copy_zones(monitoring_zones)


def get_monitoring_zones():
    with zone_lock:
        return _copy_zones(monitoring_zones)


def point_inside_polygon(point, polygon):
    if not isinstance(polygon, (list, tuple)) or len(polygon) < 3:
        return False

    if not isinstance(point, (list, tuple)) or len(point) != 2:
        return False

    valid_x, x = _valid_number(point[0])
    valid_y, y = _valid_number(point[1])

    if not valid_x or not valid_y:
        return False

    try:
        coordinates = []

        for vertex in polygon:
            if not isinstance(vertex, (list, tuple)) or len(vertex) != 2:
                return False

            valid_vx, vx = _valid_number(vertex[0])
            valid_vy, vy = _valid_number(vertex[1])

            if not valid_vx or not valid_vy:
                return False

            coordinates.append((vx, vy))

        inside = False
        count = len(coordinates)

        for index in range(count):
            x1, y1 = coordinates[index]
            x2, y2 = coordinates[(index + 1) % count]

            cross = (
                (x - x1) * (y2 - y1)
                - (y - y1) * (x2 - x1)
            )

            if abs(cross) < 1e-9:
                if (
                    min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9
                    and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9
                ):
                    return True

            if (y1 > y) != (y2 > y):
                intersection_x = (
                    (x2 - x1) * (y - y1) / (y2 - y1) + x1
                )

                if x < intersection_x:
                    inside = not inside

        return inside

    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return False


def analyse_zones(people, width, height):
    events = []

    valid_width, width = _valid_number(width)
    valid_height, height = _valid_number(height)

    if not valid_width or not valid_height:
        return events

    if width <= 0 or height <= 0:
        return events

    if not isinstance(people, list):
        return events

    now = time.monotonic()

    with zone_lock:
        active_keys = set()

        for person in people:
            if not isinstance(person, dict):
                continue

            track_id = person.get("id")
            box = person.get("box")

            if track_id is None:
                continue

            if not isinstance(box, (list, tuple)) or len(box) != 4:
                continue

            coordinates = []

            for value in box:
                valid, number = _valid_number(value)

                if not valid:
                    coordinates = []
                    break

                coordinates.append(number)

            if len(coordinates) != 4:
                continue

            x1, y1, x2, y2 = coordinates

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
            person_id = str(track_id)

            for zone in monitoring_zones:
                if not zone["restricted"]:
                    continue

                zone_id = zone["id"]
                key = (zone_id, person_id)

                inside = point_inside_polygon(
                    center,
                    zone["points"]
                )

                if not inside:
                    state = zone_history.get(key)

                    if state is not None:
                        state["inside_since"] = None

                    continue

                active_keys.add(key)

                state = zone_history.setdefault(
                    key,
                    {
                        "inside_since": None,
                        "last_alert": 0
                    }
                )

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
    with zone_lock:
        zone_history.clear()
