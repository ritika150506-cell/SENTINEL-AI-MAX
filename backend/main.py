
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from datetime import datetime

app = FastAPI(
    title="SENTINEL AI MAX",
    description="Intelligent Multi-Agency Emergency Response System",
    version="1.0"
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "uploads"
RESULTS_DIR = UPLOAD_DIR / "results"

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


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health():
    return {
        "status": "ONLINE",
        "system": "SENTINEL AI MAX",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/system/status")
def system_status():
    return {
        "system": "SENTINEL AI MAX",
        "backend": "ONLINE",
        "frontend": "CONNECTED",
        "ai_vision": "YOLO26",
        "object_tracking": "BYTETRACK",
        "risk_assessment": "CONNECTED",
        "emergency_response": "MANUAL CONFIRMATION REQUIRED"
    }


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
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        print("Detection error:", error)

        raise HTTPException(
            status_code=500,
            detail="Detection failed. Check the backend terminal."
        )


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

        return track_frame(image_bytes)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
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
