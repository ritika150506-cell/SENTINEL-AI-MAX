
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
    if score >= 85:
        return "CRITICAL"
    elif score >= 65:
        return "HIGH"
    elif score >= 40:
        return "MEDIUM"
    else:
        return "LOW"


def assess_scene(detections=None, event_signals=None):
    detections = detections or []
    event_signals = event_signals or []

    score = 0
    reasons = []

    for signal in event_signals:
        if not isinstance(signal, dict):
            continue

        event_type = signal.get("type")
        confidence = signal.get("confidence", 0)

        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            continue

        if not 0 <= confidence <= 1:
            continue

        if event_type not in EVENT_RULES:
            continue

        rule = EVENT_RULES[event_type]

        if confidence < rule["min_confidence"]:
            continue

        score = max(score, rule["score"])

        reasons.append(
            f'{rule["label"]} '
            f'({confidence * 100:.1f}% confidence)'
        )

    priority = get_priority(score)

    if not reasons:
        reasons.append(
            "No validated emergency event signal received. "
            "Ordinary object detections are not evidence of danger."
        )

    return {
        "review_priority": priority,
        "risk_score": score,
        "reasons": reasons,
        "detected_objects": len(detections),
        "human_review_required": priority != "LOW",
        "automatic_dispatch": False
    }
