
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "sentinel_incidents.db"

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


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialise_response_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS responses (
                response_id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                agency TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
                notes TEXT NOT NULL DEFAULT '',
                reviewed_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


initialise_response_database()


def response_to_dict(row):
    return dict(row)


def create_response(incident_id, agency, notes=""):
    agency = str(agency).strip().upper()

    if agency not in ALLOWED_AGENCIES:
        raise ValueError("Invalid agency.")

    if incident_id is None:
        raise ValueError("Incident ID is required.")

    now = datetime.now(timezone.utc).astimezone().isoformat()

    with response_lock:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO responses
                (incident_id, agency, status, notes, reviewed_by,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(incident_id),
                    agency,
                    "PENDING_REVIEW",
                    str(notes)[:500],
                    None,
                    now,
                    now
                )
            )

            row = connection.execute(
                "SELECT * FROM responses WHERE response_id = ?",
                (cursor.lastrowid,)
            ).fetchone()

    return response_to_dict(row)


def review_response(response_id, decision, reviewer, notes=""):
    decision = str(decision).strip().upper()
    reviewer = str(reviewer).strip()

    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Decision must be APPROVED or REJECTED.")

    if not reviewer:
        raise ValueError("Reviewer name is required.")

    now = datetime.now(timezone.utc).astimezone().isoformat()

    with response_lock:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT * FROM responses WHERE response_id = ?",
                (response_id,)
            ).fetchone()

            if row is None:
                raise ValueError("Response record not found.")

            if row["status"] != "PENDING_REVIEW":
                raise ValueError("This response has already been reviewed.")

            connection.execute(
                """
                UPDATE responses
                SET status = ?, reviewed_by = ?, notes = ?, updated_at = ?
                WHERE response_id = ?
                """,
                (
                    decision,
                    reviewer[:100],
                    str(notes)[:500],
                    now,
                    response_id
                )
            )

            updated_row = connection.execute(
                "SELECT * FROM responses WHERE response_id = ?",
                (response_id,)
            ).fetchone()

    return response_to_dict(updated_row)


def complete_response(response_id):
    now = datetime.now(timezone.utc).astimezone().isoformat()

    with response_lock:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT * FROM responses WHERE response_id = ?",
                (response_id,)
            ).fetchone()

            if row is None:
                raise ValueError("Response record not found.")

            if row["status"] != "APPROVED":
                raise ValueError(
                    "Only approved responses can be completed."
                )

            connection.execute(
                """
                UPDATE responses
                SET status = ?, updated_at = ?
                WHERE response_id = ?
                """,
                ("COMPLETED", now, response_id)
            )

            updated_row = connection.execute(
                "SELECT * FROM responses WHERE response_id = ?",
                (response_id,)
            ).fetchone()

    return response_to_dict(updated_row)


def get_responses():
    with response_lock:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM responses ORDER BY response_id DESC"
            ).fetchall()

    return [response_to_dict(row) for row in rows]


def get_incident_responses(incident_id):
    with response_lock:
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM responses
                WHERE incident_id = ?
                ORDER BY response_id DESC
                """,
                (str(incident_id),)
            ).fetchall()

    return [response_to_dict(row) for row in rows]
