
// SENTINEL AI MAX - Frontend Controller

const webcam = document.getElementById("webcam");
const cameraPlaceholder = document.getElementById("cameraPlaceholder");
const liveIndicator = document.getElementById("liveIndicator");

const startCamera = document.getElementById("startCamera");
const stopCamera = document.getElementById("stopCamera");
const analyseCamera = document.getElementById("analyseCamera");
const startTracking = document.getElementById("startTracking");
const stopTracking = document.getElementById("stopTracking");

const cameraMessage = document.getElementById("cameraMessage");
const trackingOverlay = document.getElementById("trackingOverlay");
const trackingContext = trackingOverlay.getContext("2d");

let cameraStream = null;
let trackingActive = false;
let trackingInProgress = false;
let trackingTimer = null;


// CLOCK

function updateClock() {
    document.getElementById("clock").textContent =
        new Date().toLocaleTimeString();
}

updateClock();
setInterval(updateClock, 1000);


// BACKEND STATUS

async function checkBackend() {
    const statusElement = document.getElementById("backendStatus");

    try {
        const response = await fetch("/health");

        if (!response.ok) {
            throw new Error("Backend unavailable");
        }

        const data = await response.json();

        statusElement.textContent = data.status;
        document.getElementById("dashboardStatus").textContent = "ONLINE";

    } catch (error) {
        statusElement.textContent = "OFFLINE";
        document.getElementById("dashboardStatus").textContent = "OFFLINE";
    }
}

checkBackend();
setInterval(checkBackend, 10000);


// NAVIGATION

document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", function () {

        document.querySelectorAll(".nav-link").forEach(item => {
            item.classList.remove("active");
        });

        this.classList.add("active");
    });
});


// OBJECT DISPLAY

function showObjects(detections, container) {
    container.innerHTML = "";

    if (!detections || detections.length === 0) {
        container.innerHTML =
            '<span class="object-item">No objects detected</span>';
        return;
    }

    detections.forEach(item => {
        const element = document.createElement("div");
        element.className = "object-item";

        const trackingId =
            item.id !== undefined && item.id !== null
                ? ` | ID ${item.id}`
                : "";

        element.textContent =
            `${item.class} | ${item.confidence}%${trackingId}`;

        container.appendChild(element);
    });
}


function updateDetectionCount(count) {
    document.getElementById("detectionTotal").textContent =
        String(count).padStart(2, "0");
}


// SMART RISK ASSESSMENT

async function updateRiskAssessment(detections = []) {

    const priorityElement = document.getElementById("riskPriority");
    const scoreElement = document.getElementById("riskScore");
    const objectElement = document.getElementById("riskObjectCount");
    const reviewElement = document.getElementById("riskReviewStatus");
    const reasonElement = document.getElementById("riskReason");

    priorityElement.textContent = "ANALYSING";
    reasonElement.textContent = "Checking validated emergency signals...";

    try {

        const response = await fetch("/risk-assessment", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                detections: detections,
                event_signals: []
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Risk assessment failed.");
        }

        priorityElement.textContent = data.review_priority || "LOW";
        scoreElement.textContent = `${data.risk_score ?? 0} / 100`;
        objectElement.textContent = data.detected_objects ?? detections.length;

        reviewElement.textContent =
            data.human_review_required ? "REQUIRED" : "NOT REQUIRED";

        reasonElement.textContent =
            Array.isArray(data.reasons)
                ? data.reasons.join(" | ")
                : "No additional information available.";

        const priority = data.review_priority;

        if (priority === "CRITICAL") {
            priorityElement.style.color = "#ff4d6d";
        } else if (priority === "HIGH") {
            priorityElement.style.color = "#ff9f43";
        } else if (priority === "MEDIUM") {
            priorityElement.style.color = "#facc15";
        } else {
            priorityElement.style.color = "#22d3ee";
        }

    } catch (error) {

        priorityElement.textContent = "UNAVAILABLE";
        scoreElement.textContent = "--";
        reviewElement.textContent = "--";
        reasonElement.textContent = error.message;

    }
}


// HIGH QUALITY CAMERA CAPTURE

async function captureWebcamFrame(quality = 0.92) {

    if (!webcam.videoWidth || !webcam.videoHeight) {
        throw new Error("Camera frame is not ready.");
    }

    const canvas = document.createElement("canvas");

    canvas.width = webcam.videoWidth;
    canvas.height = webcam.videoHeight;

    const context = canvas.getContext("2d", {
        alpha: false
    });

    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = "high";

    context.drawImage(
        webcam,
        0,
        0,
        canvas.width,
        canvas.height
    );

    const blob = await new Promise(resolve => {
        canvas.toBlob(
            resolve,
            "image/jpeg",
            quality
        );
    });

    if (!blob) {
        throw new Error("Could not capture camera frame.");
    }

    return blob;
}


// WEBCAM START

startCamera.addEventListener("click", async function () {

    try {

        cameraMessage.textContent = "Connecting to webcam...";

        cameraStream = await navigator.mediaDevices.getUserMedia({
            video: {
                width: { ideal: 1280 },
                height: { ideal: 720 },
                frameRate: { ideal: 30, max: 30 }
            },
            audio: false
        });

        webcam.srcObject = cameraStream;

        await webcam.play();

        cameraPlaceholder.hidden = true;
        liveIndicator.hidden = false;

        startCamera.disabled = true;
        stopCamera.disabled = false;
        analyseCamera.disabled = false;
        startTracking.disabled = false;

        document.getElementById("cameraCount").textContent = "1";

        cameraMessage.textContent =
            "Webcam connected successfully.";

    } catch (error) {

        cameraMessage.textContent =
            "Camera error: " + error.message;

    }
});


// STOP TRACKING SESSION

function stopTrackingSession() {

    trackingActive = false;

    if (trackingTimer) {
        clearTimeout(trackingTimer);
        trackingTimer = null;
    }

    trackingInProgress = false;

    trackingOverlay.width = 1;
    trackingOverlay.height = 1;

    trackingContext.clearRect(0, 0, 1, 1);

    startTracking.disabled = !cameraStream;
    stopTracking.disabled = true;
    analyseCamera.disabled = !cameraStream;

    document.getElementById("trackingStatus").textContent = "OFF";
    document.getElementById("trackingStatusText").textContent = "OFF";
}


// STOP WEBCAM

stopCamera.addEventListener("click", function () {

    stopTrackingSession();

    if (cameraStream) {
        cameraStream.getTracks().forEach(track => track.stop());
        cameraStream = null;
    }

    webcam.srcObject = null;

    cameraPlaceholder.hidden = false;
    liveIndicator.hidden = true;

    startCamera.disabled = false;
    stopCamera.disabled = true;
    analyseCamera.disabled = true;
    startTracking.disabled = true;

    document.getElementById("cameraCount").textContent = "0";

    cameraMessage.textContent = "Webcam disconnected.";

});


// ANALYSE WEBCAM FRAME

analyseCamera.addEventListener("click", async function () {

    if (!cameraStream || !webcam.videoWidth) {
        cameraMessage.textContent = "Start the webcam first.";
        return;
    }

    analyseCamera.disabled = true;
    cameraMessage.textContent = "Analysing camera frame...";

    try {

        const blob = await captureWebcamFrame(0.95);

        const formData = new FormData();
        formData.append("file", blob, "webcam.jpg");

        const response = await fetch("/detect", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Detection failed.");
        }

        document.getElementById("cameraResults").hidden = false;

        document.getElementById("cameraObjectCount").textContent =
            "Currently detected objects: " + data.total_objects;

        showObjects(
            data.detections,
            document.getElementById("cameraObjectList")
        );

        updateDetectionCount(data.total_objects);

        await updateRiskAssessment(data.detections);

        cameraMessage.textContent =
            "Frame analysis completed.";

    } catch (error) {

        cameraMessage.textContent =
            "Error: " + error.message;

    } finally {

        analyseCamera.disabled = !cameraStream || trackingActive;

    }
});


// IMAGE UPLOAD DETECTION

const imageInput = document.getElementById("imageInput");
const detectButton = document.getElementById("detectButton");

detectButton.addEventListener("click", async function () {

    const file = imageInput.files[0];

    if (!file) {
        document.getElementById("uploadMessage").textContent =
            "Please select an image first.";
        return;
    }

    if (file.size > 10 * 1024 * 1024) {
        document.getElementById("uploadMessage").textContent =
            "Image must be smaller than 10 MB.";
        return;
    }

    detectButton.disabled = true;

    const message = document.getElementById("uploadMessage");

    message.textContent = "AI is analysing your image...";

    try {

        const formData = new FormData();
        formData.append("file", file);

        const response = await fetch("/detect", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Detection failed.");
        }

        document.getElementById("imageResults").hidden = false;

        document.getElementById("resultImage").src =
            data.image_url + "?t=" + Date.now();

        document.getElementById("imageObjectCount").textContent =
            "Total objects detected: " + data.total_objects;

        showObjects(
            data.detections,
            document.getElementById("imageObjectList")
        );

        updateDetectionCount(data.total_objects);

        await updateRiskAssessment(data.detections);

        message.textContent =
            "Image detection completed successfully.";

    } catch (error) {

        message.textContent =
            "Error: " + error.message;

    } finally {

        detectButton.disabled = false;

    }
});


// START CONTINUOUS TRACKING

startTracking.addEventListener("click", async function () {

    if (!cameraStream) {
        cameraMessage.textContent = "Start the webcam first.";
        return;
    }

    trackingActive = true;

    startTracking.disabled = true;
    stopTracking.disabled = false;
    analyseCamera.disabled = true;

    document.getElementById("trackingStatus").textContent = "ON";
    document.getElementById("trackingStatusText").textContent = "ON";

    cameraMessage.textContent = "Starting AI tracking...";

    try {

        const response = await fetch("/track-reset", {
            method: "POST"
        });

        if (!response.ok) {
            throw new Error("Could not reset tracking.");
        }

        runTracking();

    } catch (error) {

        cameraMessage.textContent =
            "Could not start tracking: " + error.message;

        stopTrackingSession();

    }
});


// STOP CONTINUOUS TRACKING

stopTracking.addEventListener("click", function () {

    stopTrackingSession();

    cameraMessage.textContent = "AI tracking stopped.";

});


// TRACKING FRAME PROCESSING

async function runTracking() {

    if (!trackingActive || !cameraStream || trackingInProgress) {
        return;
    }

    trackingInProgress = true;

    try {

        const blob = await captureWebcamFrame(0.92);

        const formData = new FormData();

        formData.append(
            "file",
            blob,
            "tracking_frame.jpg"
        );

        const response = await fetch("/track-frame", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Tracking failed.");
        }

        drawTrackingBoxes(data);

        cameraMessage.textContent =
            "Tracking active | Objects: " + data.total_objects;

        document.getElementById("cameraResults").hidden = false;

        document.getElementById("cameraObjectCount").textContent =
            "Currently tracked objects: " + data.total_objects;

        showObjects(
            data.detections,
            document.getElementById("cameraObjectList")
        );

        updateDetectionCount(data.total_objects);

        await updateRiskAssessment(data.detections);

    } catch (error) {

        cameraMessage.textContent =
            "Tracking error: " + error.message;

    } finally {

        trackingInProgress = false;

        if (trackingActive) {
            trackingTimer = setTimeout(runTracking, 600);
        }

    }
}


// DRAW TRACKING BOXES

function drawTrackingBoxes(data) {

    const width = data.width;
    const height = data.height;

    trackingOverlay.width = width;
    trackingOverlay.height = height;

    trackingContext.clearRect(0, 0, width, height);

    trackingContext.lineWidth = Math.max(2, width / 600);

    trackingContext.font =
        `bold ${Math.max(14, width / 55)}px Arial`;

    data.detections.forEach(item => {

        const [x1, y1, x2, y2] = item.box;

        trackingContext.strokeStyle = "#22d3ee";
        trackingContext.fillStyle = "#22d3ee";

        trackingContext.strokeRect(
            x1,
            y1,
            x2 - x1,
            y2 - y1
        );

        const label = item.id === null
            ? `${item.class} | ${item.confidence}%`
            : `${item.class} | ${item.confidence}% | ID ${item.id}`;

        const labelY = Math.max(20, y1 - 7);

        trackingContext.fillRect(
            x1,
            labelY - 19,
            trackingContext.measureText(label).width + 12,
            23
        );

        trackingContext.fillStyle = "#071321";

        trackingContext.fillText(
            label,
            x1 + 6,
            labelY - 3
        );

    });

}


// INITIAL RISK ASSESSMENT

updateRiskAssessment([]);
