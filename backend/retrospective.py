from collections import Counter
from datetime import datetime


def analyse_incident_history(incidents):
    if not isinstance(incidents, list):
        incidents = []

    event_counts = Counter()
    priority_counts = Counter()
    track_counts = Counter()

    for incident in incidents:
        if not isinstance(incident, dict):
            continue

        event_type = incident.get(
            "event_type",
            "unknown"
        )

        priority = incident.get(
            "priority",
            "UNKNOWN"
        )

        event_counts[event_type] += 1
        priority_counts[priority] += 1

        track_ids = incident.get("track_ids", [])

        if isinstance(track_ids, list):
            for track_id in track_ids:
                track_counts[str(track_id)] += 1

    repeated_events = [
        {
            "event_type": event,
            "count": count
        }
        for event, count in event_counts.items()
        if count > 1
    ]

    repeated_tracks = [
        {
            "track_id": track_id,
            "count": count
        }
        for track_id, count in track_counts.items()
        if count > 1
    ]

    return {
        "total_incidents": sum(event_counts.values()),
        "event_summary": dict(event_counts),
        "priority_summary": dict(priority_counts),
        "repeated_events": repeated_events,
        "repeated_track_ids": repeated_tracks,
        "generated_at": datetime.now().isoformat(),
        "note": (
            "Repeated indicators are only patterns in stored records. "
            "They do not prove suspicious activity or a person's intent. "
            "Human review is required."
        )
    }