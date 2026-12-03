# Driver Drowsiness IoT System

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?logo=opencv&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Face%20Landmarker-0097A7)
![Flask](https://img.shields.io/badge/Flask-Web%20Dashboard-000000?logo=flask&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-IoT%20Alert%20Node-E7352C?logo=espressif&logoColor=white)

Real-time driver fatigue and drowsiness monitoring system built with **OpenCV**, **MediaPipe Face Landmarker**, **Flask**, and **ESP32-S3** HTTP alerting. The system tracks eye closure via the **Eye Aspect Ratio (EAR)**, logs drowsiness events with annotated snapshots, streams live telemetry to a `100vh` web workbench, and dispatches alerts to an IoT hardware node.

---

## Tech Stack

| Layer | Technologies | Role |
| :--- | :--- | :--- |
| **Language & Runtime** | Python 3.10+, `venv` | Core application runtime and virtual environment |
| **Computer Vision & ML** | OpenCV (`opencv-python`), MediaPipe (`FaceLandmarker`), NumPy | Webcam capture, facial/eye landmark extraction, EAR calculation, and frame annotation |
| **Web Backend** | Flask, Python `threading` | MJPEG video streaming (`/video_feed`), background detector loop, and JSON REST API |
| **Frontend UI** | HTML5, CSS3, Vanilla JavaScript, Canvas API, Web Audio API | Zero-dependency `100vh` telemetry dashboard, live EAR waveform chart, and audio alarm |
| **IoT & Persistence** | `requests`, ESP32-S3 (HTTP), CSV | Non-blocking HTTP alerts (`/alert?status=...`), event logging, and JPEG snapshot capture |

---

## Key Features

- **Real-Time Facial & Eye Tracking**: Uses MediaPipe Tasks (`FaceLandmarker` with `face_landmarker.task`) to extract 6 landmarks per eye and compute the averaged Eye Aspect Ratio (EAR) per frame.
- **Blink-Resistant Alert Logic**: Triggers a drowsiness alert only when EAR remains below `EAR_THRESHOLD` for `CLOSED_FRAMES_LIMIT` consecutive frames.
- **Web Telemetry Dashboard (`dashboard/app.py`)**:
  - Live MJPEG camera stream (`/video_feed`) with eye landmark overlays and FPS/face-lock HUD.
  - Real-time 90-sample EAR waveform chart with threshold danger-zone visualization.
  - Live calibration controls for `EAR_THRESHOLD`, `CLOSED_FRAMES_LIMIT`, and `ESP32_IP`.
  - Camera pause/resume toggle, optional Web Audio alert tone, and manual ESP32-S3 test/reset triggers.
  - Scrollable event log table linked to captured alert snapshots with modal preview.
- **Standalone OpenCV Mode (`main.py`)**: Lightweight local desktop window mode without running the web server.
- **IoT Alerting & Persistent Logging (`ml_engine/iot_client.py`)**:
  - Dispatches non-blocking HTTP requests to the ESP32-S3 node on state transitions (`drowsy` / `normal`).
  - Appends timestamped records to `logs/drowsiness_events.csv` and saves JPEG frames to `logs/snapshots/`.

---

## System Architecture

```mermaid
flowchart LR
    Cam["Webcam (CAMERA_INDEX)"] --> Detector["DrowsinessDetector\n(MediaPipe + EAR)"]
    Detector -->|Frame + Telemetry| Service["Flask MonitorService\n(dashboard/app.py)"]
    Detector -->|Drowsy / Normal Event| IoT["IoTClient\n(ml_engine/iot_client.py)"]
    IoT -->|HTTP GET /alert?status=...| ESP["ESP32-S3 Alert Node"]
    IoT -->|Append Row| CSV["logs/drowsiness_events.csv"]
    Service -->|Save JPEG| Snaps["logs/snapshots/alert_*.jpg"]
    Service -->|MJPEG + JSON API| UI["Web Dashboard\n(dashboard/templates/index.html)"]
```

---

## Project Structure

```text
Driver Drowsiness IoT System/
├── .gitignore                                 # Excludes venv, caches, logs, and firmware build outputs
├── config.py                                  # Global thresholds, camera index, ESP32 IP, and log paths
├── face_landmarker.task                       # MediaPipe Face Landmarker model bundle
├── main.py                                    # Standalone OpenCV desktop runner
├── requirements.txt                           # Dependency list placeholder
├── dashboard/
│   ├── app.py                                 # Flask server, MJPEG streamer, and REST API
│   └── templates/
│       └── index.html                         # 100vh telemetry dashboard UI (zero external CDNs)
├── ml_engine/
│   ├── __init__.py
│   ├── detector.py                            # DrowsinessDetector (MediaPipe EAR calculation)
│   └── iot_client.py                          # IoTClient (ESP32 HTTP client & thread-safe CSV logger)
├── firmware/
│   └── esp32_s3_alert_node/
│       └── esp32_s3_alert_node.ino            # ESP32-S3 firmware placeholder
└── logs/                                      # Created automatically at runtime (gitignored)
    ├── drowsiness_events.csv                  # Logged drowsiness events (Timestamp, Status, EAR_Value)
    └── snapshots/                             # Saved alert snapshots (alert_YYYYMMDD_HHMMSS.jpg)
```

---

## Configuration

All default settings are defined in [`config.py`](config.py):

| Parameter | Default Value | Description |
| :--- | :--- | :--- |
| `ESP32_IP` | `"192.168.43.48"` | IP address or hostname of the ESP32-S3 alert node |
| `EAR_THRESHOLD` | `0.22` | EAR value below which eyes are considered closed |
| `CLOSED_FRAMES_LIMIT` | `20` | Consecutive closed frames required to trigger an alert |
| `CAMERA_INDEX` | `0` | OpenCV video capture device index |
| `LOG_FILE_PATH` | `"logs/drowsiness_events.csv"` | CSV path for drowsiness event records |
| `SNAPSHOT_DIR` | `"logs/snapshots"` | Directory where alert snapshot JPEGs are stored |

> **Note:** Thresholds and the ESP32-S3 IP can also be adjusted at runtime from the Web Dashboard without restarting the server (runtime changes apply to the active session; edit `config.py` to persist defaults).

---

## Getting Started

### Prerequisites

- Python 3.10+ (tested in this project's `venv`)
- A connected webcam accessible via `CAMERA_INDEX`
- `face_landmarker.task` present in the project root directory
- Core Python packages: `opencv-python`, `mediapipe`, `numpy`, `requests`, `flask`

### Installation

Clone the repository and set up a Python virtual environment:

```powershell
git clone https://github.com/umindudinal/Driver-Drowsiness-IoT-System.git
cd Driver-Drowsiness-IoT-System

python -m venv venv
.\venv\Scripts\Activate.ps1
pip install opencv-python mediapipe numpy requests flask
```

If you already have the local `venv` in the workspace, activate it and install/verify dependencies:

```powershell
.\venv\Scripts\Activate.ps1
pip install opencv-python mediapipe numpy requests flask
```

### Running the Web Dashboard (Recommended)

```powershell
.\venv\Scripts\python.exe dashboard\app.py
```

Open your browser and navigate to:

```text
http://127.0.0.1:5000
```

### Running Standalone Mode (OpenCV Window Only)

```powershell
.\venv\Scripts\python.exe main.py
```

Press `q` in the OpenCV window to exit.

> **Important:** Do not run `dashboard\app.py` and `main.py` at the same time on the same `CAMERA_INDEX`, as the webcam device can only be opened by one process at a time.

---

## Detection Logic (Eye Aspect Ratio)

[`DrowsinessDetector`](ml_engine/detector.py) tracks 6 landmark coordinates $(p_0, \dots, p_5)$ around each eye (`LEFT_EYE = [362, 385, 387, 263, 373, 380]`, `RIGHT_EYE = [33, 160, 158, 133, 153, 144]`) and computes:

$$\text{EAR} = \frac{\lVert p_1 - p_5 \rVert + \lVert p_2 - p_4 \rVert}{2 \cdot \lVert p_0 - p_3 \rVert}$$

The left and right eye EAR values are averaged per frame. When `avg_ear < ear_threshold`, `closed_frames` increments; once `closed_frames >= closed_frames_limit`, `is_drowsy` becomes `True`. If a face is lost or eyes reopen, `closed_frames` resets to `0`.

---

## Web Dashboard API Reference

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Serves the web dashboard UI (`Cache-Control: no-store`) |
| `/video_feed` | `GET` | Multipart MJPEG stream (`multipart/x-mixed-replace`) |
| `/api/status` | `GET` | Live EAR, frame count, FPS, 90-sample EAR history, camera & ESP32 status |
| `/api/camera/toggle` | `POST` | Pauses or resumes webcam capture |
| `/api/config` | `POST` | Updates `ear_threshold` (`0.10`–`0.45`), `closed_frames_limit` (`5`–`120`), or `esp32_ip` |
| `/api/iot/test` | `POST` | Synchronously sends `{"status": "drowsy" \| "normal"}` to the ESP32-S3 node |
| `/api/events` | `GET` | Returns up to 50 latest events from `drowsiness_events.csv` with snapshot URLs |
| `/snapshots/<filename>` | `GET` | Serves saved `.jpg` alert snapshots from `logs/snapshots/` |

---

## ESP32-S3 Integration Protocol

[`IoTClient`](ml_engine/iot_client.py) communicates with the ESP32-S3 node over local HTTP with a `0.5s` timeout:

- **Alert triggered:** `GET http://<ESP32_IP>/alert?status=drowsy`
- **Alert cleared:** `GET http://<ESP32_IP>/alert?status=normal`

[`firmware/esp32_s3_alert_node/esp32_s3_alert_node.ino`](firmware/esp32_s3_alert_node/esp32_s3_alert_node.ino) is currently an empty placeholder file ready for your ESP32-S3 HTTP server and buzzer/LED alert sketch.
