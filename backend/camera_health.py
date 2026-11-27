
import time
import threading

camera_state = {
    "status": "OFFLINE",
    "connected": False,
    "last_frame_time": None,
    "frame_count": 0,
    "width": 0,
    "height": 0,
    "last_error": None
}

camera_lock = threading.Lock()

FRAME_TIMEOUT = 5


def record_camera_frame(width, height):
    with camera_lock:
        camera_state["status"] = "ONLINE"
        camera_state["connected"] = True
        camera_state["last_frame_time"] = time.time()
        camera_state["frame_count"] += 1
        camera_state["width"] = width
        camera_state["height"] = height
        camera_state["last_error"] = None


def record_camera_error(error):
    with camera_lock:
        camera_state["status"] = "ERROR"
        camera_state["connected"] = False
        camera_state["last_error"] = str(error)[:300]


def get_camera_status():
    with camera_lock:
        status = camera_state.copy()

    last_frame = status["last_frame_time"]

    if last_frame is None:
        status["status"] = "OFFLINE"
        status["connected"] = False

    elif time.time() - last_frame > FRAME_TIMEOUT:
        status["status"] = "NO_FRAME"
        status["connected"] = False

    status["seconds_since_last_frame"] = (
        round(time.time() - last_frame, 1)
        if last_frame is not None
        else None
    )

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
