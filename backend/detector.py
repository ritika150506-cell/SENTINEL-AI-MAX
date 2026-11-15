
from ultralytics import YOLO
import cv2
import numpy as np
import threading
import uuid
from pathlib import Path

model = None
model_lock = threading.RLock()

CONFIDENCE_THRESHOLD = 0.35
IMAGE_SIZE = 960


def get_model():
    global model

    with model_lock:
        if model is None:
            print("Loading YOLO26 model...")
            model = YOLO("yolo26n.pt")
            print("YOLO26 model loaded!")

    return model


def decode_image(image_bytes):
    image_array = np.frombuffer(image_bytes, np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("Invalid image file.")

    return image


def extract_detections(results, yolo):
    detections = []

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            detections.append({
                "class": yolo.names[class_id],
                "confidence": round(confidence * 100, 2),
                "box": [
                    round(x1),
                    round(y1),
                    round(x2),
                    round(y2)
                ]
            })

    return detections


def detect_image(image_bytes):
    image = decode_image(image_bytes)

    with model_lock:
        yolo = get_model()

        results = yolo.predict(
            source=image,
            conf=CONFIDENCE_THRESHOLD,
            imgsz=IMAGE_SIZE,
            iou=0.50,
            verbose=False
        )

    detections = extract_detections(results, yolo)

    annotated_image = results[0].plot()

    results_dir = (
        Path(__file__).resolve().parent.parent
        / "uploads"
        / "results"
    )

    results_dir.mkdir(parents=True, exist_ok=True)

    filename = f"detection_{uuid.uuid4().hex[:10]}.jpg"
    output_path = results_dir / filename

    if not cv2.imwrite(str(output_path), annotated_image):
        raise RuntimeError("Could not save detection image.")

    return {
        "filename": filename,
        "image_url": f"/results/{filename}",
        "total_objects": len(detections),
        "detections": detections
    }


def track_frame(image_bytes):
    image = decode_image(image_bytes)

    with model_lock:
        yolo = get_model()

        results = yolo.track(
            source=image,
            persist=True,
            tracker="bytetrack.yaml",
            conf=CONFIDENCE_THRESHOLD,
            imgsz=IMAGE_SIZE,
            iou=0.50,
            verbose=False
        )

    detections = []

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            track_id = None

            if box.id is not None:
                track_id = int(box.id[0])

            detections.append({
                "id": track_id,
                "class": yolo.names[class_id],
                "confidence": round(confidence * 100, 2),
                "box": [
                    round(x1),
                    round(y1),
                    round(x2),
                    round(y2)
                ]
            })

    return {
        "total_objects": len(detections),
        "detections": detections,
        "width": image.shape[1],
        "height": image.shape[0]
    }


def reset_tracker():
    with model_lock:
        yolo = get_model()
        yolo.predictor = None

    print("Tracking session reset.")
