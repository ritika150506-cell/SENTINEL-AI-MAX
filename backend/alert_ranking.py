def rank_alert(event_type, confidence=0, risk_score=0):
    confidence = max(0, min(float(confidence or 0), 1))
    risk_score = max(0, min(float(risk_score or 0), 100))

    event_weights = {
        "possible_struggle": 35,
        "possible_fight": 30,
        "possible_following": 20,
        "possible_fall": 15,
        "weapon_detected": 40,
        "theft_indicator": 25,
        "loitering_indicator": 10
    }

    event_weight = event_weights.get(event_type, 10)

    score = (
        event_weight
        + confidence * 25
        + risk_score * 0.4
    )

    if score >= 75:
        priority = "CRITICAL"
    elif score >= 55:
        priority = "HIGH"
    elif score >= 30:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    return {
        "priority": priority,
        "ranking_score": round(min(score, 100), 2),
        "human_review_required": True,
        "event_type": event_type,
        "message": (
            "Priority is an automated review recommendation. "
            "A human must examine the footage before taking action."
        )
    }