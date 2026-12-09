
PRIORITY_LEVELS = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
    "CRITICAL": 3
}


EVENT_RULES = {
    "fire": {
        "score": 90,
        "label": "Possible fire event",
        "min_confidence": 0.70
    },
    "smoke": {
        "score": 70,
        "label": "Possible smoke event",
        "min_confidence": 0.70
    },
    "person_down": {
        "score": 70,
        "label": "Possible person-down event",
        "min_confidence": 0.70
    },
    "fall": {
        "score": 50,
        "label": "Possible fall event",
        "min_confidence": 0.70
    },
    "possible_fall": {
        "score": 50,
        "label": "Possible fall detected - needs review",
        "min_confidence": 0.45
    },
    "possible_fight": {
        "score": 75,
        "label": "Possible physical fight - human review required",
        "min_confidence": 0.50
    },
    "possible_struggle": {
        "score": 75,
        "label": "Possible struggle or forced movement - human review required",
        "min_confidence": 0.50
    },
    "possible_night_following": {
        "score": 55,
        "label": "Possible following in low-light conditions",
        "min_confidence": 0.50
    },
    "restricted_zone_presence": {
        "score": 50,
        "label": "Possible restricted-zone presence",
        "min_confidence": 0.50
    },
    "vehicle_collision": {
        "score": 80,
        "label": "Possible vehicle collision",
        "min_confidence": 0.70
    }
}


def get_priority(score):
    try:
        score = float(score)
    except (TypeError, ValueError):
        score = 0

    if score >= 85:
        return "CRITICAL"

    elif score >= 65:
        return "HIGH"

    elif score >= 40:
        return "MEDIUM"

    return "LOW"


def assess_scene(detections=None, event_signals=None):
    if not isinstance(detections, list):
        detections = []

    if not isinstance(event_signals, list):
        event_signals = []

    score = 0
    reasons = []
    accepted_events = []
    ignored_events = []

    for signal in event_signals:

        if not isinstance(signal, dict):
            ignored_events.append("Invalid event signal")
            continue

        event_type = signal.get("type")

        if not isinstance(event_type, str):
            ignored_events.append("Missing event type")
            continue

        event_type = event_type.strip().lower()

        if event_type not in EVENT_RULES:
            ignored_events.append(
                f"Unrecognized event type: {event_type[:100]}"
            )
            continue

        try:
            confidence = float(signal.get("confidence", 0))
        except (TypeError, ValueError):
            ignored_events.append(
                f"Invalid confidence for {event_type}"
            )
            continue

        if not 0 <= confidence <= 1:
            ignored_events.append(
                f"Out-of-range confidence for {event_type}"
            )
            continue

        rule = EVENT_RULES[event_type]

        if confidence < rule["min_confidence"]:
            ignored_events.append(
                f"{event_type} did not meet its confidence threshold"
            )
            continue

        accepted_events.append({
            "event_type": event_type,
            "confidence": round(confidence, 3),
            "event_score": rule["score"]
        })

        score = max(score, rule["score"])

        reasons.append(
            f'{rule["label"]} '
            f'({confidence * 100:.1f}% confidence)'
        )

    score = min(100, max(0, score))
    priority = get_priority(score)

    if not reasons:
        reasons.append(
            "No event signal met the configured assessment threshold. "
            "Ordinary object detections are not evidence of danger."
        )

    return {
        "review_priority": priority,
        "risk_score": score,
        "reasons": reasons,
        "detected_objects": len(detections),
        "accepted_events": accepted_events,
        "ignored_events": ignored_events,
        "human_review_required": priority != "LOW",
        "automatic_dispatch": False,
        "message": (
            "This is an automated risk indicator, not confirmation "
            "of an emergency. Human verification is required."
        )
    }
