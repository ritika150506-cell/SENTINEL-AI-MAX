
from datetime import datetime, timezone
import uuid

def current_timestamp():
    return datetime.now(timezone.utc).astimezone().isoformat()

def safe_text(value, default="", limit=2000):
    if value is None:
        return default

    return str(value).strip()[:limit]

def generate_evidence_report(incident, context=None):
    if not isinstance(incident, dict):
        raise ValueError("Invalid incident data.")

    context = context if isinstance(context, dict) else {}

    incident_id = incident.get("id")

    if incident_id is None:
        incident_id = "UNKNOWN"

    track_ids = incident.get("track_ids", [])

    if not isinstance(track_ids, list):
        track_ids = []

    confidence = incident.get("confidence")

    try:
        confidence = (
            float(confidence)
            if confidence is not None
            else None
        )

        if confidence is not None and not 0 <= confidence <= 1:
            confidence = None

    except (TypeError, ValueError):
        confidence = None

    status = safe_text(
        incident.get("status"),
        "PENDING",
        50
    ).upper()

    priority = safe_text(
        incident.get("priority"),
        "UNKNOWN",
        50
    ).upper()

    report = {
        "report_id": f"REPORT-{incident_id}-{uuid.uuid4().hex[:8].upper()}",
        "report_version": "1.1",
        "generated_at": current_timestamp(),

        "incident": {
            "id": incident_id,
            "title": safe_text(
                incident.get("title"),
                "Untitled incident",
                200
            ),
            "description": safe_text(
                incident.get("description"),
                "",
                2000
            ),
            "event_type": safe_text(
                incident.get("event_type"),
                "unknown",
                100
            ),
            "priority": priority,
            "status": status,
            "created_at": incident.get("created_at"),
            "confidence": confidence,
            "confidence_unit": "0_to_1",
            "track_ids": track_ids[:30],
            "evidence": safe_text(
                incident.get("evidence"),
                "",
                2000
            )
        },

        "scene_context": {
            "event_mode": safe_text(
                context.get("event_mode"),
                "unknown",
                100
            ),
            "event_name": safe_text(
                context.get("event_name"),
                "",
                200
            ),
            "location": safe_text(
                context.get("location"),
                "",
                300
            ),
            "crowd_level": safe_text(
                context.get("crowd_level"),
                "unknown",
                100
            ),
            "lighting": safe_text(
                context.get("lighting"),
                "unknown",
                100
            ),
            "notes": safe_text(
                context.get("notes"),
                "",
                1000
            )
        },

        "evidence_summary": {
            "automated_indicator_recorded": True,
            "tracking_ids_available": bool(track_ids),
            "confidence_available": confidence is not None,
            "human_verification_recorded": status == "VERIFIED"
        },

        "review": {
            "human_review_required": status != "VERIFIED",
            "review_status": status,
            "confirmed_crime": False,
            "automatic_dispatch": False
        },

        "disclaimer": (
            "This report contains automated indicators and recorded "
            "information only. Detection confidence is not proof of an "
            "incident. It does not establish criminal activity or a "
            "person's intent. Human verification is required. This "
            "system does not automatically dispatch emergency services."
        )
    }

    return report