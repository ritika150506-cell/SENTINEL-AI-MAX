
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import threading


FEEDBACK_FILE = Path(__file__).resolve().parent / "feedback_data.json"
TEMP_FILE = FEEDBACK_FILE.with_suffix(".tmp")

feedback_lock = threading.Lock()

ALLOWED_DECISIONS = {
    "correct_indicator",
    "false_alarm",
    "needs_review"
}


def current_timestamp():
    return datetime.now(timezone.utc).astimezone().isoformat()


def load_feedback():
    if not FEEDBACK_FILE.exists():
        return []

    try:
        with open(FEEDBACK_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            return []

        return data

    except (OSError, json.JSONDecodeError):
        return []


def write_feedback(records):
    with open(TEMP_FILE, "w", encoding="utf-8") as file:
        json.dump(records, file, indent=4, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())

    os.replace(TEMP_FILE, FEEDBACK_FILE)


def save_feedback(incident_id, decision, notes=""):
    decision = str(decision).strip().lower()

    if decision not in ALLOWED_DECISIONS:
        raise ValueError("Invalid feedback decision.")

    if incident_id is None:
        raise ValueError("Incident ID is required.")

    record = {
        "feedback_id": None,
        "incident_id": str(incident_id),
        "decision": decision,
        "notes": str(notes)[:500],
        "created_at": current_timestamp()
    }

    with feedback_lock:
        records = load_feedback()

        next_id = max(
            (item.get("feedback_id", 0) or 0 for item in records),
            default=0
        ) + 1

        record["feedback_id"] = next_id
        records.append(record)

        write_feedback(records)

    return record.copy()


def get_feedback():
    with feedback_lock:
        return [record.copy() for record in load_feedback()]


def get_feedback_for_incident(incident_id):
    with feedback_lock:
        records = load_feedback()

        return [
            record.copy()
            for record in records
            if record.get("incident_id") == str(incident_id)
        ]


def get_feedback_summary():
    records = get_feedback()

    summary = {
        "total": len(records),
        "correct_indicator": 0,
        "false_alarm": 0,
        "needs_review": 0
    }

    for record in records:
        decision = record.get("decision")

        if decision in summary:
            summary[decision] += 1

    summary["accuracy_rate"] = (
        round(
            summary["correct_indicator"] / summary["total"] * 100,
            2
        )
        if summary["total"] else 0
    )

    summary["false_alarm_rate"] = (
        round(
            summary["false_alarm"] / summary["total"] * 100,
            2
        )
        if summary["total"] else 0
    )

    return summary
