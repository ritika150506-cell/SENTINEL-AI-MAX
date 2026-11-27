
from datetime import datetime
import threading


context_lock = threading.Lock()

scene_context = {
    "event_mode": "normal",
    "event_name": "Normal Monitoring",
    "location": "Not specified",
    "crowd_level": "unknown",
    "lighting": "unknown",
    "notes": ""
}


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


def set_scene_context(data):
    if not isinstance(data, dict):
        raise ValueError("Context must be a dictionary.")

    event_mode = str(
        data.get("event_mode", "normal")
    ).lower()

    crowd_level = str(
        data.get("crowd_level", "unknown")
    ).lower()

    lighting = str(
        data.get("lighting", "unknown")
    ).lower()

    if event_mode not in EVENT_MODES:
        raise ValueError("Invalid event mode.")

    if crowd_level not in CROWD_LEVELS:
        raise ValueError("Invalid crowd level.")

    if lighting not in LIGHTING_LEVELS:
        raise ValueError("Invalid lighting level.")

    updated_context = {
        "event_mode": event_mode,
        "event_name": str(
            data.get("event_name", event_mode)
        )[:100],
        "location": str(
            data.get("location", "Not specified")
        )[:150],
        "crowd_level": crowd_level,
        "lighting": lighting,
        "notes": str(
            data.get("notes", "")
        )[:500],
        "updated_at": datetime.now().astimezone().isoformat()
    }

    with context_lock:
        scene_context.clear()
        scene_context.update(updated_context)

    return get_scene_context()


def get_scene_context():
    with context_lock:
        return scene_context.copy()


def assess_context(event_type=None):
    context = get_scene_context()

    explanations = []

    mode = context["event_mode"]
    crowd = context["crowd_level"]
    lighting = context["lighting"]

    if mode == "festival":
        explanations.append(
            "A festival context has been declared. "
            "Crowd activity may be expected."
        )

    elif mode == "sports_event":
        explanations.append(
            "A sports event context has been declared. "
            "Running and close interactions may be expected."
        )

    elif mode == "public_gathering":
        explanations.append(
            "A public gathering has been declared. "
            "Crowd density should be considered."
        )

    elif mode == "traffic":
        explanations.append(
            "Traffic monitoring context is active."
        )

    if crowd == "high":
        explanations.append(
            "High crowd density is declared."
        )

    elif crowd == "low":
        explanations.append(
            "Low crowd density is declared."
        )

    if lighting == "low":
        explanations.append(
            "Low lighting is declared. "
            "Visual detection confidence may be affected."
        )

    if event_type:
        explanations.append(
            "The detected event still requires independent review."
        )

    return {
        "context": context,
        "context_notes": explanations,
        "human_review_required": bool(event_type),
        "automatic_alert_suppression": False,
        "message": (
            "Context is additional information, not proof "
            "that an event is safe or dangerous."
        )
    }


def reset_scene_context():
    with context_lock:
        scene_context.clear()
        scene_context.update({
            "event_mode": "normal",
            "event_name": "Normal Monitoring",
            "location": "Not specified",
            "crowd_level": "unknown",
            "lighting": "unknown",
            "notes": ""
        })

    return get_scene_context()
