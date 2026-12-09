
EVENT_WEIGHTS = {
    "possible_struggle": 35,
    "possible_fight": 30,
    "possible_following": 20,
    "possible_night_following": 25,
    "possible_fall": 15,
    "person_down": 25,
    "fire": 40,
    "smoke": 25,
    "weapon_detected": 40,
    "theft_indicator": 25,
    "loitering_indicator": 10,
    "restricted_zone_presence": 20,
    "vehicle_collision": 35
}


def validate_number(value, field_name, minimum, maximum):
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        raise ValueError(
            f"{field_name} must be a valid number."
        )

    if not minimum <= number <= maximum:
        raise ValueError(
            f"{field_name} must be between {minimum} and {maximum}."
        )

    return number


def rank_alert(event_type, confidence=0, risk_score=0):
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValueError("Event type is required.")

    event_type = event_type.strip().lower()

    confidence = validate_number(
        confidence,
        "Confidence",
        0,
        1
    )

    risk_score = validate_number(
        risk_score,
        "Risk score",
        0,
        100
    )

    event_weight = EVENT_WEIGHTS.get(event_type, 10)

    score = (
        event_weight
        + confidence * 25
        + risk_score * 0.4
    )

    score = round(min(score, 100), 2)

    if score >= 75:
        priority = "CRITICAL"
        explanation = "High combined event weight and risk indicators."
    elif score >= 55:
        priority = "HIGH"
        explanation = "Elevated indicators require prompt human review."
    elif score >= 30:
        priority = "MEDIUM"
        explanation = "Indicators require examination."
    else:
        priority = "LOW"
        explanation = "Lower automated review priority."

    return {
        "priority": priority,
        "ranking_score": score,
        "event_type": event_type,
        "event_weight": event_weight,
        "confidence": confidence,
        "risk_score": risk_score,
        "explanation": explanation,
        "human_review_required": True,
        "automatic_dispatch": False,
        "message": (
            "This ranking is an automated review recommendation, "
            "not proof of an incident. A human must examine the "
            "available evidence before taking action."
        )
    }
