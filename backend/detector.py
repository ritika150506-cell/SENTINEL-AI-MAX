
from ultralytics import YOLO
from PIL import Image
from io import BytesIO
from pathlib import Path
import cv2
import numpy as np
import threading
import uuid
import time
import math


model = None
tracking_model = None
pose_model = None

model_lock = threading.RLock()
tracker_config_lock = threading.Lock()
tracking_state_lock = threading.RLock()

CONFIDENCE_THRESHOLD = 0.25
IMAGE_SIZE = 640
LOW_LIGHT_THRESHOLD = 75

EVENT_COOLDOWN = 30
TRACK_BUFFER = 60

# detector.py is inside backend/, so project files are one level above.
BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "yolo26n.pt"
POSE_MODEL_PATH = BASE_DIR / "yolo26n-pose.pt"

TRACKER_CONFIG_PATH = (
    BASE_DIR / "uploads" / "sentinel_bytetrack.yaml"
)

person_tracks = {}
pair_tracks = {}
event_cooldowns = {}

POSE_KEYPOINT_NAMES = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle"
]


def get_model():
    global model

    with model_lock:
        if model is None:
            if not MODEL_PATH.exists():
                raise FileNotFoundError(
                    f"Detection model not found: {MODEL_PATH}"
                )

            print("Loading YOLO26 detection model...")
            model = YOLO(str(MODEL_PATH))
            print("Detection model loaded!")

    return model


def get_tracking_model():
    global tracking_model

    with model_lock:
        if tracking_model is None:
            if not MODEL_PATH.exists():
                raise FileNotFoundError(
                    f"Tracking model not found: {MODEL_PATH}"
                )

            print("Loading dedicated tracking model...")
            tracking_model = YOLO(str(MODEL_PATH))
            print("Tracking model loaded!")

    return tracking_model


def get_pose_model():
    global pose_model

    with model_lock:
        if pose_model is None:
            if not POSE_MODEL_PATH.exists():
                raise FileNotFoundError(
                    f"Pose model not found: {POSE_MODEL_PATH}"
                )

            print("Loading YOLO26 Pose model...")
            pose_model = YOLO(str(POSE_MODEL_PATH))
            print("Pose model loaded!")

    return pose_model


def prepare_tracker_config():
    TRACKER_CONFIG_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    config = f"""tracker_type: bytetrack
track_high_thresh: 0.25
track_low_thresh: 0.10
new_track_thresh: 0.25
track_buffer: {TRACK_BUFFER}
match_thresh: 0.80
fuse_score: True
"""

    with tracker_config_lock:
        if (
            not TRACKER_CONFIG_PATH.exists()
            or TRACKER_CONFIG_PATH.read_text(
                encoding="utf-8"
            ) != config
        ):
            TRACKER_CONFIG_PATH.write_text(
                config,
                encoding="utf-8"
            )

    return str(TRACKER_CONFIG_PATH)


def decode_image(image_bytes):
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ValueError("Image data must be non-empty bytes.")

    image = cv2.imdecode(
        np.frombuffer(image_bytes, np.uint8),
        cv2.IMREAD_COLOR
    )

    if image is not None:
        return image

    try:
        pil_image = Image.open(
            BytesIO(image_bytes)
        ).convert("RGB")

        return cv2.cvtColor(
            np.array(pil_image),
            cv2.COLOR_RGB2BGR
        )

    except Exception as error:
        raise ValueError("Invalid image file.") from error


def is_low_light(image):
    if image is None or image.size == 0:
        return False

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    return float(np.mean(gray)) < LOW_LIGHT_THRESHOLD


def extract_detections(results, yolo):
    detections = []

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            coordinates = box.xyxy[0].tolist()
            class_id = int(box.cls[0])

            detections.append({
                "class": yolo.names[class_id],
                "confidence": round(
                    float(box.conf[0]) * 100, 2
                ),
                "box": [
                    round(float(value))
                    for value in coordinates
                ]
            })

    return detections


def calculate_iou(box_a, box_b):
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    x1 = max(ax1, bx1)
    y1 = max(ay1, by1)
    x2 = min(ax2, bx2)
    y2 = min(ay2, by2)

    intersection = (
        max(0, x2 - x1) *
        max(0, y2 - y1)
    )

    area_a = (
        max(0, ax2 - ax1) *
        max(0, ay2 - ay1)
    )

    area_b = (
        max(0, bx2 - bx1) *
        max(0, by2 - by1)
    )

    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0


def extract_pose_keypoints(pose_results):
    poses = []

    for result in pose_results:
        if result.boxes is None or result.keypoints is None:
            continue

        boxes = result.boxes.xyxy.cpu().numpy()
        keypoints = result.keypoints.xy.cpu().numpy()

        confidence_data = result.keypoints.conf

        if confidence_data is not None:
            confidence_data = confidence_data.cpu().numpy()

        for index, box in enumerate(boxes):
            points = []

            for point_index, point in enumerate(keypoints[index]):
                if point_index >= len(POSE_KEYPOINT_NAMES):
                    continue

                confidence = 0

                if confidence_data is not None:
                    confidence = float(
                        confidence_data[index][point_index]
                    )

                points.append({
                    "name": POSE_KEYPOINT_NAMES[point_index],
                    "x": round(float(point[0]), 1),
                    "y": round(float(point[1]), 1),
                    "confidence": round(confidence, 3)
                })

            poses.append({
                "box": [
                    float(value) for value in box
                ],
                "keypoints": points
            })

    return poses


def match_pose_to_person(
    person_box,
    poses,
    used_pose_indices=None
):
    if used_pose_indices is None:
        used_pose_indices = set()

    best_pose = None
    best_index = None
    best_score = 0

    for index, pose in enumerate(poses):
        if index in used_pose_indices:
            continue

        score = calculate_iou(
            person_box,
            pose["box"]
        )

        if score > best_score:
            best_score = score
            best_pose = pose
            best_index = index

    if best_score >= 0.15 and best_pose is not None:
        used_pose_indices.add(best_index)
        return best_pose["keypoints"]

    return []


def analyse_person_movement(track_id, box, width, height):
    if track_id is None:
        return {
            "status": "UNTRACKED",
            "description": "Tracking ID unavailable"
        }

    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return {
            "status": "UNTRACKED",
            "description": "Invalid tracking box"
        }

    now = time.monotonic()

    x1, y1, x2, y2 = [float(value) for value in box]

    center = (
        (x1 + x2) / 2,
        (y1 + y2) / 2
    )

    with tracking_state_lock:
        previous = person_tracks.get(track_id)

        if previous is None:
            stationary_since = now
            status = "OBSERVING"
            duration = 0

        else:
            elapsed = max(
                now - previous["time"],
                0.001
            )

            distance = math.hypot(
                center[0] - previous["center"][0],
                center[1] - previous["center"][1]
            )

            diagonal = max(
                math.hypot(width, height),
                1
            )

            movement_speed = distance / diagonal / elapsed

            if movement_speed > 0.012:
                stationary_since = None
                status = "MOVING"
                duration = 0

            else:
                stationary_since = (
                    previous["stationary_since"]
                    if previous["stationary_since"] is not None
                    else now
                )

                duration = now - stationary_since

                status = (
                    "STATIONARY"
                    if duration >= 4
                    else "OBSERVING"
                )

        person_tracks[track_id] = {
            "center": center,
            "time": now,
            "stationary_since": stationary_since,
            "history": (
                previous.get("history", [])
                if previous else []
            ),
            "fall_state": (
                previous.get("fall_state", {})
                if previous else {}
            )
        }

    if status == "STATIONARY":
        description = f"Stationary for {duration:.1f}s"

    elif status == "MOVING":
        description = "Moving"

    else:
        description = "Observing movement"

    return {
        "status": status,
        "description": description,
        "stationary_seconds": round(duration, 1)
    }


def update_person_histories(person_detections):
    now = time.monotonic()

    with tracking_state_lock:
        for person in person_detections:
            track_id = person.get("id")

            if track_id is None:
                continue

            state = person_tracks.get(track_id)

            if state is None:
                continue

            x1, y1, x2, y2 = person["box"]

            center = (
                (x1 + x2) / 2,
                (y1 + y2) / 2
            )

            history = state.get("history", [])

            history.append({
                "time": now,
                "center": center
            })

            state["history"] = [
                item for item in history
                if now - item["time"] <= 15
            ]


def analyse_possible_fall(person, frame_height):
    track_id = person.get("id")
    keypoints = person.get("pose_keypoints", [])

    if track_id is None:
        return None

    with tracking_state_lock:
        state = person_tracks.get(track_id)

        if state is None:
            return None

        now = time.monotonic()
        history = state.get("history", [])

        if len(history) < 3 or not keypoints:
            return None

        recent = [
            point for point in history
            if 0.5 <= now - point["time"] <= 2.0
        ]

        if not recent:
            return None

        start_y = recent[0]["center"][1]
        current_y = history[-1]["center"][1]

        downward_shift = (
            current_y - start_y
        ) / max(frame_height, 1)

        points = {
            point.get("name"): point
            for point in keypoints
            if point.get("confidence", 0) >= 0.35
        }

        shoulder_names = (
            "left_shoulder",
            "right_shoulder"
        )

        hip_names = (
            "left_hip",
            "right_hip"
        )

        shoulders = [
            points[name]
            for name in shoulder_names
            if name in points
        ]

        hips = [
            points[name]
            for name in hip_names
            if name in points
        ]

        torso_horizontal = False

        if shoulders and hips:
            shoulder_x = sum(
                point["x"] for point in shoulders
            ) / len(shoulders)

            shoulder_y = sum(
                point["y"] for point in shoulders
            ) / len(shoulders)

            hip_x = sum(
                point["x"] for point in hips
            ) / len(hips)

            hip_y = sum(
                point["y"] for point in hips
            ) / len(hips)

            dx = abs(hip_x - shoulder_x)
            dy = abs(hip_y - shoulder_y)

            torso_angle = math.degrees(
                math.atan2(dx, max(dy, 1))
            )

            torso_horizontal = torso_angle >= 55

        x1, y1, x2, y2 = person["box"]

        box_width = max(x2 - x1, 1)
        box_height = max(y2 - y1, 1)

        horizontal_box = box_width / box_height >= 1.15

        posture_signal = torso_horizontal or horizontal_box

        fall_state = state.setdefault(
            "fall_state", {}
        )

        if downward_shift < 0.08 or not posture_signal:
            fall_state["started"] = None
            return None

        if fall_state.get("started") is None:
            fall_state["started"] = now

        if now - fall_state["started"] < 1.0:
            return None

        if now - fall_state.get("last_alert", 0) < 30:
            return None

        fall_state["last_alert"] = now

        return {
            "type": "possible_fall",
            "confidence": 0.55,
            "track_ids": [track_id],
            "evidence": (
                "A tracked person showed a downward position "
                "change followed by a sustained near-horizontal "
                "posture. Human review is needed."
            ),
            "human_review_required": True,
            "automatic_dispatch": False
        }


def analyse_interactions(person_detections, width, height):
    update_person_histories(person_detections)
    return []


def normalize_behavior_events(events):
    now = time.monotonic()
    accepted = []

    if not isinstance(events, list):
        return accepted

    with tracking_state_lock:
        for event in events:
            if not isinstance(event, dict):
                continue

            event_type = event.get("type")

            if not isinstance(event_type, str) or not event_type.strip():
                continue

            raw_track_ids = event.get("track_ids", [])

            if not isinstance(raw_track_ids, (list, tuple)):
                raw_track_ids = []

            track_ids = []

            for value in raw_track_ids:
                try:
                    track_ids.append(int(value))
                except (TypeError, ValueError):
                    continue

            track_ids = sorted(set(track_ids))

            event["track_ids"] = track_ids
            event["human_review_required"] = True
            event["automatic_dispatch"] = False

            event_key = (
                event_type.strip().lower(),
                tuple(track_ids)
            )

            last_time = event_cooldowns.get(event_key, 0)

            if now - last_time < EVENT_COOLDOWN:
                continue

            event_cooldowns[event_key] = now
            accepted.append(event)

        for key in list(event_cooldowns):
            if now - event_cooldowns[key] > 300:
                del event_cooldowns[key]

    return accepted


def detect_image(image_bytes):
    image = decode_image(image_bytes)

    with model_lock:
        yolo = get_model()

        results = yolo.predict(
            source=image,
            conf=CONFIDENCE_THRESHOLD,
            imgsz=IMAGE_SIZE,
            iou=0.50,
            verbose=False
        )

    detections = extract_detections(results, yolo)
    annotated_image = results[0].plot()

    results_dir = BASE_DIR / "uploads" / "results"
    results_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = f"detection_{uuid.uuid4().hex[:10]}.jpg"
    output_path = results_dir / filename

    if not cv2.imwrite(str(output_path), annotated_image):
        raise RuntimeError("Could not save detection image.")

    return {
        "filename": filename,
        "image_url": f"/results/{filename}",
        "total_objects": len(detections),
        "detections": detections
    }


def track_frame(image_bytes):
    image = decode_image(image_bytes)

    height, width = image.shape[:2]
    low_light = is_low_light(image)

    # Model inference is serialized because the tracking model
    # maintains internal tracking state between frames.
    with model_lock:
        yolo = get_tracking_model()
        tracker_config = prepare_tracker_config()

        results = yolo.track(
            source=image,
            persist=True,
            tracker=tracker_config,
            conf=CONFIDENCE_THRESHOLD,
            imgsz=IMAGE_SIZE,
            iou=0.50,
            verbose=False
        )

        pose_yolo = get_pose_model()

        pose_results = pose_yolo.predict(
            source=image,
            conf=CONFIDENCE_THRESHOLD,
            imgsz=IMAGE_SIZE,
            verbose=False
        )

    poses = extract_pose_keypoints(pose_results)
    detections = []
    used_pose_indices = set()

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            coordinates = box.xyxy[0].tolist()
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            track_id = None

            if box.id is not None:
                track_id = int(box.id[0])

            class_name = yolo.names[class_id]

            item = {
                "id": track_id,
                "class": class_name,
                "confidence": round(confidence * 100, 2),
                "box": [
                    round(float(value))
                    for value in coordinates
                ]
            }

            if class_name == "person":
                item["behavior"] = analyse_person_movement(
                    track_id,
                    coordinates,
                    width,
                    height
                )

                item["pose_keypoints"] = match_pose_to_person(
                    coordinates,
                    poses,
                    used_pose_indices
                )

            detections.append(item)

    people = [
        item for item in detections
        if item["class"] == "person"
    ]

    behavior_events = analyse_interactions(
        people,
        width,
        height
    )

    from backend.fight_analysis import analyse_fight_patterns

    fight_people = [
        {
            "id": person.get("id"),
            "box": person["box"],
            "keypoints": person.get("pose_keypoints", [])
        }
        for person in people
    ]

    behavior_events.extend(
        analyse_fight_patterns(
            fight_people,
            width,
            height
        )
    )

    from backend.struggle_analysis import analyse_struggle

    struggle_people = [
        {
            "id": person.get("id"),
            "box": person["box"],
            "keypoints": person.get("pose_keypoints", [])
        }
        for person in people
    ]

    behavior_events.extend(
        analyse_struggle(
            struggle_people,
            width,
            height
        )
    )

    from backend.night_following import analyse_night_following

    night_events = analyse_night_following(
        [
            {
                "id": person.get("id"),
                "box": person["box"]
            }
            for person in people
        ],
        width,
        height,
        is_low_light=low_light
    )

    behavior_events.extend(night_events)

    from backend.zone_analysis import analyse_zones

    behavior_events.extend(
        analyse_zones(people, width, height)
    )

    for person in people:
        fall_event = analyse_possible_fall(person, height)

        if fall_event:
            behavior_events.append(fall_event)

    behavior_events = normalize_behavior_events(
        behavior_events
    )

    now = time.monotonic()

    with tracking_state_lock:
        for track_id in list(person_tracks):
            if now - person_tracks[track_id]["time"] > 15:
                del person_tracks[track_id]

    return {
        "total_objects": len(detections),
        "detections": detections,
        "behavior_events": behavior_events,
        "width": width,
        "height": height,
        "lighting": {
            "condition": "LOW_LIGHT" if low_light else "NORMAL",
            "threshold": LOW_LIGHT_THRESHOLD
        }
    }


def reset_tracker():
    global person_tracks
    global pair_tracks
    global event_cooldowns

    with model_lock:
        if tracking_model is not None:
            tracking_model.predictor = None

        if model is not None:
            model.predictor = None

        if pose_model is not None:
            pose_model.predictor = None

        with tracking_state_lock:
            person_tracks = {}
            pair_tracks = {}
            event_cooldowns = {}

    from backend.fight_analysis import reset_fight_analysis
    reset_fight_analysis()

    from backend.struggle_analysis import reset_struggle_analysis
    reset_struggle_analysis()

    from backend.night_following import reset_night_following
    reset_night_following()

    from backend.zone_analysis import reset_zone_analysis
    reset_zone_analysis()

    print("Tracking and behaviour session reset.")
