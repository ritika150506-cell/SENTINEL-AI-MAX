
from datetime import datetime, timezone
import threading


context_lock = threading.Lock()

DEFAULT_CONTEXT = {
    "event_mode": "normal",
    "event_name": "Normal Monitoring",
    "location": "Not specified",
    "crowd_level": "unknown",
    "lighting": "unknown",
    "notes": ""
}

scene_context = DEFAULT_CONTEXT.copy()


EVENT_MODES = {
    "normal",
    "festival",
    "sports_event",
    "public_gathering",
    "traffic",
    "custom"
}

CROWD_LEVELS = {
    "low",
    "medium",
    "high",
    "unknown"
}

LIGHTING_LEVELS = {
    "bright",
    "normal",
    "low",
    "unknown"
}


def clean_text(value, default="", max_length=500):
    if value is None:
        return default

    return str(value).strip()[:max_length]


def get_scene_context():
    with context_lock:
        return scene_context.copy()


def set_scene_context(data):
    if not isinstance(data, dict):
        raise ValueError("Context must be a dictionary.")

    event_mode = clean_text(
        data.get("event_mode", "normal"),
        "normal",
        30
    ).lower()

    crowd_level = clean_text(
        data.get("crowd_level", "unknown"),
        "unknown",
        20
    ).lower()

    lighting = clean_text(
        data.get("lighting", "unknown"),
        "unknown",
        20
    ).lower()

    if event_mode not in EVENT_MODES:
        raise ValueError("Invalid event mode.")

    if crowd_level not in CROWD_LEVELS:
        raise ValueError("Invalid crowd level.")

    if lighting not in LIGHTING_LEVELS:
        raise ValueError("Invalid lighting level.")

    updated_context = {
        "event_mode": event_mode,
        "event_name": clean_text(
            data.get("event_name", event_mode),
            event_mode,
            100
        ),
        "location": clean_text(
            data.get("location", "Not specified"),
            "Not specified",
            150
        ),
        "crowd_level": crowd_level,
        "lighting": lighting,
        "notes": clean_text(
            data.get("notes", ""),
            "",
            500
        ),
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat()
    }

    with context_lock:
        scene_context.clear()
        scene_context.update(updated_context)

    return get_scene_context()


def assess_context(event_type=None):
    context = get_scene_context()

    explanations = []

    mode = context["event_mode"]
    crowd = context["crowd_level"]
    lighting = context["lighting"]

    if mode == "festival":
        explanations.append(
            "Festival context is active. "
            "Higher crowd activity may be expected."
        )

    elif mode == "sports_event":
        explanations.append(
            "Sports event context is active. "
            "Running and close physical interactions may be expected."
        )

    elif mode == "public_gathering":
        explanations.append(
            "Public gathering context is active. "
            "Crowd density should be considered."
        )

    elif mode == "traffic":
        explanations.append(
            "Traffic monitoring context is active."
        )

    elif mode == "custom":
        explanations.append(
            "Custom monitoring context is active."
        )

    if crowd == "high":
        explanations.append(
            "High crowd density has been declared."
        )

    elif crowd == "medium":
        explanations.append(
            "Medium crowd density has been declared."
        )

    elif crowd == "low":
        explanations.append(
            "Low crowd density has been declared."
        )

    if lighting == "low":
        explanations.append(
            "Low lighting may reduce visual detection reliability."
        )

    elif lighting == "bright":
        explanations.append(
            "Bright lighting conditions have been declared."
        )

    valid_event = bool(
        isinstance(event_type, str) and event_type.strip()
    )

    if valid_event:
        explanations.append(
            "Detected event: "
            + event_type.strip()[:100]
            + ". Independent human review is required."
        )

    return {
        "context": context,
        "context_notes": explanations,
        "event_type": event_type if valid_event else None,
        "human_review_required": valid_event,
        "automatic_alert_suppression": False,
        "automatic_dispatch": False,
        "message": (
            "Scene context is supporting information only. "
            "It does not prove that an event is safe or dangerous, "
            "and it must never automatically suppress an alert."
        )
    }


def reset_scene_context():
    with context_lock:
        scene_context.clear()
        scene_context.update(DEFAULT_CONTEXT.copy())

    return get_scene_context()
