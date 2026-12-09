
// ============================================================
// SENTINEL AI MAX - MAIN FRONTEND SCRIPT
// ============================================================


// GLOBAL STATE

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
const trackingContext = trackingOverlay
    ? trackingOverlay.getContext("2d")
    : null;

let cameraStream = null;
let trackingActive = false;
let trackingInProgress = false;
let trackingTimer = null;

let incidents = [];

const incidentCooldowns = new Map();
const incidentRequestsInProgress = new Set();
const behaviorIncidentTimes = new Map();


// GENERAL HELPERS

function getElement(id) {
    return document.getElementById(id);
}

function setText(id, value) {
    const element = getElement(id);
    if (element) element.textContent = value;
}

function setHTML(id, value) {
    const element = getElement(id);
    if (element) element.innerHTML = value;
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}

async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || `Request failed (${response.status})`
        );
    }

    return data;
}

function jsonOptions(method, body) {
    return {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
    };
}

function showModuleMessage(id, message, color = "#94a3b8") {
    const element = getElement(id);
    if (!element) return;

    element.textContent = message;
    element.style.color = color;
}

function formatDate(value) {
    if (!value) return "Time unavailable";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? String(value)
        : date.toLocaleString();
}


// CAMERA HEALTH

let cameraHealthPanel = getElement("cameraHealthPanel");

if (!cameraHealthPanel && cameraMessage?.parentElement) {
    cameraHealthPanel = document.createElement("div");
    cameraHealthPanel.id = "cameraHealthPanel";

    cameraHealthPanel.style.cssText = [
        "margin:10px 0",
        "padding:12px 15px",
        "border:1px solid rgba(34,211,238,0.25)",
        "border-radius:10px",
        "background:rgba(7,19,33,0.75)",
        "color:#dbeafe",
        "font-size:13px",
        "line-height:1.6"
    ].join(";");

    cameraMessage.parentElement.insertBefore(
        cameraHealthPanel,
        cameraMessage
    );
}

function renderCameraHealth(camera) {
    if (!cameraHealthPanel) return;

    const status = String(camera.status || "UNKNOWN").toUpperCase();

    const colors = {
        ONLINE: "#22c55e",
        NO_FRAME: "#facc15",
        ERROR: "#fb7185",
        OFFLINE: "#94a3b8"
    };

    const color = colors[status] || "#94a3b8";
    const lastFrame = camera.seconds_since_last_frame;

    const lastFrameText = Number.isFinite(lastFrame)
        ? `${lastFrame} seconds ago`
        : "No frame received";

    const resolution =
        camera.width && camera.height
            ? `${camera.width} × ${camera.height}`
            : "Not available";

    cameraHealthPanel.innerHTML = `
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span style="width:9px;height:9px;border-radius:50%;background:${color};display:inline-block"></span>
            <strong>CAMERA HEALTH:</strong>
            <strong style="color:${color}">${escapeHTML(status)}</strong>
        </div>
        <div>Resolution: ${escapeHTML(resolution)}</div>
        <div>Last frame: ${escapeHTML(lastFrameText)}</div>
        <div>Total frames received: ${escapeHTML(camera.frame_count ?? 0)}</div>
    `;
}

async function updateCameraHealth() {
    try {
        const data = await apiRequest("/camera-health");

        if (data.camera) {
            renderCameraHealth(data.camera);
        }
    } catch (error) {
        renderCameraHealth({
            status: "OFFLINE",
            width: 0,
            height: 0,
            frame_count: 0,
            seconds_since_last_frame: null
        });
    }
}

updateCameraHealth();
setInterval(updateCameraHealth, 3000);


// SCENE CONTEXT ENGINE

let contextPanel = getElement("contextPanel");

function createContextPanel() {
    if (contextPanel) return;

    contextPanel = document.createElement("section");
    contextPanel.id = "contextPanel";

    contextPanel.style.cssText = [
        "margin:15px 0",
        "padding:18px",
        "border:1px solid rgba(34,211,238,0.3)",
        "border-radius:12px",
        "background:rgba(7,19,33,0.9)",
        "color:#dbeafe",
        "font-size:13px",
        "line-height:1.6"
    ].join(";");

    contextPanel.innerHTML = `
        <h3 style="margin:0 0 6px;color:#22d3ee">
            SCENE CONTEXT ENGINE
        </h3>

        <p style="margin:0 0 14px;color:#94a3b8">
            Add information about the surroundings to support AI assessment
            and human review.
        </p>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px">
            <label>
                Event type
                <select id="contextEventMode" style="display:block;width:100%;padding:9px;margin-top:5px">
                    <option value="normal">Normal</option>
                    <option value="festival">Festival</option>
                    <option value="sports_event">Sports event</option>
                    <option value="public_gathering">Public gathering</option>
                    <option value="traffic">Traffic</option>
                    <option value="custom">Custom</option>
                </select>
            </label>

            <label>
                Event name
                <input id="contextEventName" type="text" placeholder="Example: College fest" style="display:block;width:100%;padding:9px;margin-top:5px;box-sizing:border-box">
            </label>

            <label>
                Location
                <input id="contextLocation" type="text" placeholder="Enter camera location" style="display:block;width:100%;padding:9px;margin-top:5px;box-sizing:border-box">
            </label>

            <label>
                Crowd level
                <select id="contextCrowdLevel" style="display:block;width:100%;padding:9px;margin-top:5px">
                    <option value="unknown">Unknown</option>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                </select>
            </label>

            <label>
                Lighting condition
                <select id="contextLighting" style="display:block;width:100%;padding:9px;margin-top:5px">
                    <option value="unknown">Unknown</option>
                    <option value="bright">Bright</option>
                    <option value="normal">Normal</option>
                    <option value="low">Low</option>
                </select>
            </label>
        </div>

        <label style="display:block;margin-top:12px">
            Additional scene notes
            <textarea id="contextNotes" rows="3" placeholder="Add useful surroundings or event information..." style="display:block;width:100%;padding:9px;margin-top:5px;box-sizing:border-box;resize:vertical"></textarea>
        </label>

        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px">
            <button type="button" id="saveContextButton">Save Context</button>
            <button type="button" id="resetContextButton">Reset Context</button>
            <button type="button" id="assessContextButton">Assess Context</button>
        </div>

        <p id="contextMessage" style="margin:12px 0 0;color:#94a3b8">
            Loading scene context...
        </p>

        <div id="contextAssessmentResult" style="margin-top:8px;white-space:pre-wrap"></div>

        <p style="margin:12px 0 0;color:#94a3b8;font-size:12px">
            Context is supporting information only. Human verification is required.
        </p>
    `;

    if (cameraHealthPanel?.parentElement) {
        cameraHealthPanel.insertAdjacentElement("afterend", contextPanel);
    } else if (cameraMessage?.parentElement) {
        cameraMessage.parentElement.insertBefore(contextPanel, cameraMessage);
    } else {
        document.body.prepend(contextPanel);
    }
}

createContextPanel();

const contextEventMode = getElement("contextEventMode");
const contextEventName = getElement("contextEventName");
const contextLocation = getElement("contextLocation");
const contextCrowdLevel = getElement("contextCrowdLevel");
const contextLighting = getElement("contextLighting");
const contextNotes = getElement("contextNotes");

const saveContextButton = getElement("saveContextButton");
const resetContextButton = getElement("resetContextButton");
const assessContextButton = getElement("assessContextButton");

const contextMessage = getElement("contextMessage");
const contextAssessmentResult = getElement("contextAssessmentResult");

function showContextMessage(message, color = "#94a3b8") {
    if (!contextMessage) return;

    contextMessage.textContent = message;
    contextMessage.style.color = color;
}

function fillContextForm(context) {
    if (!context || typeof context !== "object") return;

    if (contextEventMode) contextEventMode.value = context.event_mode || "normal";
    if (contextEventName) contextEventName.value = context.event_name || "";
    if (contextLocation) contextLocation.value = context.location || "";
    if (contextCrowdLevel) contextCrowdLevel.value = context.crowd_level || "unknown";
    if (contextLighting) contextLighting.value = context.lighting || "unknown";
    if (contextNotes) contextNotes.value = context.notes || "";
}

function getContextFormData() {
    return {
        event_mode: contextEventMode?.value || "normal",
        event_name: contextEventName?.value.trim() || "",
        location: contextLocation?.value.trim() || "",
        crowd_level: contextCrowdLevel?.value || "unknown",
        lighting: contextLighting?.value || "unknown",
        notes: contextNotes?.value.trim() || ""
    };
}

async function loadSceneContext() {
    try {
        const data = await apiRequest("/context");
        fillContextForm(data.context || data.scene_context || data);

        showContextMessage("Scene context loaded successfully.", "#22c55e");
    } catch (error) {
        showContextMessage("Context service unavailable: " + error.message, "#fb7185");
    }
}

if (saveContextButton) {
    saveContextButton.addEventListener("click", async function () {
        saveContextButton.disabled = true;
        showContextMessage("Saving scene context...");

        try {
            const data = await apiRequest(
                "/context",
                jsonOptions("POST", getContextFormData())
            );

            fillContextForm(data.context || data.scene_context || data);
            showContextMessage("Scene context saved successfully.", "#22c55e");
        } catch (error) {
            showContextMessage("Save failed: " + error.message, "#fb7185");
        } finally {
            saveContextButton.disabled = false;
        }
    });
}

if (resetContextButton) {
    resetContextButton.addEventListener("click", async function () {
        if (!confirm("Reset all scene context settings?")) return;

        resetContextButton.disabled = true;
        showContextMessage("Resetting scene context...");

        try {
            const data = await apiRequest("/context/reset", {
                method: "POST"
            });

            fillContextForm(data.context || data.scene_context || data);

            if (contextAssessmentResult) {
                contextAssessmentResult.textContent = "";
            }

            showContextMessage("Scene context reset successfully.", "#22c55e");
        } catch (error) {
            showContextMessage("Reset failed: " + error.message, "#fb7185");
        } finally {
            resetContextButton.disabled = false;
        }
    });
}

if (assessContextButton) {
    assessContextButton.addEventListener("click", async function () {
        assessContextButton.disabled = true;
        showContextMessage("Assessing scene context...");

        try {
            const data = await apiRequest(
                "/context/assess",
                jsonOptions("POST", { event_type: null })
            );

            if (contextAssessmentResult) {
                contextAssessmentResult.textContent = JSON.stringify(data, null, 2);
            }

            showContextMessage(
                "Context assessment completed. Human review is still required.",
                "#22c55e"
            );
        } catch (error) {
            showContextMessage("Assessment failed: " + error.message, "#fb7185");
        } finally {
            assessContextButton.disabled = false;
        }
    });
}

loadSceneContext();


// CLOCK

function updateClock() {
    const clock = getElement("clock");
    if (clock) clock.textContent = new Date().toLocaleTimeString();
}

updateClock();
setInterval(updateClock, 1000);


// BACKEND STATUS

async function checkBackend() {
    const statusElement = getElement("backendStatus");
    const dashboardStatus = getElement("dashboardStatus");

    try {
        const data = await apiRequest("/health");

        if (statusElement) statusElement.textContent = data.status || "ONLINE";
        if (dashboardStatus) dashboardStatus.textContent = "ONLINE";
    } catch (error) {
        if (statusElement) statusElement.textContent = "OFFLINE";
        if (dashboardStatus) dashboardStatus.textContent = "OFFLINE";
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
    if (!container) return;

    container.innerHTML = "";

    if (!Array.isArray(detections) || detections.length === 0) {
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

        const behavior = item.behavior
            ? ` | ${item.behavior.description || item.behavior.status || ""}`
            : "";

        element.textContent =
            `${item.class || item.class_name || "Object"} | ${item.confidence ?? "N/A"}%${trackingId}${behavior}`;

        container.appendChild(element);
    });
}

function updateDetectionCount(count) {
    const element = getElement("detectionTotal");
    if (element) element.textContent = String(count ?? 0).padStart(2, "0");
}


// INCIDENT MANAGEMENT

function updateIncidentCounters() {
    const total = getElement("incidentTotal");
    const pending = getElement("incidentPending");
    const verified = getElement("incidentVerified");

    if (total) total.textContent = incidents.length;

    if (pending) {
        pending.textContent = incidents.filter(
            item => item.status === "PENDING"
        ).length;
    }

    if (verified) {
        verified.textContent = incidents.filter(
            item => item.status === "VERIFIED"
        ).length;
    }
}

function renderIncidents() {
    const container = getElement("incidentList");
    const emptyMessage = getElement("noIncidents");

    updateIncidentCounters();

    if (!container) return;

    container.innerHTML = "";

    if (incidents.length === 0) {
        if (emptyMessage) emptyMessage.hidden = false;
        return;
    }

    if (emptyMessage) emptyMessage.hidden = true;

    incidents.forEach(incident => {
        const card = document.createElement("div");
        card.className = "incident-card";

        const heading = document.createElement("h3");
        heading.textContent = incident.title || "Incident";

        const details = document.createElement("p");
        details.textContent = incident.description || "No description";

        const metadata = document.createElement("p");
        metadata.textContent =
            `${incident.priority || "NORMAL"} | ${incident.time || formatDate(incident.created_at)}`;

        const status = document.createElement("p");
        status.textContent = `Status: ${incident.status || "PENDING"}`;

        card.append(heading, details, metadata, status);

        if (incident.status === "PENDING") {
            const verifyButton = document.createElement("button");
            verifyButton.textContent = "Mark Reviewed";
            verifyButton.className = "incident-action";

            verifyButton.addEventListener("click", async function () {
                verifyButton.disabled = true;

                try {
                    const updated = await apiRequest(
                        `/incidents/${incident.id}`,
                        jsonOptions("PATCH", { status: "VERIFIED" })
                    );

                    Object.assign(incident, updated);
                    renderIncidents();
                    refreshIncidentSelectors();
                } catch (error) {
                    alert(error.message);
                    verifyButton.disabled = false;
                }
            });

            const dismissButton = document.createElement("button");
            dismissButton.textContent = "Dismiss";
            dismissButton.className = "incident-action";

            dismissButton.addEventListener("click", async function () {
                dismissButton.disabled = true;

                try {
                    await apiRequest(`/incidents/${incident.id}`, {
                        method: "DELETE"
                    });

                    incidents = incidents.filter(
                        item => item.id !== incident.id
                    );

                    renderIncidents();
                    refreshIncidentSelectors();
                } catch (error) {
                    alert(error.message);
                    dismissButton.disabled = false;
                }
            });

            card.append(verifyButton, dismissButton);
        }

        container.appendChild(card);
    });
}


// SAVE INCIDENT WITH PER-EVENT DUPLICATE PROTECTION

async function addIncident(title, description, priority, extra = {}) {
    const eventType = extra.event_type || "review_required";
    const trackIds = Array.isArray(extra.track_ids)
        ? [...extra.track_ids].sort((a, b) => a - b)
        : [];

    const key = `${eventType}:${trackIds.join(",")}:${title}`;
    const now = Date.now();

    const lastCreated = incidentCooldowns.get(key) || 0;

    if (now - lastCreated < 30000) return null;
    if (incidentRequestsInProgress.has(key)) return null;

    incidentRequestsInProgress.add(key);

    const incidentData = {
        title,
        description,
        priority,
        status: "PENDING",
        event_type: eventType,
        confidence: extra.confidence ?? null,
        track_ids: trackIds,
        evidence: extra.evidence || ""
    };

    try {
        const savedIncident = await apiRequest(
            "/incidents",
            jsonOptions("POST", incidentData)
        );

        incidentCooldowns.set(key, Date.now());

        incidents.unshift(savedIncident);
        incidents = incidents.slice(0, 100);

        renderIncidents();
        refreshIncidentSelectors();

        return savedIncident;
    } catch (error) {
        console.error("Incident history error:", error);

        if (cameraMessage) {
            cameraMessage.textContent =
                "Incident could not be saved: " + error.message;
        }

        return null;
    } finally {
        incidentRequestsInProgress.delete(key);
    }
}


// BEHAVIOUR REVIEW INCIDENTS

function addBehaviorReviewIncidents(events) {
    if (!Array.isArray(events)) return;

    const labels = {
        possible_fight: "Possible physical fight",
        possible_following: "Possible following pattern",
        possible_night_following: "Possible night-time following pattern",
        possible_struggle: "Possible struggle / forced movement review",
        possible_fall: "Possible fall detected - needs review",
        restricted_zone_presence: "Restricted-zone presence detected"
    };

    events.forEach(event => {
        if (!event || !event.type) return;

        const trackIds = Array.isArray(event.track_ids)
            ? [...event.track_ids].sort((a, b) => a - b)
            : [];

        const eventKey = `${event.type}-${trackIds.join("-")}`;
        const now = Date.now();
        const lastSeen = behaviorIncidentTimes.get(eventKey) || 0;

        if (now - lastSeen < 30000) return;

        behaviorIncidentTimes.set(eventKey, now);

        const title = labels[event.type] || "Behaviour review required";
        const confidence = Number(event.confidence);

        const confidenceText = Number.isFinite(confidence)
            ? `Indicator confidence: ${(confidence * 100).toFixed(0)}%. `
            : "";

        const tracks = trackIds.length
            ? `Tracked IDs: ${trackIds.join(", ")}. `
            : "";

        const evidence =
            event.evidence || "Temporal behaviour indicator received.";

        const priority =
            ["possible_struggle", "possible_fight"].includes(event.type)
                ? "HIGH"
                : "MEDIUM";

        addIncident(
            title,
            `${confidenceText}${tracks}${evidence} Human verification required; this is not a confirmed crime.`,
            priority,
            {
                event_type: event.type,
                confidence: Number.isFinite(confidence) ? confidence : null,
                track_ids: trackIds,
                evidence: event.evidence || ""
            }
        );
    });
}


// CLEAR INCIDENT HISTORY

const clearIncidentsButton = getElement("clearIncidents");

if (clearIncidentsButton) {
    clearIncidentsButton.addEventListener("click", async function () {
        if (!confirm("Clear all incident history? This cannot be undone.")) {
            return;
        }

        clearIncidentsButton.disabled = true;

        try {
            await apiRequest("/incidents", { method: "DELETE" });

            incidents = [];
            incidentCooldowns.clear();
            behaviorIncidentTimes.clear();

            renderIncidents();
            refreshIncidentSelectors();
        } catch (error) {
            alert(error.message);
        } finally {
            clearIncidentsButton.disabled = false;
        }
    });
}


// SMART RISK ASSESSMENT

async function updateRiskAssessment(detections = [], eventSignals = []) {
    const priorityElement = getElement("riskPriority");
    const scoreElement = getElement("riskScore");
    const objectElement = getElement("riskObjectCount");
    const reviewElement = getElement("riskReviewStatus");
    const reasonElement = getElement("riskReason");

    try {
        const safeDetections = Array.isArray(detections) ? detections : [];
        const safeEvents = Array.isArray(eventSignals) ? eventSignals : [];

        const data = await apiRequest(
            "/risk-assessment",
            jsonOptions("POST", {
                detections: safeDetections,
                event_signals: safeEvents
            })
        );

        const priority = data.review_priority || "LOW";
        const score = Number(data.risk_score ?? 0);

        if (priorityElement) priorityElement.textContent = priority;
        if (scoreElement) scoreElement.textContent = `${score} / 100`;

        if (objectElement) {
            objectElement.textContent =
                data.detected_objects ?? safeDetections.length;
        }

        if (reviewElement) {
            reviewElement.textContent =
                data.human_review_required ? "REQUIRED" : "NOT REQUIRED";
        }

        if (reasonElement) {
            reasonElement.textContent = Array.isArray(data.reasons)
                ? data.reasons.join(" | ")
                : "No additional information available.";
        }

        if (priorityElement) {
            const colors = {
                CRITICAL: "#ff4d6d",
                HIGH: "#ff9f43",
                MEDIUM: "#facc15",
                LOW: "#22d3ee"
            };

            priorityElement.style.color = colors[priority] || "#22d3ee";
        }

        // A separate cooldown prevents repeated risk incidents
        // during continuous tracking.
        if (priority === "HIGH" || priority === "CRITICAL") {
            await addIncident(
                "AI Review Required",
                `Risk assessment returned ${priority} with a score of ${score}/100. Please verify the footage.`,
                priority,
                {
                    event_type: "risk_assessment",
                    evidence: (data.reasons || []).join("; ")
                }
            );
        }

        return data;
    } catch (error) {
        if (priorityElement) priorityElement.textContent = "UNAVAILABLE";
        if (scoreElement) scoreElement.textContent = "--";
        if (objectElement) objectElement.textContent = "--";
        if (reviewElement) reviewElement.textContent = "--";
        if (reasonElement) reasonElement.textContent = error.message;

        return null;
    }
}


// WEBCAM CAPTURE

async function captureWebcamFrame(quality = 0.92) {
    if (!webcam || !webcam.videoWidth || !webcam.videoHeight) {
        throw new Error("Camera frame is not ready.");
    }

    const canvas = document.createElement("canvas");
    canvas.width = webcam.videoWidth;
    canvas.height = webcam.videoHeight;

    const context = canvas.getContext("2d", { alpha: false });

    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = "high";
    context.drawImage(webcam, 0, 0, canvas.width, canvas.height);

    const blob = await new Promise(resolve => {
        canvas.toBlob(resolve, "image/jpeg", quality);
    });

    if (!blob) throw new Error("Could not capture camera frame.");

    return blob;
}


// START CAMERA

if (startCamera) {
    startCamera.addEventListener("click", async function () {
        if (!navigator.mediaDevices?.getUserMedia) {
            if (cameraMessage) {
                cameraMessage.textContent =
                    "Camera access is unavailable. Use localhost or HTTPS.";
            }
            return;
        }

        startCamera.disabled = true;

        try {
            if (cameraMessage) {
                cameraMessage.textContent = "Connecting to webcam...";
            }

            cameraStream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    frameRate: { ideal: 30, max: 30 }
                },
                audio: false
            });

            if (webcam) {
                webcam.srcObject = cameraStream;
                await webcam.play();
            }

            if (cameraPlaceholder) cameraPlaceholder.hidden = true;
            if (liveIndicator) liveIndicator.hidden = false;

            if (stopCamera) stopCamera.disabled = false;
            if (analyseCamera) analyseCamera.disabled = false;
            if (startTracking) startTracking.disabled = false;

            setText("cameraCount", "1");

            if (cameraMessage) {
                cameraMessage.textContent = "Webcam connected successfully.";
            }

            updateCameraHealth();
        } catch (error) {
            cameraStream = null;
            startCamera.disabled = false;

            if (cameraMessage) {
                cameraMessage.textContent = "Camera error: " + error.message;
            }
        }
    });
}


// STOP TRACKING

function stopTrackingSession() {
    trackingActive = false;

    if (trackingTimer) {
        clearTimeout(trackingTimer);
        trackingTimer = null;
    }

    if (trackingOverlay && trackingContext) {
        trackingContext.clearRect(
            0,
            0,
            trackingOverlay.width,
            trackingOverlay.height
        );
    }

    trackingInProgress = false;

    if (startTracking) startTracking.disabled = !cameraStream;
    if (stopTracking) stopTracking.disabled = true;
    if (analyseCamera) analyseCamera.disabled = !cameraStream;

    setText("trackingStatus", "OFF");
    setText("trackingStatusText", "OFF");
}


// STOP CAMERA

if (stopCamera) {
    stopCamera.addEventListener("click", function () {
        stopTrackingSession();

        if (cameraStream) {
            cameraStream.getTracks().forEach(track => track.stop());
            cameraStream = null;
        }

        if (webcam) webcam.srcObject = null;
        if (cameraPlaceholder) cameraPlaceholder.hidden = false;
        if (liveIndicator) liveIndicator.hidden = true;

        if (startCamera) startCamera.disabled = false;
        if (stopCamera) stopCamera.disabled = true;
        if (analyseCamera) analyseCamera.disabled = true;
        if (startTracking) startTracking.disabled = true;

        setText("cameraCount", "0");

        if (cameraMessage) {
            cameraMessage.textContent = "Webcam disconnected.";
        }

        fetch("/camera-health/reset", {
            method: "POST"
        }).then(updateCameraHealth).catch(updateCameraHealth);
    });
}


// SINGLE CAMERA FRAME ANALYSIS

if (analyseCamera) {
    analyseCamera.addEventListener("click", async function () {
        if (!cameraStream || !webcam?.videoWidth) {
            if (cameraMessage) {
                cameraMessage.textContent = "Start the webcam first.";
            }
            return;
        }

        analyseCamera.disabled = true;

        if (cameraMessage) {
            cameraMessage.textContent = "Analysing camera frame...";
        }

        try {
            const blob = await captureWebcamFrame(0.95);
            const formData = new FormData();

            formData.append("file", blob, "webcam.jpg");

            const data = await apiRequest("/detect", {
                method: "POST",
                body: formData
            });

            const results = getElement("cameraResults");
            if (results) results.hidden = false;

            setText(
                "cameraObjectCount",
                "Currently detected objects: " + data.total_objects
            );

            showObjects(data.detections, getElement("cameraObjectList"));
            updateDetectionCount(data.total_objects);

            await updateRiskAssessment(
                data.detections,
                data.behavior_events || []
            );

            if (cameraMessage) {
                cameraMessage.textContent = "Frame analysis completed.";
            }
        } catch (error) {
            if (cameraMessage) {
                cameraMessage.textContent = "Error: " + error.message;
            }
        } finally {
            analyseCamera.disabled = !cameraStream || trackingActive;
        }
    });
}


// IMAGE UPLOAD DETECTION

const imageInput = getElement("imageInput");
const detectButton = getElement("detectButton");

if (detectButton && imageInput) {
    detectButton.addEventListener("click", async function () {
        const file = imageInput.files?.[0];

        if (!file) {
            setText("uploadMessage", "Please select an image first.");
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            setText("uploadMessage", "Image must be smaller than 10 MB.");
            return;
        }

        detectButton.disabled = true;
        setText("uploadMessage", "AI is analysing your image...");

        try {
            const formData = new FormData();
            formData.append("file", file);

            const data = await apiRequest("/detect", {
                method: "POST",
                body: formData
            });

            const results = getElement("imageResults");
            if (results) results.hidden = false;

            const resultImage = getElement("resultImage");

            if (resultImage && data.image_url) {
                resultImage.src = data.image_url + "?t=" + Date.now();
            }

            setText(
                "imageObjectCount",
                "Total objects detected: " + data.total_objects
            );

            showObjects(data.detections, getElement("imageObjectList"));
            updateDetectionCount(data.total_objects);

            await updateRiskAssessment(
                data.detections,
                data.behavior_events || []
            );

            setText("uploadMessage", "Image detection completed successfully.");
        } catch (error) {
            setText("uploadMessage", "Error: " + error.message);
        } finally {
            detectButton.disabled = false;
        }
    });
}


// START CONTINUOUS TRACKING

if (startTracking) {
    startTracking.addEventListener("click", async function () {
        if (!cameraStream) {
            if (cameraMessage) {
                cameraMessage.textContent = "Start the webcam first.";
            }
            return;
        }

        trackingActive = true;
        startTracking.disabled = true;

        if (stopTracking) stopTracking.disabled = false;
        if (analyseCamera) analyseCamera.disabled = true;

        setText("trackingStatus", "ON");
        setText("trackingStatusText", "ON");

        if (cameraMessage) {
            cameraMessage.textContent = "Starting AI tracking...";
        }

        try {
            await apiRequest("/track-reset", { method: "POST" });

            runTracking.lastRiskUpdate = 0;
            runTracking();
        } catch (error) {
            if (cameraMessage) {
                cameraMessage.textContent =
                    "Could not start tracking: " + error.message;
            }

            stopTrackingSession();
        }
    });
}


// STOP CONTINUOUS TRACKING

if (stopTracking) {
    stopTracking.addEventListener("click", function () {
        stopTrackingSession();

        if (cameraMessage) {
            cameraMessage.textContent = "AI tracking stopped.";
        }
    });
}


// TRACKING FRAME PROCESSING

async function runTracking() {
    if (!trackingActive || !cameraStream || trackingInProgress) return;

    trackingInProgress = true;

    try {
        const blob = await captureWebcamFrame(0.92);
        const formData = new FormData();

        formData.append("file", blob, "tracking_frame.jpg");

        const data = await apiRequest("/track-frame", {
            method: "POST",
            body: formData
        });

        drawTrackingBoxes(data);
        addBehaviorReviewIncidents(data.behavior_events || []);

        if (cameraMessage) {
            cameraMessage.textContent =
                "Tracking active | Objects: " + data.total_objects;
        }

        const results = getElement("cameraResults");
        if (results) results.hidden = false;

        setText(
            "cameraObjectCount",
            "Currently tracked objects: " + data.total_objects
        );

        showObjects(data.detections, getElement("cameraObjectList"));
        updateDetectionCount(data.total_objects);

        if (
            !runTracking.lastRiskUpdate ||
            Date.now() - runTracking.lastRiskUpdate > 5000
        ) {
            runTracking.lastRiskUpdate = Date.now();

            await updateRiskAssessment(
                data.detections,
                data.behavior_events || []
            );
        }
    } catch (error) {
        if (cameraMessage) {
            cameraMessage.textContent = "Tracking error: " + error.message;
        }
    } finally {
        trackingInProgress = false;

        if (trackingActive) {
            trackingTimer = setTimeout(runTracking, 600);
        }
    }
}


// DRAW TRACKING BOXES

function drawTrackingBoxes(data) {
    if (!trackingOverlay || !trackingContext) return;

    const width = Number(data.width);
    const height = Number(data.height);

    if (!width || !height) return;

    trackingOverlay.width = width;
    trackingOverlay.height = height;

    trackingContext.clearRect(0, 0, width, height);

    trackingContext.lineWidth = Math.max(2, width / 600);
    trackingContext.font = `bold ${Math.max(14, width / 55)}px Arial`;

    (data.detections || []).forEach(item => {
        if (!Array.isArray(item.box) || item.box.length !== 4) return;

        const [x1, y1, x2, y2] = item.box;

        const behavior = item.behavior
            ? ` | ${item.behavior.status || ""}`
            : "";

        const label = item.id === null || item.id === undefined
            ? `${item.class || "Object"} | ${item.confidence ?? ""}%${behavior}`
            : `${item.class || "Object"} | ${item.confidence ?? ""}% | ID ${item.id}${behavior}`;

        trackingContext.strokeStyle = "#22d3ee";
        trackingContext.fillStyle = "#22d3ee";

        trackingContext.strokeRect(x1, y1, x2 - x1, y2 - y1);

        const labelY = Math.max(20, y1 - 7);

        trackingContext.fillRect(
            x1,
            labelY - 19,
            trackingContext.measureText(label).width + 12,
            23
        );

        trackingContext.fillStyle = "#071321";
        trackingContext.fillText(label, x1 + 6, labelY - 3);
    });
}


// LOAD INCIDENT HISTORY

async function loadIncidents() {
    try {
        const data = await apiRequest("/incidents");

        incidents = Array.isArray(data) ? data.slice(0, 100) : [];

        renderIncidents();
        refreshIncidentSelectors();
    } catch (error) {
        console.error("Incident history load error:", error);
        renderIncidents();
    }
}


// INCIDENT SELECTORS

function refreshIncidentSelectors() {
    const selectorIds = [
        "feedbackIncidentId",
        "evidenceIncidentId",
        "responseIncidentId"
    ];

    selectorIds.forEach(id => {
        const element = getElement(id);
        if (!element || element.tagName !== "SELECT") return;

        const currentValue = element.value;

        element.innerHTML =
            '<option value="">Select an incident</option>';

        incidents.forEach(incident => {
            const option = document.createElement("option");

            option.value = incident.id;
            option.textContent =
                `#${incident.id} - ${incident.title || "Incident"}`;

            element.appendChild(option);
        });

        if (currentValue) element.value = currentValue;
    });
}


// SMART ALERT RANKING

const rankAlertButton = getElement("rankAlertButton");

if (rankAlertButton) {
    rankAlertButton.addEventListener("click", async function () {
        rankAlertButton.disabled = true;
        setText("rankingResult", "Calculating alert priority...");

        try {
            const eventType =
                getElement("rankingEventType")?.value || "review_required";

            const confidence = Number(
                getElement("rankingConfidence")?.value || 0
            );

            const riskScore = Number(
                getElement("rankingRiskScore")?.value || 0
            );

            if (
                !Number.isFinite(confidence) ||
                !Number.isFinite(riskScore)
            ) {
                throw new Error("Enter valid confidence and risk score values.");
            }

            const data = await apiRequest(
                "/alerts/rank",
                jsonOptions("POST", {
                    event_type: eventType,
                    confidence,
                    risk_score: riskScore
                })
            );

            setText("rankingResult", JSON.stringify(data, null, 2));
        } catch (error) {
            setText("rankingResult", "Ranking failed: " + error.message);
        } finally {
            rankAlertButton.disabled = false;
        }
    });
}


// RETROSPECTIVE ANALYSIS

const runRetrospectiveButton = getElement("runRetrospectiveButton");

async function loadRetrospective() {
    if (runRetrospectiveButton) {
        runRetrospectiveButton.disabled = true;
    }

    setText("retrospectiveResult", "Analysing incident history...");

    try {
        const data = await apiRequest("/retrospective");
        setText("retrospectiveResult", JSON.stringify(data, null, 2));
    } catch (error) {
        setText(
            "retrospectiveResult",
            "Retrospective analysis failed: " + error.message
        );
    } finally {
        if (runRetrospectiveButton) {
            runRetrospectiveButton.disabled = false;
        }
    }
}

if (runRetrospectiveButton) {
    runRetrospectiveButton.addEventListener("click", loadRetrospective);
}


// FEEDBACK LEARNING

const submitFeedbackButton = getElement("submitFeedbackButton");
const loadFeedbackButton = getElement("loadFeedbackButton");
const feedbackSummaryButton = getElement("feedbackSummaryButton");

if (submitFeedbackButton) {
    submitFeedbackButton.addEventListener("click", async function () {
        submitFeedbackButton.disabled = true;

        try {
            const incidentId =
                getElement("feedbackIncidentId")?.value.trim();

            const decision = getElement("feedbackDecision")?.value;
            const notes = getElement("feedbackNotes")?.value.trim() || "";

            if (!incidentId) {
                throw new Error("Enter or select an incident ID.");
            }

            if (!decision) {
                throw new Error("Select a feedback decision.");
            }

            const data = await apiRequest(
                "/feedback",
                jsonOptions("POST", {
                    incident_id: Number(incidentId),
                    decision,
                    notes
                })
            );

            showModuleMessage(
                "feedbackMessage",
                data.message || "Feedback submitted successfully.",
                "#22c55e"
            );

            const notesElement = getElement("feedbackNotes");
            if (notesElement) notesElement.value = "";

            await loadFeedback();
            await loadFeedbackSummary();
        } catch (error) {
            showModuleMessage(
                "feedbackMessage",
                "Feedback failed: " + error.message,
                "#fb7185"
            );
        } finally {
            submitFeedbackButton.disabled = false;
        }
    });
}

async function loadFeedback() {
    try {
        const data = await apiRequest("/feedback");
        const list = getElement("feedbackList");

        if (!list) return;

        list.innerHTML = "";

        const records = Array.isArray(data)
            ? data
            : (data.feedback || data.records || []);

        if (!records.length) {
            list.textContent = "No feedback records available.";
            return;
        }

        records.forEach(record => {
            const card = document.createElement("div");
            card.className = "feedback-card";

            const heading = document.createElement("strong");
            heading.textContent =
                `Incident #${record.incident_id ?? "Unknown"} — ${record.decision || "Feedback"}`;

            const details = document.createElement("p");
            details.textContent = record.notes || "No notes provided.";

            const date = document.createElement("small");
            date.textContent = formatDate(
                record.created_at || record.timestamp
            );

            card.append(heading, details, date);
            list.appendChild(card);
        });
    } catch (error) {
        setText("feedbackList", "Could not load feedback: " + error.message);
    }
}

async function loadFeedbackSummary() {
    try {
        const data = await apiRequest("/feedback/summary");
        setText("feedbackSummary", JSON.stringify(data, null, 2));
    } catch (error) {
        setText(
            "feedbackSummary",
            "Could not load summary: " + error.message
        );
    }
}

if (loadFeedbackButton) {
    loadFeedbackButton.addEventListener("click", loadFeedback);
}

if (feedbackSummaryButton) {
    feedbackSummaryButton.addEventListener("click", loadFeedbackSummary);
}


// EVIDENCE REPORT

const generateEvidenceButton = getElement("generateEvidenceButton");

if (generateEvidenceButton) {
    generateEvidenceButton.addEventListener("click", async function () {
        generateEvidenceButton.disabled = true;
        setText("evidenceResult", "Generating evidence report...");

        try {
            const incidentId =
                getElement("evidenceIncidentId")?.value.trim();

            if (!incidentId) {
                throw new Error("Enter or select an incident ID.");
            }

            const data = await apiRequest(
                `/incidents/${encodeURIComponent(incidentId)}/evidence-report`
            );

            setText("evidenceResult", JSON.stringify(data, null, 2));
        } catch (error) {
            setText(
                "evidenceResult",
                "Evidence report failed: " + error.message
            );
        } finally {
            generateEvidenceButton.disabled = false;
        }
    });
}


// MANUAL MULTI-AGENCY RESPONSE WORKFLOW

const createResponseButton = getElement("createResponseButton");
const loadResponsesButton = getElement("loadResponsesButton");

async function loadResponses() {
    try {
        const data = await apiRequest("/responses");
        const list = getElement("responseList");

        if (!list) return;

        list.innerHTML = "";

        const records = Array.isArray(data)
            ? data
            : (data.responses || data.records || []);

        if (!records.length) {
            list.textContent = "No response workflow records available.";
            return;
        }

        records.forEach(record => {
            const card = document.createElement("div");
            card.className = "response-card";

            const heading = document.createElement("h3");
            heading.textContent =
                `${record.agency || "Agency"} — Incident #${record.incident_id ?? "Unknown"}`;

            const status = document.createElement("p");
            status.textContent = `Status: ${record.status || "UNKNOWN"}`;

            const notes = document.createElement("p");
            notes.textContent = record.notes || "No additional notes.";

            const date = document.createElement("small");
            date.textContent = formatDate(
                record.created_at || record.timestamp
            );

            card.append(heading, status, notes, date);

            if (
                record.status === "PENDING_REVIEW" &&
                record.id !== undefined
            ) {
                const reviewButton = document.createElement("button");
                reviewButton.type = "button";
                reviewButton.textContent = "Review Response";

                reviewButton.addEventListener("click", async function () {
                    const decision = prompt(
                        "Enter APPROVED or REJECTED:"
                    );

                    if (!decision) return;

                    const normalizedDecision =
                        decision.trim().toUpperCase();

                    if (!["APPROVED", "REJECTED"].includes(normalizedDecision)) {
                        alert("Please enter APPROVED or REJECTED.");
                        return;
                    }

                    const reviewer = prompt("Enter reviewer name:");

                    if (!reviewer || !reviewer.trim()) {
                        alert("Reviewer name is required.");
                        return;
                    }

                    const reviewNotes = prompt("Enter review notes:") || "";

                    reviewButton.disabled = true;

                    try {
                        await apiRequest(
                            `/responses/${record.id}/review`,
                            jsonOptions("POST", {
                                decision: normalizedDecision,
                                reviewer: reviewer.trim(),
                                notes: reviewNotes
                            })
                        );

                        showModuleMessage(
                            "responseMessage",
                            "Response review submitted.",
                            "#22c55e"
                        );

                        await loadResponses();
                    } catch (error) {
                        alert("Review failed: " + error.message);
                        reviewButton.disabled = false;
                    }
                });

                card.appendChild(reviewButton);
            }

            if (
                record.status === "APPROVED" &&
                record.id !== undefined
            ) {
                const completeButton = document.createElement("button");
                completeButton.type = "button";
                completeButton.textContent = "Mark Completed";

                completeButton.addEventListener("click", async function () {
                    if (!confirm("Mark this response workflow as completed?")) {
                        return;
                    }

                    completeButton.disabled = true;

                    try {
                        await apiRequest(
                            `/responses/${record.id}/complete`,
                            { method: "POST" }
                        );

                        showModuleMessage(
                            "responseMessage",
                            "Response marked as completed.",
                            "#22c55e"
                        );

                        await loadResponses();
                    } catch (error) {
                        alert("Could not complete response: " + error.message);
                        completeButton.disabled = false;
                    }
                });

                card.appendChild(completeButton);
            }

            list.appendChild(card);
        });
    } catch (error) {
        setText(
            "responseList",
            "Could not load responses: " + error.message
        );
    }
}

if (createResponseButton) {
    createResponseButton.addEventListener("click", async function () {
        createResponseButton.disabled = true;

        try {
            const incidentId =
                getElement("responseIncidentId")?.value.trim();

            const agency = getElement("responseAgency")?.value;
            const notes = getElement("responseNotes")?.value.trim() || "";

            if (!incidentId) {
                throw new Error("Enter or select an incident ID.");
            }

            if (!agency) {
                throw new Error("Select an agency.");
            }

            const data = await apiRequest(
                "/responses",
                jsonOptions("POST", {
                    incident_id: Number(incidentId),
                    agency,
                    notes
                })
            );

            showModuleMessage(
                "responseMessage",
                data.message || "Response request created. Manual review is required.",
                "#22c55e"
            );

            const notesElement = getElement("responseNotes");
            if (notesElement) notesElement.value = "";

            await loadResponses();
        } catch (error) {
            showModuleMessage(
                "responseMessage",
                "Could not create response: " + error.message,
                "#fb7185"
            );
        } finally {
            createResponseButton.disabled = false;
        }
    });
}

if (loadResponsesButton) {
    loadResponsesButton.addEventListener("click", loadResponses);
}


// INITIAL LOAD

loadIncidents();
updateRiskAssessment([]);
refreshIncidentSelectors();
