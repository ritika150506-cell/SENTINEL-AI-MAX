# SENTINEL AI MAX
### Intelligent Multi-Agency Emergency Response System

SENTINEL AI MAX is an AI-powered CCTV monitoring and emergency-response support system designed to identify potentially unsafe situations, monitor people and objects, assess scene risks, and support human-led incident management.

## Key Features

- **AI Object Detection:** Identifies people and other objects using YOLO.
- **Object Tracking:** Tracks detected objects and assigns tracking IDs using ByteTrack.
- **Behaviour Analysis:** Identifies possible fights, struggles, falls, and night-following patterns using heuristic analysis.
- **Risk Assessment:** Evaluates event signals and assigns LOW, MEDIUM, HIGH, or CRITICAL priorities.
- **Scene Context Engine:** Considers scene details such as location, lighting, crowd conditions, and event information.
- **Live Camera Monitoring:** Supports webcam-based monitoring and frame analysis.
- **Incident Management:** Stores incidents and supports review and dismissal workflows.
- **Smart Alert Ranking:** Organises alerts based on risk information.
- **Evidence Reports:** Provides incident-related evidence reports.
- **Feedback Management:** Records human review decisions.
- **Response Coordination:** Supports agency response workflows and review tracking.
- **Camera Health Monitoring:** Displays camera monitoring status.

## Technologies Used

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| AI Detection | Ultralytics YOLO |
| Object Tracking | ByteTrack |
| Pose Analysis | YOLO Pose |
| Database | SQLite |
| API Testing | Swagger UI |

## Project Structure

```text
SENTINEL_AI_MAX/
│
├── backend/
│   ├── main.py
│   ├── risk_engine.py
│   └── ...
│
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
│
├── detector.py
├── object_tracking.py
├── threats.py
├── packages.txt
└── README.md
```

## Installation and Setup

1. Clone the repository:

```bash
git clone https://github.com/ritika150506-cell/SENTINEL-AI-MAX.git
```

2. Open the project folder:

```bash
cd SENTINEL-AI-MAX
```

3. Install dependencies:

```bash
pip install -r packages.txt
```

4. Start the FastAPI server:

```bash
python -m uvicorn backend.main:app --reload
```

5. Open the dashboard:

```text
http://127.0.0.1:8000
```

6. Open the API documentation:

```text
http://127.0.0.1:8000/docs
```

## Risk Assessment Levels

| Priority | Meaning |
|---|---|
| LOW | No significant risk identified |
| MEDIUM | Situation requires review |
| HIGH | Potentially serious event |
| CRITICAL | High-priority event requiring urgent human review |

## Important Safety Note

SENTINEL AI MAX is a decision-support prototype. AI-generated detections and behavioural signals are not proof of an incident. False positives may occur. All alerts require human verification. The system does not automatically dispatch emergency services.

## Project Objective

The objective is to demonstrate how computer vision, object tracking, behavioural analysis, risk assessment, and incident-management workflows can be combined into a unified emergency-response support platform.

## Repository

GitHub: https://github.com/ritika150506-cell/SENTINEL-AI-MAX
