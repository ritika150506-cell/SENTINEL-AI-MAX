
import time
import math
import threading


person_history = {}
pair_history = {}

struggle_lock = threading.RLock()

CLOSE_DISTANCE = 0.16
MIN_INTERACTION_TIME = 2.5
ALERT_COOLDOWN = 40
HISTORY_SECONDS = 5

MIN_KEYPOINT_CONFIDENCE = 0.35
MIN_MOVEMENT = 0.025
MIN_DISTANCE_CHANGE = 0.025

PERSON_HISTORY_TIMEOUT = 5
PAIR_HISTORY_TIMEOUT = 10


def valid_number(value):
    try:
        number = float(value)
        return math.isfinite(number)
    except (TypeError, ValueError):
        return False


def distance(point_a, point_b):
    return math.hypot(
        point_a[0] - point_b[0],
        point_a[1] - point_b[1]
    )


def normalized_distance(point_a, point_b, diagonal):
    return distance(point_a, point_b) / max(diagonal, 1)


def get_pose_points(keypoints):
    if not isinstance(keypoints, list):
        return {}

    points = {}

    for point in keypoints:
        if not isinstance(point, dict):
            continue

        name = point.get("name")
        confidence = point.get("confidence", 0)
        x = point.get("x")
        y = point.get("y")

        if not isinstance(name, str) or not name:
            continue

        if not all(valid_number(value) for value in (confidence, x, y)):
            continue

        if not 0 <= float(confidence) <= 1:
            continue

        if float(confidence) < MIN_KEYPOINT_CONFIDENCE:
            continue

        points[name] = {
            "x": float(x),
            "y": float(y),
            "confidence": float(confidence)
        }

    return points


def calculate_arm_activity(old_keypoints, new_keypoints, diagonal):
    old_points = get_pose_points(old_keypoints)
    new_points = get_pose_points(new_keypoints)

    names = [
        "left_wrist",
        "right_wrist",
        "left_elbow",
        "right_elbow"
    ]

    movements = []

    for name in names:
        if name not in old_points or name not in new_points:
            continue

        old = old_points[name]
        new = new_points[name]

        movements.append(
            normalized_distance(
                (old["x"], old["y"]),
                (new["x"], new["y"]),
                diagonal
            )
        )

    if not movements:
        return 0

    return sum(movements) / len(movements)


def update_person(person, now):
    if not isinstance(person, dict):
        return

    track_id = person.get("id")

    if track_id is None:
        return

    try:
        hash(track_id)
    except TypeError:
        return

    box = person.get("box")

    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return

    if not all(valid_number(value) for value in box):
        return

    box = [float(value) for value in box]

    if box[2] <= box[0] or box[3] <= box[1]:
        return

    center = (
        (box[0] + box[2]) / 2,
        (box[1] + box[3]) / 2
    )

    keypoints = person.get("keypoints", [])

    if not isinstance(keypoints, list):
        keypoints = []

    history = person_history.setdefault(track_id, [])

    history.append({
        "time": now,
        "center": center,
        "box": box,
        "keypoints": keypoints
    })

    person_history[track_id] = [
        item for item in history
        if now - item["time"] <= HISTORY_SECONDS
    ]


def calculate_distance_change(history):
    if not isinstance(history, list) or len(history) < 3:
        return 0

    return (
        history[0]["distance"]
        - history[-1]["distance"]
    )


def analyse_struggle(people, width, height):
    if not isinstance(people, list):
        return []

    if not valid_number(width) or not valid_number(height):
        return []

    width = float(width)
    height = float(height)

    if width <= 0 or height <= 0:
        return []

    now = time.monotonic()
    diagonal = max(math.hypot(width, height), 1)

    events = []

    with struggle_lock:
        for person in people:
            update_person(person, now)

        valid_people = [
            person for person in people
            if isinstance(person, dict)
            and person.get("id") is not None
            and person.get("id") in person_history
        ]

        for index, first in enumerate(valid_people):
            for second in valid_people[index + 1:]:

                first_id = first.get("id")
                second_id = second.get("id")

                if first_id == second_id:
                    continue

                pair_key = tuple(
                    sorted((first_id, second_id), key=str)
                )

                first_history = person_history.get(first_id, [])
                second_history = person_history.get(second_id, [])

                if len(first_history) < 4 or len(second_history) < 4:
                    continue

                first_center = first_history[-1]["center"]
                second_center = second_history[-1]["center"]

                separation = normalized_distance(
                    first_center,
                    second_center,
                    diagonal
                )

                pair = pair_history.setdefault(
                    pair_key,
                    {
                        "close_since": None,
                        "last_alert": 0,
                        "last_seen": now,
                        "distance_history": []
                    }
                )

                pair["last_seen"] = now

                pair["distance_history"].append({
                    "time": now,
                    "distance": separation
                })

                pair["distance_history"] = [
                    item for item in pair["distance_history"]
                    if now - item["time"] <= HISTORY_SECONDS
                ]

                if separation > CLOSE_DISTANCE:
                    pair["close_since"] = None
                    continue

                if pair["close_since"] is None:
                    pair["close_since"] = now

                interaction_duration = now - pair["close_since"]

                if interaction_duration < MIN_INTERACTION_TIME:
                    continue

                first_old = first_history[0]
                first_current = first_history[-1]

                second_old = second_history[0]
                second_current = second_history[-1]

                first_movement = normalized_distance(
                    first_old["center"],
                    first_current["center"],
                    diagonal
                )

                second_movement = normalized_distance(
                    second_old["center"],
                    second_current["center"],
                    diagonal
                )

                first_arm_activity = calculate_arm_activity(
                    first_old["keypoints"],
                    first_current["keypoints"],
                    diagonal
                )

                second_arm_activity = calculate_arm_activity(
                    second_old["keypoints"],
                    second_current["keypoints"],
                    diagonal
                )

                distance_change = calculate_distance_change(
                    pair["distance_history"]
                )

                rapid_arm_movement = (
                    max(first_arm_activity, second_arm_activity) > 0.025
                )

                unequal_body_movement = (
                    abs(first_movement - second_movement) > 0.025
                    and max(first_movement, second_movement) > MIN_MOVEMENT
                )

                sudden_approach = (
                    distance_change > MIN_DISTANCE_CHANGE
                )

                movement_while_close = (
                    first_movement > MIN_MOVEMENT
                    and second_movement > MIN_MOVEMENT
                )

                signals = [
                    rapid_arm_movement,
                    unequal_body_movement,
                    sudden_approach,
                    movement_while_close
                ]

                signal_count = sum(signals)

                if signal_count < 2:
                    continue

                if now - pair["last_alert"] < ALERT_COOLDOWN:
                    continue

                pair["last_alert"] = now

                evidence = []

                if rapid_arm_movement:
                    evidence.append(
                        "Unusual arm and wrist movement detected"
                    )

                if unequal_body_movement:
                    evidence.append(
                        "Different movement patterns between tracked people"
                    )

                if sudden_approach:
                    evidence.append(
                        "Distance between tracked people decreased"
                    )

                if movement_while_close:
                    evidence.append(
                        "Both people continued moving during close interaction"
                    )

                confidence = min(
                    0.75,
                    0.35 + signal_count * 0.10
                )

                events.append({
                    "type": "possible_struggle",
                    "confidence": round(confidence, 2),
                    "track_ids": [first_id, second_id],
                    "evidence": "; ".join(evidence),
                    "interaction_duration": round(
                        interaction_duration, 1
                    ),
                    "human_review_required": True,
                    "automatic_dispatch": False
                })

        for pair_key in list(pair_history):
            if now - pair_history[pair_key]["last_seen"] > PAIR_HISTORY_TIMEOUT:
                del pair_history[pair_key]

        for track_id in list(person_history):
            history = person_history[track_id]

            if not history or now - history[-1]["time"] > PERSON_HISTORY_TIMEOUT:
                del person_history[track_id]

    return events


def reset_struggle_analysis():
    with struggle_lock:
        person_history.clear()
        pair_history.clear()
