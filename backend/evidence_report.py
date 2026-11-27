
from datetime import datetime


def generate_evidence_report(incident, context=None):
    if not isinstance(incident, dict):
        raise ValueError("Invalid incident data.")

    context = context if isinstance(context, dict) else {}

    report = {
        "report_id": f"REPORT-{incident.get('id', 'UNKNOWN')}",
        "generated_at": datetime.now().isoformat(),
        "incident": {
            "id": incident.get("id"),
            "title": incident.get("title", "Untitled incident"),
            "description": incident.get("description", ""),
            "event_type": incident.get("event_type", "unknown"),
            "priority": incident.get("priority", "UNKNOWN"),
            "status": incident.get("status", "PENDING"),
            "created_at": incident.get("created_at"),
            "confidence": incident.get("confidence"),
            "track_ids": incident.get("track_ids", []),
            "evidence": incident.get("evidence", "")
        },
        "scene_context": {
            "event_mode": context.get("event_mode", "unknown"),
            "event_name": context.get("event_name", ""),
            "location": context.get("location", ""),
            "crowd_level": context.get("crowd_level", "unknown"),
            "lighting": context.get("lighting", "unknown"),
            "notes": context.get("notes", "")
        },
        "review": {
            "human_review_required": True,
            "review_status": incident.get("status", "PENDING"),
            "confirmed_crime": False
        },
        "disclaimer": (
            "This report contains automated indicators and recorded "
            "information only. It does not establish criminal activity "
            "or a person's intent. Human verification is required."
        )
    }

    return report
