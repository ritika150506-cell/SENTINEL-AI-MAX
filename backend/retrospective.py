
from collections import Counter
from datetime import datetime, timezone


def analyse_incident_history(incidents):
    if not isinstance(incidents, list):
        incidents = []

    event_counts = Counter()
    priority_counts = Counter()
    status_counts = Counter()
    track_counts = Counter()
    daily_counts = Counter()

    valid_incidents = 0
    high_priority_count = 0
    human_review_count = 0

    for incident in incidents:
        if not isinstance(incident, dict):
            continue

        valid_incidents += 1

        event_type = str(
            incident.get("event_type") or "unknown"
        ).lower()

        priority = str(
            incident.get("priority") or "UNKNOWN"
        ).upper()

        status = str(
            incident.get("status") or "PENDING"
        ).upper()

        event_counts[event_type] += 1
        priority_counts[priority] += 1
        status_counts[status] += 1

        if priority in {"HIGH", "CRITICAL"}:
            high_priority_count += 1

        if status != "VERIFIED":
            human_review_count += 1

        created_at = incident.get("created_at")

        if isinstance(created_at, str) and created_at:
            try:
                incident_date = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                ).date().isoformat()

                daily_counts[incident_date] += 1

            except ValueError:
                pass

        track_ids = incident.get("track_ids", [])

        if isinstance(track_ids, list):
            for track_id in track_ids:
                if track_id is not None:
                    track_counts[str(track_id)] += 1

    repeated_events = [
        {
            "event_type": event,
            "count": count
        }
        for event, count in event_counts.most_common()
        if count > 1
    ]

    repeated_tracks = [
        {
            "track_id": track_id,
            "count": count
        }
        for track_id, count in track_counts.most_common()
        if count > 1
    ]

    most_common_event = (
        event_counts.most_common(1)[0][0]
        if event_counts else None
    )

    return {
        "total_incidents": valid_incidents,
        "event_summary": dict(event_counts),
        "priority_summary": dict(priority_counts),
        "status_summary": dict(status_counts),

        "daily_incident_summary": [
            {
                "date": date,
                "count": count
            }
            for date, count in sorted(daily_counts.items())
        ],

        "repeated_events": repeated_events,
        "repeated_track_ids": repeated_tracks,

        "high_priority_incidents": high_priority_count,
        "human_review_pending": human_review_count,
        "most_common_event": most_common_event,

        "generated_at": datetime.now(
            timezone.utc
        ).astimezone().isoformat(),

        "note": (
            "Historical statistics describe stored system indicators "
            "only. Repeated events or tracking IDs do not prove "
            "suspicious activity, identity, or criminal intent. "
            "Human verification is required."
        )
    }
