
import time
import math
import threading


person_history = {}
pair_history = {}

night_following_lock = threading.RLock()

MIN_DISTANCE = 0.02
MAX_DISTANCE = 0.22

MIN_TRACKING_TIME = 8
ALERT_COOLDOWN = 60

MIN_MOVEMENT = 0.015
MAX_LATERAL_OFFSET = 0.08
HISTORY_DURATION = 15

MOVEMENT_WINDOW = 8
MIN_HISTORY_POINTS = 5
PERSON_TIMEOUT = 5
PAIR_TIMEOUT = 30


def valid_number(value):
    try:
        number = float(value)
        return math.isfinite(number)
    except (TypeError, ValueError):
        return False


def calculate_distance(point_a, point_b):
    return math.hypot(
        point_a[0] - point_b[0],
        point_a[1] - point_b[1]
    )


def get_movement(history):
    if not isinstance(history, list):
        return None

    if len(history) < MIN_HISTORY_POINTS:
        return None

    now = time.monotonic()

    recent = [
        item for item in history
        if now - item["time"] <= MOVEMENT_WINDOW
    ]

    if len(recent) < MIN_HISTORY_POINTS:
        return None

    start = recent[0]["center"]
    end = recent[-1]["center"]

    movement = (
        end[0] - start[0],
        end[1] - start[1]
    )

    movement_distance = math.hypot(*movement)

    if movement_distance < 1:
        return None

    return {
        "vector": movement,
        "distance": movement_distance,
        "start": start,
        "end": end
    }


def valid_track_id(track_id):
    if track_id is None:
        return False

    try:
        hash(track_id)
        return True
    except TypeError:
        return False


def update_person(person, now):
    if not isinstance(person, dict):
        return

    track_id = person.get("id")

    if not valid_track_id(track_id):
        return

    box = person.get("box")

    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return

    if not all(valid_number(value) for value in box):
        return

    x1, y1, x2, y2 = [float(value) for value in box]

    if x2 <= x1 or y2 <= y1:
        return

    center = (
        (x1 + x2) / 2,
        (y1 + y2) / 2
    )

    history = person_history.setdefault(track_id, [])

    history.append({
        "time": now,
        "center": center
    })

    person_history[track_id] = [
        item for item in history
        if now - item["time"] <= HISTORY_DURATION
    ]


def analyse_night_following(
    people,
    width,
    height,
    is_low_light=False
):
    if not is_low_light:
        return []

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

    with night_following_lock:

        for person in people:
            update_person(person, now)

        valid_people = [
            person for person in people
            if isinstance(person, dict)
            and valid_track_id(person.get("id"))
            and person.get("id") in person_history
        ]

        for index, first in enumerate(valid_people):
            for second in valid_people[index + 1:]:

                first_id = first.get("id")
                second_id = second.get("id")

                if first_id == second_id:
                    continue

                first_history = person_history.get(first_id, [])
                second_history = person_history.get(second_id, [])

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

                lateral_offset = lateral_distance / diagonal

                if lateral_offset > MAX_LATERAL_OFFSET:
                    continue

                pair_key = tuple(
                    sorted((first_id, second_id), key=str)
                )

                pair = pair_history.setdefault(
                    pair_key,
                    {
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
                    pair["leader_id"] = None
                    pair["follower_id"] = None
                    continue

                # Positive projection means the second person
                # is ahead of the first person.
                if projection > 0:
                    leader_id = second_id
                    follower_id = first_id
                else:
                    leader_id = first_id
                    follower_id = second_id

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

        # Remove old person tracking history.
        for track_id in list(person_history):
            history = person_history[track_id]

            if (
                not history
                or now - history[-1]["time"] > PERSON_TIMEOUT
            ):
                del person_history[track_id]

        # Remove old person-pair tracking history.
        for pair_key in list(pair_history):
            pair = pair_history[pair_key]

            if now - pair["last_seen"] > PAIR_TIMEOUT:
                del pair_history[pair_key]

    return events


def reset_night_following():
    with night_following_lock:
        person_history.clear()
        pair_history.clear()
