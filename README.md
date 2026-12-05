<div align="center">

# Driver Drowsiness IoT System

**Real-time driver fatigue monitoring powered by Computer Vision, MediaPipe, Flask, and ESP32-S3 IoT alerts.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?style=flat-square&logo=opencv&logoColor=white)](https://opencv.org/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-Face%20Landmarker-0097A7?style=flat-square)](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)
[![NumPy](https://img.shields.io/badge/NumPy-Array%20Math-013243?style=flat-square&logo=numpy&logoColor=white)](https://numpy.org/)
[![Flask](https://img.shields.io/badge/Flask-Web%20Backend-111827?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Requests](https://img.shields.io/badge/Requests-HTTP%20Client-2CA5E0?style=flat-square)](https://requests.readthedocs.io/)
[![HTML5](https://img.shields.io/badge/HTML5-Dashboard%20UI-E34F26?style=flat-square&logo=html5&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/HTML)
[![CSS3](https://img.shields.io/badge/CSS3-100vh%20Grid-1572B6?style=flat-square&logo=css3&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/CSS)
[![JavaScript](https://img.shields.io/badge/JavaScript-Canvas%20%26%20Audio%20API-F7DF1E?style=flat-square&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![ESP32-S3](https://img.shields.io/badge/ESP32--S3-IoT%20Alert%20Node-E7352C?style=flat-square&logo=espressif&logoColor=white)](https://www.espressif.com/)

[Tech Stack](#tech-stack) • [Overview](#overview) • [Features](#key-features) • [Quick Start](#quick-start) • [Dashboard Guide](#dashboard-guide) • [Configuration](#configuration) • [ESP32-S3 Setup](#esp32-s3-integration) • [API](#web-dashboard-api)

</div>

---

## Tech Stack

| Layer | Technologies Used | Purpose |
| :--- | :--- | :--- |
| **Language & Environment** | Python 3.10+, `venv` | Core application runtime and isolated dependency management |
| **Computer Vision & ML** | OpenCV (`opencv-python`), MediaPipe (`FaceLandmarker`), NumPy | Webcam capture, facial/eye landmark extraction, EAR calculation, and frame overlays |
| **Backend & Streaming** | Flask, Python `threading`, MJPEG | Background detection pipeline, live `/video_feed` streaming, and JSON REST API |
| **Frontend Telemetry UI** | HTML5, CSS3 (Flexbox & Grid), Vanilla JavaScript, Canvas API, Web Audio API | Offline-ready `100vh` workbench, real-time 90-sample EAR waveform chart, and optional audio alarm |
| **IoT Communication** | `requests`, ESP32-S3 (HTTP over Wi-Fi) | Non-blocking local HTTP alert dispatch (`/alert?status=drowsy\|normal`) |
| **Logging & Storage** | Python `csv`, JPEG (`cv2.imwrite`) | Persistent event history (`logs/drowsiness_events.csv`) and snapshot archiving (`logs/snapshots/`) |

---

## Overview

The **Driver Drowsiness IoT System** continuously monitors a driver's eyes from a live webcam stream and detects prolonged eye closure using the **Eye Aspect Ratio (EAR)**. When drowsiness persists beyond a configurable frame threshold, the system:

1. Flags a **Drowsiness Alert** on the live video feed and `100vh` web telemetry workbench.
2. Dispatches a non-blocking HTTP alert to an **ESP32-S3** hardware node (for buzzer/LED feedback).
3. Logs the timestamp and EAR value to CSV and captures an annotated JPEG snapshot for review.

> [!TIP]
> **No ESP32-S3 hardware handy?** You can still run and test the full computer-vision pipeline and web dashboard using just a webcam. The UI gracefully tracks ESP32 reachability without interrupting detection or logging.

---

## Key Features

- **Blink-Resistant Eye Tracking**: Computes averaged EAR across both eyes (`6` landmarks per eye) and alerts only after consecutive closed frames exceed `CLOSED_FRAMES_LIMIT`.
- **Two Run Modes**:
  - **Web Telemetry Dashboard** (`dashboard/app.py`): Full `100vh` monitoring interface with live video, real-time 90-frame EAR waveform, live threshold tuning, ESP32 diagnostics, and snapshot viewer.
  - **Standalone Desktop Mode** (`main.py`): Lightweight OpenCV window for quick local testing (`Press 'q' to quit`).
- **Live Calibration**: Adjust `EAR_THRESHOLD`, `CLOSED_FRAMES_LIMIT`, and `ESP32_IP` directly from the dashboard without restarting the app.
- **Persistent Audit Trail**: Every drowsiness trigger saves a timestamped record to `logs/drowsiness_events.csv` and a snapshot image to `logs/snapshots/`.

---

## How It Works

```mermaid
flowchart LR
    Cam["Webcam (CAMERA_INDEX)"] --> Detector["DrowsinessDetector\n(MediaPipe + EAR)"]
    Detector -->|Annotated Frame + EAR| Server["Flask MonitorService\n(dashboard/app.py)"]
    Detector -->|State Transition| IoT["IoTClient\n(ml_engine/iot_client.py)"]
    IoT -->|HTTP GET /alert?status=drowsy or normal| ESP["ESP32-S3 Alert Node"]
    IoT -->|Append Event| CSV["logs/drowsiness_events.csv"]
    Server -->|Save JPEG| Snaps["logs/snapshots/alert_*.jpg"]
    Server -->|MJPEG Stream + JSON API| UI["Web Dashboard\n(100vh UI)"]
```

<details>
<summary><strong>Mathematical Detail: Eye Aspect Ratio (EAR) Formula</strong></summary>

[`DrowsinessDetector`](ml_engine/detector.py) extracts 6 eye landmarks $(p_0, \dots, p_5)$ per eye (`LEFT_EYE = [362, 385, 387, 263, 373, 380]`, `RIGHT_EYE = [33, 160, 158, 133, 153, 144]`) and computes:

$$\text{EAR} = \frac{\lVert p_1 - p_5 \rVert + \lVert p_2 - p_4 \rVert}{2 \cdot \lVert p_0 - p_3 \rVert}$$

- Left and right eye EAR values are averaged each frame.
- If `avg_ear < ear_threshold`, `closed_frames` increments; when `closed_frames >= closed_frames_limit`, `is_drowsy` becomes `True`.
- If eyes reopen or no face is detected, `closed_frames` resets to `0`.

</details>

---

## Quick Start

### 1. Prerequisites

- **Python 3.10+**
- A working webcam connected to your computer
- `face_landmarker.task` in the project root directory (included in this repository)

### 2. Clone & Install

**Windows (PowerShell):**

```powershell
git clone https://github.com/umindudinal/Driver-Drowsiness-IoT-System.git
cd Driver-Drowsiness-IoT-System

python -m venv venv
.\venv\Scripts\Activate.ps1
pip install opencv-python mediapipe numpy requests flask
```

**Linux / macOS:**

```bash
git clone https://github.com/umindudinal/Driver-Drowsiness-IoT-System.git
cd Driver-Drowsiness-IoT-System

python3 -m venv venv
source venv/bin/activate
pip install opencv-python mediapipe numpy requests flask
```

### 3. Run the Application

#### Option A — Web Telemetry Dashboard (Recommended)

```powershell
# Windows PowerShell
.\venv\Scripts\python.exe dashboard\app.py
```

```bash
# Linux / macOS
python dashboard/app.py
```

Then open **`http://127.0.0.1:5000`** in your browser.

#### Option B — Standalone OpenCV Window

```powershell
.\venv\Scripts\python.exe main.py
```

Press **`q`** inside the video window to quit.

> [!IMPORTANT]
> Do not run `dashboard\app.py` and `main.py` at the same time on the same `CAMERA_INDEX`. A webcam can only be claimed by one process at a time.

---

## Dashboard Guide

Once `http://127.0.0.1:5000` is open, you have access to:

- **Top Command Bar**:
  - Live state badge (`MONITORING`, `EYES CLOSING`, `DROWSY ALERT`, `NO FACE`, `PAUSED`, or `CAM ERROR`).
  - **ESP32 Status Tag**: Shows the configured host/IP and whether the last sync succeeded (`OK` / `OFFLINE`).
  - **Audio Toggle (`Audio: Off / On`)**: Enables an optional browser alert tone via the Web Audio API whenever drowsiness is detected.
  - **Pause / Resume Camera**: Releases the webcam hardware cleanly when paused and resumes monitoring when clicked again.
- **Camera Stream & Closed-Frame Meter**: Displays live eye landmark overlays, FPS, face-lock state, and a real-time progress bar toward `closed_frames_limit`.
- **EAR Waveform**: Plots the last 90 EAR samples against the red threshold line and shaded danger zone.
- **Live Calibration & ESP32 Controls**:
  - **EAR Threshold slider** (`0.12`–`0.38`) & **Closed Frame Limit slider** (`5`–`60`).
  - **ESP32-S3 Host / IP** input with **Apply**, **Trigger Alert**, and **Send Normal** test buttons.
- **Event Log & Snapshot Modal**: Displays the latest 50 events from `logs/drowsiness_events.csv`; click **`view`** on any row with a saved image to inspect the alert snapshot.

---

## Configuration

Default settings live in [`config.py`](config.py):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `ESP32_IP` | `"192.168.43.48"` | IP address or hostname of the ESP32-S3 alert node |
| `EAR_THRESHOLD` | `0.22` | EAR threshold below which eyes are counted as closed |
| `CLOSED_FRAMES_LIMIT` | `20` | Consecutive closed frames required to trigger an alert |
| `CAMERA_INDEX` | `0` | OpenCV camera device index (`0` = default webcam) |
| `LOG_FILE_PATH` | `"logs/drowsiness_events.csv"` | Path for logged drowsiness CSV events |
| `SNAPSHOT_DIR` | `"logs/snapshots"` | Directory for saved alert snapshots |

> [!NOTE]
> Changes made from the dashboard sliders or IP input apply immediately to the running session. Edit `config.py` if you want new defaults to persist across restarts.

---

## ESP32-S3 Integration

[`IoTClient`](ml_engine/iot_client.py) sends HTTP `GET` requests with a `0.5s` timeout whenever the driver's alert state changes:

| Event | Request Sent by Python Backend |
| :--- | :--- |
| **Drowsiness Detected** | `GET http://<ESP32_IP>/alert?status=drowsy` |
| **Driver Alert / Normal** | `GET http://<ESP32_IP>/alert?status=normal` |

> [!NOTE]
> [`firmware/esp32_s3_alert_node/esp32_s3_alert_node.ino`](firmware/esp32_s3_alert_node/esp32_s3_alert_node.ino) is currently a placeholder file. To connect your hardware node, configure your ESP32-S3 Wi-Fi HTTP server to listen on port `80`, handle `/alert?status=drowsy` (activate buzzer/LED) and `/alert?status=normal` (turn off alert), and return HTTP `200 OK`.

---

## Web Dashboard API

<details>
<summary><strong>REST & Streaming Endpoints (<code>dashboard/app.py</code>)</strong></summary>

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Serves the web dashboard UI (`Cache-Control: no-store`) |
| `/video_feed` | `GET` | Multipart MJPEG video stream (`multipart/x-mixed-replace`) |
| `/api/status` | `GET` | Returns live EAR, thresholds, closed frames, FPS, 90-sample history, camera state, and ESP32 status |
| `/api/camera/toggle` | `POST` | Pauses or resumes webcam capture |
| `/api/config` | `POST` | Validates and updates `ear_threshold` (`0.10`–`0.45`), `closed_frames_limit` (`5`–`120`), or `esp32_ip` |
| `/api/iot/test` | `POST` | Synchronously sends `{"status": "drowsy" \| "normal"}` to the ESP32-S3 node |
| `/api/events` | `GET` | Returns up to 50 recent CSV events (newest first) with matching snapshot URLs |
| `/snapshots/<filename>` | `GET` | Serves saved `.jpg` snapshots from `logs/snapshots/` |

</details>

---

## Project Structure

```text
Driver Drowsiness IoT System/
├── .gitignore                                 # Ignores venv, caches, runtime logs, and firmware builds
├── README.md                                  # Project documentation
├── config.py                                  # Default thresholds, camera index, ESP32 IP, and paths
├── face_landmarker.task                       # MediaPipe Face Landmarker model bundle
├── main.py                                    # Standalone OpenCV desktop runner
├── requirements.txt                           # Dependency list placeholder
├── dashboard/
│   ├── app.py                                 # Flask server, MonitorService, MJPEG stream, and REST API
│   └── templates/
│       └── index.html                         # Self-contained 100vh telemetry dashboard UI
├── ml_engine/
│   ├── __init__.py
│   ├── detector.py                            # DrowsinessDetector (MediaPipe EAR calculation)
│   └── iot_client.py                          # IoTClient (ESP32 HTTP client & thread-safe CSV logger)
├── firmware/
│   └── esp32_s3_alert_node/
│       └── esp32_s3_alert_node.ino            # ESP32-S3 firmware placeholder
└── logs/                                      # Created automatically at runtime (gitignored)
    ├── drowsiness_events.csv                  # Event log (Timestamp, Status, EAR_Value)
    └── snapshots/                             # Alert snapshots (alert_YYYYMMDD_HHMMSS.jpg)
```

---

## Troubleshooting

- **Camera shows `Camera Unavailable` or `CAM ERROR`**: Ensure no other app (including `main.py`, Zoom/Teams, or another terminal) is using the webcam, or update `CAMERA_INDEX` in `config.py`.
- **ESP32 shows `OFFLINE`**: Confirm your computer and ESP32-S3 are on the same network/hotspot and that the IP in the dashboard matches the ESP32-S3 serial monitor IP.
- **Browser shows an old UI after an update**: Hard-refresh the page with `Ctrl + Shift + R` and restart `dashboard\app.py` if it was already running.
