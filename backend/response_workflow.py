
from datetime import datetime
import threading


response_records = []
response_lock = threading.Lock()

ALLOWED_AGENCIES = {
    "POLICE",
    "FIRE",
    "HOSPITAL"
}

ALLOWED_STATUSES = {
    "PENDING_REVIEW",
    "APPROVED",
    "REJECTED",
    "COMPLETED"
}


def create_response(incident_id, agency, notes=""):
    agency = str(agency).upper()

    if agency not in ALLOWED_AGENCIES:
        raise ValueError("Invalid agency.")

    record = {
        "response_id": len(response_records) + 1,
        "incident_id": str(incident_id),
        "agency": agency,
        "status": "PENDING_REVIEW",
        "notes": str(notes)[:500],
        "reviewed_by": None,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    with response_lock:
        record["response_id"] = len(response_records) + 1
        response_records.append(record.copy())

    return record


def review_response(response_id, decision, reviewer, notes=""):
    decision = str(decision).upper()

    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Decision must be APPROVED or REJECTED.")

    if not str(reviewer).strip():
        raise ValueError("Reviewer name is required.")

    with response_lock:
        for record in response_records:
            if record["response_id"] == response_id:
                if record["status"] != "PENDING_REVIEW":
                    raise ValueError("This response has already been reviewed.")

                record["status"] = decision
                record["reviewed_by"] = str(reviewer)[:100]
                record["notes"] = str(notes)[:500]
                record["updated_at"] = datetime.now().isoformat()

                return record.copy()

    raise ValueError("Response record not found.")


def complete_response(response_id):
    with response_lock:
        for record in response_records:
            if record["response_id"] == response_id:
                if record["status"] != "APPROVED":
                    raise ValueError("Only approved responses can be completed.")

                record["status"] = "COMPLETED"
                record["updated_at"] = datetime.now().isoformat()

                return record.copy()

    raise ValueError("Response record not found.")


def get_responses():
    with response_lock:
        return [record.copy() for record in response_records]


def get_incident_responses(incident_id):
    with response_lock:
        return [
            record.copy()
            for record in response_records
            if record["incident_id"] == str(incident_id)
        ]
