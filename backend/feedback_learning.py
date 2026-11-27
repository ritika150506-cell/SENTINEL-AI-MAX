from datetime import datetime
from pathlib import Path
import json
import threading


FEEDBACK_FILE = (
    Path(__file__).resolve().parent
    / "feedback_data.json"
)

feedback_lock = threading.Lock()


def load_feedback():
    if not FEEDBACK_FILE.exists():
        return []

    try:
        with open(FEEDBACK_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, list) else []

    except (OSError, json.JSONDecodeError):
        return []


def save_feedback(incident_id, decision, notes=""):
    allowed_decisions = {
        "correct_indicator",
        "false_alarm",
        "needs_review"
    }

    if decision not in allowed_decisions:
        raise ValueError("Invalid feedback decision.")

    record = {
        "incident_id": str(incident_id),
        "decision": decision,
        "notes": str(notes)[:500],
        "created_at": datetime.now().isoformat()
    }

    with feedback_lock:
        records = load_feedback()
        records.append(record)

        with open(FEEDBACK_FILE, "w", encoding="utf-8") as file:
            json.dump(records, file, indent=4)

    return record


def get_feedback():
    with feedback_lock:
        return load_feedback()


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

    return summary