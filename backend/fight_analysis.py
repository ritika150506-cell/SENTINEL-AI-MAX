
import time
import math
import threading


pair_history = {}
person_history = {}

fight_lock = threading.RLock()

CLOSE_DISTANCE = 0.18
MIN_CLOSE_TIME = 1.5
ALERT_COOLDOWN = 30
HISTORY_SECONDS = 4
MIN_POSE_CONFIDENCE = 0.35


def distance(point_a, point_b):
    return math.hypot(
        point_a[0] - point_b[0],
        point_a[1] - point_b[1]
    )


def normalized_distance(point_a, point_b, diagonal):
    return distance(point_a, point_b) / max(diagonal, 1)


def get_valid_points(keypoints):
    if not isinstance(keypoints, list):
        return {}

    valid = {}

    for point in keypoints:
        if not isinstance(point, dict):
            continue

        name = point.get("name")

        try:
            confidence = float(point.get("confidence", 0))
            x = float(point.get("x"))
            y = float(point.get("y"))
        except (TypeError, ValueError):
            continue

        if (
            name
            and confidence >= MIN_POSE_CONFIDENCE
            and math.isfinite(x)
            and math.isfinite(y)
        ):
            valid[name] = {
                "x": x,
                "y": y,
                "confidence": confidence
            }

    return valid


def update_person(person, now):
    track_id = person.get("id")

    if track_id is None:
        return

    box = person.get("box")

    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return

    try:
        x1, y1, x2, y2 = map(float, box)
    except (TypeError, ValueError):
        return

    if not all(math.isfinite(value) for value in (x1, y1, x2, y2)):
        return

    center = (
        (x1 + x2) / 2,
        (y1 + y2) / 2
    )

    person["center"] = center

    history = person_history.setdefault(track_id, [])

    history.append({
        "time": now,
        "center": center,
        "keypoints": person.get("keypoints", [])
    })

    person_history[track_id] = [
        item for item in history
        if now - item["time"] <= HISTORY_SECONDS
    ]


def calculate_activity(track_id, now, diagonal):
    history = person_history.get(track_id, [])

    empty_result = {
        "body_motion": 0,
        "arm_motion": 0,
        "rapid_arm_motion": 0,
        "movement_variation": 0
    }

    if len(history) < 3:
        return empty_result

    recent = [
        item for item in history
        if now - item["time"] <= 2.5
    ]

    if len(recent) < 3:
        return empty_result

    body_movements = []
    arm_movements = []

    for previous, current in zip(recent, recent[1:]):
        elapsed = current["time"] - previous["time"]

        if elapsed <= 0:
            continue

        body_distance = normalized_distance(
            previous["center"],
            current["center"],
            diagonal
        )

        body_movements.append(body_distance)

        old_points = get_valid_points(previous["keypoints"])
        new_points = get_valid_points(current["keypoints"])

        for name in (
            "left_wrist",
            "right_wrist",
            "left_elbow",
            "right_elbow"
        ):
            if name not in old_points or name not in new_points:
                continue

            old_point = old_points[name]
            new_point = new_points[name]

            movement = normalized_distance(
                (old_point["x"], old_point["y"]),
                (new_point["x"], new_point["y"]),
                diagonal
            )

            arm_movements.append({
                "distance": movement,
                "speed": movement / elapsed
            })

    body_motion = (
        sum(body_movements) / len(body_movements)
        if body_movements else 0
    )

    arm_motion = (
        sum(item["distance"] for item in arm_movements)
        / len(arm_movements)
        if arm_movements else 0
    )

    rapid_arm_motion = (
        sum(
            1 for item in arm_movements
            if item["speed"] > 0.025
        ) / len(arm_movements)
        if arm_movements else 0
    )

    movement_variation = 0

    if len(body_movements) >= 3:
        average = sum(body_movements) / len(body_movements)

        movement_variation = sum(
            abs(value - average)
            for value in body_movements
        ) / len(body_movements)

    return {
        "body_motion": body_motion,
        "arm_motion": arm_motion,
        "rapid_arm_motion": rapid_arm_motion,
        "movement_variation": movement_variation
    }


def analyse_fight_patterns(people, width, height):
    if not isinstance(people, list):
        return []

    try:
        width = float(width)
        height = float(height)
    except (TypeError, ValueError):
        return []

    if width <= 0 or height <= 0:
        return []

    now = time.monotonic()
    diagonal = max(math.hypot(width, height), 1)

    events = []

    with fight_lock:
        valid_people = []

        for person in people:
            if not isinstance(person, dict):
                continue

            update_person(person, now)

            if person.get("id") is not None and person.get("center"):
                valid_people.append(person)

        for index, first in enumerate(valid_people):
            for second in valid_people[index + 1:]:

                first_id = first.get("id")
                second_id = second.get("id")

                if first_id == second_id:
                    continue

                first_center = first["center"]
                second_center = second["center"]

                pair_key = tuple(
                    sorted((first_id, second_id), key=str)
                )

                pair = pair_history.setdefault(
                    pair_key,
                    {
                        "close_since": None,
                        "last_alert": 0,
                        "last_seen": now
                    }
                )

                pair["last_seen"] = now

                separation = normalized_distance(
                    first_center,
                    second_center,
                    diagonal
                )

                if separation > CLOSE_DISTANCE:
                    pair["close_since"] = None
                    continue

                if pair["close_since"] is None:
                    pair["close_since"] = now

                close_time = now - pair["close_since"]

                if close_time < MIN_CLOSE_TIME:
                    continue

                first_activity = calculate_activity(
                    first_id,
                    now,
                    diagonal
                )

                second_activity = calculate_activity(
                    second_id,
                    now,
                    diagonal
                )

                maximum_arm_activity = max(
                    first_activity["arm_motion"],
                    second_activity["arm_motion"]
                )

                maximum_rapid_activity = max(
                    first_activity["rapid_arm_motion"],
                    second_activity["rapid_arm_motion"]
                )

                combined_body_activity = (
                    first_activity["body_motion"]
                    + second_activity["body_motion"]
                )

                both_arm_activity = (
                    first_activity["arm_motion"] > 0.012
                    and second_activity["arm_motion"] > 0.012
                )

                rapid_arm_signal = (
                    maximum_arm_activity > 0.018
                    and maximum_rapid_activity > 0.15
                )

                body_signal = combined_body_activity > 0.012

                movement_variation = (
                    first_activity["movement_variation"]
                    + second_activity["movement_variation"]
                )

                irregular_movement = movement_variation > 0.004

                signals = [
                    rapid_arm_signal,
                    body_signal,
                    both_arm_activity,
                    irregular_movement
                ]

                signal_count = sum(signals)

                if signal_count < 2:
                    continue

                if now - pair["last_alert"] < ALERT_COOLDOWN:
                    continue

                pair["last_alert"] = now

                evidence = []

                if rapid_arm_signal:
                    evidence.append(
                        "Rapid arm and wrist movement detected"
                    )

                if body_signal:
                    evidence.append(
                        "Body movement detected during close interaction"
                    )

                if both_arm_activity:
                    evidence.append(
                        "Arm movement observed in both tracked people"
                    )

                if irregular_movement:
                    evidence.append(
                        "Irregular movement patterns observed"
                    )

                confidence = min(
                    0.80,
                    0.35 + signal_count * 0.10
                )

                events.append({
                    "type": "possible_fight",
                    "confidence": round(confidence, 2),
                    "track_ids": [first_id, second_id],
                    "evidence": "; ".join(evidence),
                    "interaction_duration": round(close_time, 1),
                    "human_review_required": True,
                    "automatic_dispatch": False
                })

        for key in list(pair_history):
            if now - pair_history[key]["last_seen"] > 10:
                del pair_history[key]

        for track_id in list(person_history):
            history = person_history[track_id]

            if not history or now - history[-1]["time"] > 5:
                del person_history[track_id]

    return events


def reset_fight_analysis():
    with fight_lock:
        pair_history.clear()
        person_history.clear()
