
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from datetime import datetime
import sqlite3
import json
import cv2
import numpy as np

app = FastAPI(
    title="SENTINEL AI MAX",
    description="Intelligent Multi-Agency Emergency Response System",
    version="1.0"
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "uploads"
RESULTS_DIR = UPLOAD_DIR / "results"
DATABASE_PATH = BASE_DIR / "sentinel_incidents.db"

UPLOAD_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

if not FRONTEND_DIR.exists():
    raise RuntimeError("Frontend folder not found!")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# DATABASE

def get_database():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialise_database():
    with get_database() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                event_type TEXT NOT NULL DEFAULT 'review_required',
                confidence REAL,
                track_ids TEXT NOT NULL DEFAULT '[]',
                evidence TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)


initialise_database()


def incident_to_dict(row):
    item = dict(row)

    try:
        item["track_ids"] = json.loads(item.get("track_ids") or "[]")
    except (TypeError, ValueError):
        item["track_ids"] = []

    try:
        item["time"] = datetime.fromisoformat(
            item["created_at"]
        ).astimezone().strftime("%H:%M:%S")
    except (TypeError, ValueError):
        item["time"] = "Unknown"

    return item


# HOME AND SYSTEM STATUS

@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health():
    return {
        "status": "ONLINE",
        "system": "SENTINEL AI MAX",
        "timestamp": datetime.now().astimezone().isoformat()
    }


@app.get("/system/status")
def system_status():
    return {
        "system": "SENTINEL AI MAX",
        "backend": "ONLINE",
        "frontend": "CONNECTED",
        "ai_vision": "YOLO26 CONFIGURED",
        "object_tracking": "BYTETRACK CONFIGURED",
        "risk_assessment": "AVAILABLE",
        "incident_history": "SQLITE CONNECTED",
        "restricted_zones": "AVAILABLE",
        "camera_health": "AVAILABLE",
        "context_engine": "AVAILABLE",
        "alert_ranking": "AVAILABLE",
        "retrospective_analysis": "AVAILABLE",
        "feedback_learning": "AVAILABLE",
        "evidence_reports": "AVAILABLE",
        "response_workflow": "AVAILABLE",
        "emergency_response": "MANUAL CONFIRMATION REQUIRED",
        "safety_notice": "AI indicators require human verification."
    }


# CAMERA HEALTH

@app.get("/camera-health")
def camera_health():
    try:
        from backend.camera_health import get_camera_status

        return {
            "status": "success",
            "camera": get_camera_status()
        }

    except Exception as error:
        print("Camera health error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read camera health."
        )


@app.post("/camera-health/reset")
def reset_camera_health_endpoint():
    try:
        from backend.camera_health import reset_camera_health

        reset_camera_health()

        return {
            "status": "success",
            "message": "Camera health status reset."
        }

    except Exception as error:
        print("Camera health reset error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not reset camera health."
        )


# RESTRICTED ZONES

@app.get("/zones")
def get_zones():
    try:
        from backend.zone_analysis import get_monitoring_zones

        return {
            "status": "success",
            "zones": get_monitoring_zones()
        }

    except Exception as error:
        print("Zone reading error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read monitoring zones."
        )


@app.post("/zones")
def configure_zones(payload: dict = Body(...)):
    try:
        from backend.zone_analysis import set_monitoring_zones

        zones = payload.get("zones", [])

        if not isinstance(zones, list):
            raise HTTPException(
                status_code=400,
                detail="Zones must be a list."
            )

        validated_zones = set_monitoring_zones(zones)

        return {
            "status": "success",
            "message": "Monitoring zones updated.",
            "zones": validated_zones
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Zone configuration error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not configure monitoring zones."
        )


@app.delete("/zones")
def clear_zones():
    try:
        from backend.zone_analysis import set_monitoring_zones

        set_monitoring_zones([])

        return {
            "status": "success",
            "message": "All monitoring zones cleared."
        }

    except Exception as error:
        print("Zone clearing error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not clear monitoring zones."
        )


# CONTEXT AWARENESS ENGINE

@app.get("/context")
def get_context():
    try:
        from backend.context_engine import get_scene_context

        return {
            "status": "success",
            **get_scene_context()
        }

    except Exception as error:
        print("Context reading error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read scene context."
        )


@app.post("/context")
def update_context(payload: dict = Body(...)):
    try:
        from backend.context_engine import set_scene_context

        context = set_scene_context(payload)

        return {
            "status": "success",
            "message": "Scene context updated.",
            "context": context
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Context update error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not update scene context."
        )


@app.post("/context/reset")
def reset_context():
    try:
        from backend.context_engine import reset_scene_context

        context = reset_scene_context()

        return {
            "status": "success",
            "message": "Scene context reset.",
            "context": context
        }

    except Exception as error:
        print("Context reset error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not reset scene context."
        )


@app.post("/context/assess")
def assess_context_endpoint(payload: dict = Body(default={})):
    try:
        from backend.context_engine import assess_context

        event_type = payload.get("event_type")

        if event_type is not None and not isinstance(event_type, str):
            raise HTTPException(
                status_code=400,
                detail="Event type must be text."
            )

        return {
            "status": "success",
            **assess_context(event_type)
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Context assessment error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not assess scene context."
        )


# INCIDENT HISTORY

@app.get("/incidents")
def get_incidents():
    with get_database() as connection:
        rows = connection.execute(
            "SELECT * FROM incidents ORDER BY id DESC LIMIT 100"
        ).fetchall()

    return [incident_to_dict(row) for row in rows]


@app.post("/incidents")
def create_incident(payload: dict = Body(...)):
    title = str(
        payload.get("title", "Incident review")
    )[:200]

    description = str(
        payload.get("description", "Review required")
    )[:2000]

    priority = str(payload.get("priority", "MEDIUM")).upper()
    status = str(payload.get("status", "PENDING")).upper()
    event_type = str(payload.get("event_type", "review_required"))[:100]
    evidence = str(payload.get("evidence", ""))[:2000]

    confidence = payload.get("confidence")
    track_ids = payload.get("track_ids", [])

    if priority not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        priority = "MEDIUM"

    if status not in {"PENDING", "VERIFIED"}:
        status = "PENDING"

    if not isinstance(track_ids, list):
        track_ids = []

    try:
        confidence = float(confidence) if confidence is not None else None

        if confidence is not None and not 0 <= confidence <= 1:
            confidence = None

    except (TypeError, ValueError):
        confidence = None

    created_at = datetime.now().astimezone().isoformat()

    with get_database() as connection:
        cursor = connection.execute(
            """
            INSERT INTO incidents
            (
                title, description, priority, status,
                event_type, confidence, track_ids,
                evidence, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                description,
                priority,
                status,
                event_type,
                confidence,
                json.dumps(track_ids[:30]),
                evidence,
                created_at
            )
        )

        row = connection.execute(
            "SELECT * FROM incidents WHERE id = ?",
            (cursor.lastrowid,)
        ).fetchone()

    return incident_to_dict(row)


@app.patch("/incidents/{incident_id}")
def update_incident(
    incident_id: int,
    payload: dict = Body(...)
):
    status = str(payload.get("status", "")).upper()

    if status not in {"PENDING", "VERIFIED"}:
        raise HTTPException(
            status_code=400,
            detail="Status must be PENDING or VERIFIED."
        )

    with get_database() as connection:
        cursor = connection.execute(
            "UPDATE incidents SET status = ? WHERE id = ?",
            (status, incident_id)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        row = connection.execute(
            "SELECT * FROM incidents WHERE id = ?",
            (incident_id,)
        ).fetchone()

    return incident_to_dict(row)


@app.delete("/incidents/{incident_id}")
def delete_incident(incident_id: int):
    with get_database() as connection:
        cursor = connection.execute(
            "DELETE FROM incidents WHERE id = ?",
            (incident_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

    return {
        "status": "success",
        "message": "Incident removed from history."
    }


@app.delete("/incidents")
def clear_incidents():
    with get_database() as connection:
        connection.execute("DELETE FROM incidents")

    return {
        "status": "success",
        "message": "Incident history cleared."
    }


# SMART ALERT RANKING

@app.post("/alerts/rank")
def rank_alert_endpoint(payload: dict = Body(...)):
    try:
        from backend.alert_ranking import rank_alert

        event_type = payload.get("event_type", "unknown")
        confidence = payload.get("confidence", 0)
        risk_score = payload.get("risk_score", 0)

        result = rank_alert(
            event_type=event_type,
            confidence=confidence,
            risk_score=risk_score
        )

        return {
            "status": "success",
            **result
        }

    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Alert ranking error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not rank alert."
        )


# RETROSPECTIVE ANALYSIS

@app.get("/retrospective")
def retrospective_analysis():
    try:
        from backend.retrospective import analyse_incident_history

        with get_database() as connection:
            rows = connection.execute(
                "SELECT * FROM incidents ORDER BY id DESC"
            ).fetchall()

        incident_records = [
            incident_to_dict(row)
            for row in rows
        ]

        result = analyse_incident_history(incident_records)

        return {
            "status": "success",
            **result
        }

    except Exception as error:
        print("Retrospective analysis error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not analyse incident history."
        )


# HUMAN FEEDBACK

@app.post("/feedback")
def submit_feedback(payload: dict = Body(...)):
    try:
        from backend.feedback_learning import save_feedback

        incident_id = payload.get("incident_id")
        decision = payload.get("decision")
        notes = payload.get("notes", "")

        if incident_id is None:
            raise HTTPException(
                status_code=400,
                detail="Incident ID is required."
            )

        if not isinstance(decision, str):
            raise HTTPException(
                status_code=400,
                detail="Feedback decision is required."
            )

        with get_database() as connection:
            incident = connection.execute(
                "SELECT id FROM incidents WHERE id = ?",
                (incident_id,)
            ).fetchone()

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        record = save_feedback(
            incident_id=incident_id,
            decision=decision,
            notes=notes
        )

        return {
            "status": "success",
            "message": "Human feedback saved.",
            "feedback": record
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Feedback error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not save feedback."
        )


@app.get("/feedback")
def read_feedback():
    try:
        from backend.feedback_learning import get_feedback

        return {
            "status": "success",
            "feedback": get_feedback()
        }

    except Exception as error:
        print("Feedback reading error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read feedback."
        )


@app.get("/feedback/summary")
def feedback_summary():
    try:
        from backend.feedback_learning import get_feedback_summary

        return {
            "status": "success",
            "summary": get_feedback_summary()
        }

    except Exception as error:
        print("Feedback summary error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not create feedback summary."
        )


# EVIDENCE REPORT

@app.get("/incidents/{incident_id}/evidence-report")
def incident_evidence_report(incident_id: int):
    try:
        from backend.evidence_report import generate_evidence_report
        from backend.context_engine import get_scene_context

        with get_database() as connection:
            row = connection.execute(
                "SELECT * FROM incidents WHERE id = ?",
                (incident_id,)
            ).fetchone()

        if row is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        incident = incident_to_dict(row)
        context = get_scene_context()

        report = generate_evidence_report(
            incident=incident,
            context=context
        )

        return {
            "status": "success",
            "report": report
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Evidence report error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not generate evidence report."
        )


# SIMULATED MULTI-AGENCY RESPONSE WORKFLOW

@app.post("/responses")
def create_response_endpoint(payload: dict = Body(...)):
    try:
        from backend.response_workflow import create_response

        incident_id = payload.get("incident_id")
        agency = payload.get("agency")
        notes = payload.get("notes", "")

        if incident_id is None:
            raise HTTPException(
                status_code=400,
                detail="Incident ID is required."
            )

        if not isinstance(agency, str):
            raise HTTPException(
                status_code=400,
                detail="Agency must be POLICE, FIRE, or HOSPITAL."
            )

        with get_database() as connection:
            incident = connection.execute(
                "SELECT id FROM incidents WHERE id = ?",
                (incident_id,)
            ).fetchone()

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        record = create_response(
            incident_id=incident_id,
            agency=agency,
            notes=notes
        )

        return {
            "status": "success",
            "message": "Simulated response request created. Human review is required.",
            "response": record
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Response creation error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not create response request."
        )


@app.get("/responses")
def get_all_responses():
    try:
        from backend.response_workflow import get_responses

        return {
            "status": "success",
            "responses": get_responses()
        }

    except Exception as error:
        print("Response reading error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read response requests."
        )


@app.get("/incidents/{incident_id}/responses")
def get_incident_responses_endpoint(incident_id: int):
    try:
        from backend.response_workflow import get_incident_responses

        with get_database() as connection:
            incident = connection.execute(
                "SELECT id FROM incidents WHERE id = ?",
                (incident_id,)
            ).fetchone()

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        return {
            "status": "success",
            "responses": get_incident_responses(incident_id)
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Incident response reading error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not read incident responses."
        )


@app.post("/responses/{response_id}/review")
def review_response_endpoint(
    response_id: int,
    payload: dict = Body(...)
):
    try:
        from backend.response_workflow import review_response

        decision = payload.get("decision")
        reviewer = payload.get("reviewer")
        notes = payload.get("notes", "")

        if not isinstance(decision, str):
            raise HTTPException(
                status_code=400,
                detail="Decision must be APPROVED or REJECTED."
            )

        if not isinstance(reviewer, str) or not reviewer.strip():
            raise HTTPException(
                status_code=400,
                detail="Reviewer name is required."
            )

        record = review_response(
            response_id=response_id,
            decision=decision,
            reviewer=reviewer,
            notes=notes
        )

        return {
            "status": "success",
            "message": "Response request reviewed.",
            "response": record
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Response review error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not review response request."
        )


@app.post("/responses/{response_id}/complete")
def complete_response_endpoint(response_id: int):
    try:
        from backend.response_workflow import complete_response

        record = complete_response(response_id)

        return {
            "status": "success",
            "message": "Approved simulated response marked as completed.",
            "response": record
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Response completion error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not complete response request."
        )


# IMAGE DETECTION

@app.post("/detect")
async def detect(file: UploadFile = File(...)):
    allowed_types = {
        "image/jpeg",
        "image/png",
        "image/webp"
    }

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG or WEBP image."
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="The uploaded image is empty."
        )

    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Image must be under 10 MB."
        )

    try:
        from backend.detector import detect_image

        result = detect_image(image_bytes)

        return {
            "status": "success",
            "message": "Image detection completed",
            **result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Detection error:", error)

        raise HTTPException(
            status_code=500,
            detail="Detection failed. Check the backend terminal."
        )


# OBJECT TRACKING

@app.post("/track-frame")
async def track_camera_frame(file: UploadFile = File(...)):
    allowed_types = {
        "image/jpeg",
        "image/png",
        "image/webp"
    }

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid camera frame format."
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty camera frame."
        )

    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Camera frame is too large."
        )

    try:
        from backend.detector import track_frame
        from backend.camera_health import record_camera_frame

        frame_array = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)

        if frame is None:
            raise ValueError("Could not decode camera frame.")

        height, width = frame.shape[:2]

        result = track_frame(image_bytes)

        record_camera_frame(width, height)

        return result

    except ValueError as error:
        try:
            from backend.camera_health import record_camera_error
            record_camera_error(error)
        except Exception:
            pass

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        try:
            from backend.camera_health import record_camera_error
            record_camera_error(error)
        except Exception:
            pass

        print("Tracking error:", error)

        raise HTTPException(
            status_code=500,
            detail="Tracking failed. Check the backend terminal."
        )


@app.post("/track-reset")
def reset_tracking():
    try:
        from backend.detector import reset_tracker

        reset_tracker()

        return {
            "status": "success",
            "message": "Tracking session reset"
        }

    except Exception as error:
        print("Reset error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not reset tracking."
        )


# RISK ASSESSMENT

@app.post("/risk-assessment")
def risk_assessment(payload: dict = Body(...)):
    try:
        from backend.risk_engine import assess_scene

        detections = payload.get("detections", [])
        event_signals = payload.get("event_signals", [])

        if not isinstance(detections, list):
            raise HTTPException(
                status_code=400,
                detail="Detections must be a list."
            )

        if not isinstance(event_signals, list):
            raise HTTPException(
                status_code=400,
                detail="Event signals must be a list."
            )

        result = assess_scene(
            detections=detections,
            event_signals=event_signals
        )

        return {
            "status": "success",
            "system": "SENTINEL AI MAX",
            **result
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Risk assessment error:", error)

        raise HTTPException(
            status_code=500,
            detail="Risk assessment failed."
        )


# FRONTEND FILES

app.mount(
    "/results",
    StaticFiles(directory=str(RESULTS_DIR)),
    name="results"
)

app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIR), html=True),
    name="frontend"
)
