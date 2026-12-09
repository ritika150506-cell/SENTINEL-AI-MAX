
import time
import threading


camera_lock = threading.Lock()

FRAME_TIMEOUT = 5

camera_state = {
    "status": "OFFLINE",
    "connected": False,
    "last_frame_time": None,
    "frame_count": 0,
    "width": 0,
    "height": 0,
    "last_error": None
}


def record_camera_frame(width, height):
    try:
        width = int(width)
        height = int(height)

        if width <= 0 or height <= 0:
            raise ValueError("Invalid camera frame dimensions.")

    except (TypeError, ValueError):
        record_camera_error("Invalid camera frame dimensions.")
        return

    with camera_lock:
        camera_state["status"] = "ONLINE"
        camera_state["connected"] = True
        camera_state["last_frame_time"] = time.time()
        camera_state["frame_count"] += 1
        camera_state["width"] = width
        camera_state["height"] = height
        camera_state["last_error"] = None


def record_camera_error(error):
    error_message = str(error).strip()[:300]

    with camera_lock:
        camera_state["status"] = "ERROR"
        camera_state["connected"] = False
        camera_state["last_error"] = (
            error_message or "Unknown camera error."
        )


def get_camera_status():
    current_time = time.time()

    with camera_lock:
        status = camera_state.copy()

    last_frame = status["last_frame_time"]

    if last_frame is None:
        status["status"] = "OFFLINE"
        status["connected"] = False
        seconds_since_last_frame = None

    else:
        seconds_since_last_frame = max(
            0,
            round(current_time - last_frame, 1)
        )

        if seconds_since_last_frame > FRAME_TIMEOUT:
            status["status"] = "NO_FRAME"
            status["connected"] = False

        elif status["status"] != "ERROR":
            status["status"] = "ONLINE"
            status["connected"] = True

    status["seconds_since_last_frame"] = seconds_since_last_frame

    status["frame_timeout_seconds"] = FRAME_TIMEOUT

    return status


def reset_camera_health():
    with camera_lock:
        camera_state.update({
            "status": "OFFLINE",
            "connected": False,
            "last_frame_time": None,
            "frame_count": 0,
            "width": 0,
            "height": 0,
            "last_error": None
        })

    return get_camera_status()
