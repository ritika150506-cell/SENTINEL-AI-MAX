
import time
import math

person_history = {}
pair_history = {}

MIN_DISTANCE = 0.02
MAX_DISTANCE = 0.22

MIN_TRACKING_TIME = 8
ALERT_COOLDOWN = 60

MIN_MOVEMENT = 0.015
MAX_LATERAL_OFFSET = 0.08
HISTORY_DURATION = 15


def calculate_distance(point_a, point_b):
    return math.hypot(
        point_a[0] - point_b[0],
        point_a[1] - point_b[1]
    )


def get_movement(history):
    if len(history) < 5:
        return None

    now = time.monotonic()

    recent = [
        item for item in history
        if now - item["time"] <= 8
    ]

    if len(recent) < 5:
        return None

    start = recent[0]["center"]
    end = recent[-1]["center"]

    movement = (
        end[0] - start[0],
        end[1] - start[1]
    )

    distance = math.hypot(*movement)

    if distance < 1:
        return None

    return {
        "vector": movement,
        "distance": distance,
        "start": start,
        "end": end
    }


def analyse_night_following(
    people,
    width,
    height,
    is_low_light=False
):
    if not is_low_light:
        return []

    now = time.monotonic()
    diagonal = max(math.hypot(width, height), 1)

    events = []
    current_ids = set()

    for person in people:
        track_id = person.get("id")

        if track_id is None:
            continue

        current_ids.add(track_id)

        x1, y1, x2, y2 = person["box"]

        center = (
            (x1 + x2) / 2,
            (y1 + y2) / 2
        )

        history = person_history.setdefault(
            track_id,
            []
        )

        history.append({
            "time": now,
            "center": center
        })

        person_history[track_id] = [
            item for item in history
            if now - item["time"] <= HISTORY_DURATION
        ]

    for index, first in enumerate(people):
        for second in people[index + 1:]:

            first_id = first.get("id")
            second_id = second.get("id")

            if first_id is None or second_id is None:
                continue

            first_history = person_history.get(
                first_id, []
            )

            second_history = person_history.get(
                second_id, []
            )

            first_movement = get_movement(first_history)
            second_movement = get_movement(second_history)

            if first_movement is None or second_movement is None:
                continue

            first_vector = first_movement["vector"]
            second_vector = second_movement["vector"]

            first_length = first_movement["distance"]
            second_length = second_movement["distance"]

            similarity = (
                first_vector[0] * second_vector[0]
                + first_vector[1] * second_vector[1]
            ) / (first_length * second_length)

            if similarity < 0.80:
                continue

            direction = (
                first_vector[0] / first_length
                + second_vector[0] / second_length,
                first_vector[1] / first_length
                + second_vector[1] / second_length
            )

            direction_length = math.hypot(*direction)

            if direction_length < 0.001:
                continue

            direction = (
                direction[0] / direction_length,
                direction[1] / direction_length
            )

            first_center = first_history[-1]["center"]
            second_center = second_history[-1]["center"]

            separation_pixels = calculate_distance(
                first_center,
                second_center
            )

            separation = separation_pixels / diagonal

            if not MIN_DISTANCE < separation < MAX_DISTANCE:
                continue

            relative_position = (
                second_center[0] - first_center[0],
                second_center[1] - first_center[1]
            )

            projection = (
                relative_position[0] * direction[0]
                + relative_position[1] * direction[1]
            )

            lateral_distance = abs(
                relative_position[0] * (-direction[1])
                + relative_position[1] * direction[0]
            )

            lateral_ratio = (
                lateral_distance / max(separation_pixels, 1)
            )

            if lateral_ratio > MAX_LATERAL_OFFSET / max(separation, 0.001):
                continue

            pair_key = tuple(
                sorted((first_id, second_id))
            )

            pair = pair_history.setdefault(
                pair_key,
                {
                    "started": now,
                    "last_seen": now,
                    "last_alert": 0,
                    "trailing_since": None,
                    "leader_id": None,
                    "follower_id": None
                }
            )

            pair["last_seen"] = now

            if abs(projection) < 1:
                pair["trailing_since"] = None
                continue

            if projection > 0:
                leader_id = first_id
                follower_id = second_id
            else:
                leader_id = second_id
                follower_id = first_id

            if pair["leader_id"] != leader_id:
                pair["trailing_since"] = now

            pair["leader_id"] = leader_id
            pair["follower_id"] = follower_id

            if pair["trailing_since"] is None:
                pair["trailing_since"] = now

            trailing_duration = (
                now - pair["trailing_since"]
            )

            if trailing_duration < MIN_TRACKING_TIME:
                continue

            if now - pair["last_alert"] < ALERT_COOLDOWN:
                continue

            pair["last_alert"] = now

            events.append({
                "type": "possible_night_following",
                "confidence": 0.55,
                "track_ids": [
                    leader_id,
                    follower_id
                ],
                "evidence": (
                    "Two people moved in a similar direction "
                    "in low-light conditions. One person remained "
                    "behind the other at a relatively consistent "
                    "distance for an extended period. This may "
                    "also represent normal travel or people "
                    "walking together."
                ),
                "context": "LOW_LIGHT",
                "duration_seconds": round(
                    trailing_duration, 1
                ),
                "human_review_required": True,
                "automatic_dispatch": False
            })

    for track_id in list(person_history):
        history = person_history[track_id]

        if (
            not history
            or now - history[-1]["time"] > 5
        ):
            del person_history[track_id]

    for pair_key in list(pair_history):
        pair = pair_history[pair_key]

        if now - pair["last_seen"] > 30:
            del pair_history[pair_key]

    return events


def reset_night_following():
    person_history.clear()
    pair_history.clear()
