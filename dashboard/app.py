import csv
import os
import re
import sys
import threading
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np
from flask import Flask, Response, jsonify, render_template, request, send_from_directory

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from config import CAMERA_INDEX, CLOSED_FRAMES_LIMIT, EAR_THRESHOLD, ESP32_IP, LOG_FILE_PATH, SNAPSHOT_DIR
from ml_engine.detector import DrowsinessDetector
from ml_engine.iot_client import IoTClient

app = Flask(__name__, template_folder="templates")
app.config["TEMPLATES_AUTO_RELOAD"] = True

_SNAPSHOT_ABS_DIR = (
    SNAPSHOT_DIR if os.path.isabs(SNAPSHOT_DIR) else os.path.join(PROJECT_ROOT, SNAPSHOT_DIR)
)
_LOG_ABS_PATH = (
    LOG_FILE_PATH if os.path.isabs(LOG_FILE_PATH) else os.path.join(PROJECT_ROOT, LOG_FILE_PATH)
)
_HOST_RE = re.compile(r"^[a-zA-Z0-9.-]{1,253}$")


def _build_placeholder_jpeg(title, subtitle=""):
    """Creates a clean dark status frame when camera is paused or unavailable."""
    canvas = np.zeros((480, 640, 3), dtype=np.uint8)
    canvas[:] = (22, 26, 34)
    cv2.rectangle(canvas, (18, 18), (622, 462), (48, 56, 72), 1)
    cv2.putText(canvas, title, (48, 225), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (226, 232, 240), 2)
    if subtitle:
        cv2.putText(canvas, subtitle, (48, 265), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (148, 163, 184), 1)
    ok, encoded = cv2.imencode(".jpg", canvas)
    return encoded.tobytes() if ok else b""


class MonitorService:
    """Manages webcam capture, drowsiness detection, IoT alerting, and MJPEG frame buffering."""

    def __init__(self):
        self._lock = threading.Lock()
        self._detector = None
        self.iot = IoTClient(esp32_ip=ESP32_IP, log_file_path=_LOG_ABS_PATH)

        self.ear_threshold = float(EAR_THRESHOLD)
        self.closed_frames_limit = int(CLOSED_FRAMES_LIMIT)

        self._thread = None
        self._stop_event = threading.Event()
        self.camera_running = False
        self.camera_paused = False
        self.camera_error = None
        self.manually_stopped = False

        self.alert_active = False
        self.is_drowsy = False
        self.face_detected = False
        self.current_ear = 0.0
        self.closed_frames = 0
        self.fps = 0.0
        self.session_alerts = 0

        self.ear_history = deque(maxlen=90)
        self._latest_jpeg = _build_placeholder_jpeg("Camera Initializing", "Starting monitoring pipeline...")

    def _get_detector(self):
        if self._detector is None:
            self._detector = DrowsinessDetector(
                ear_threshold=self.ear_threshold,
                closed_frames_limit=self.closed_frames_limit,
            )
        return self._detector

    def start(self):
        """Starts the background detection loop if not already running."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self.manually_stopped = False
            self.camera_paused = False
            self.camera_error = None
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()

    def pause(self):
        """Stops camera capture and resets active alert state."""
        with self._lock:
            self.manually_stopped = True
            self.camera_paused = True
            self.camera_running = False
            self._stop_event.set()
            if self.alert_active:
                self.alert_active = False
                self.iot.send_alert("normal", log_event=False)
            self.is_drowsy = False
            self.face_detected = False
            self.closed_frames = 0
            self.fps = 0.0
            self._latest_jpeg = _build_placeholder_jpeg(
                "Monitoring Paused", "Click 'Resume Camera' to restart live detection."
            )

    def toggle_camera(self):
        """Toggles between live monitoring and paused state."""
        with self._lock:
            running = self.camera_running or (self._thread is not None and self._thread.is_alive())
        if running:
            self.pause()
            return False
        self.start()
        return True

    def ensure_started(self):
        if not app.config.get("TESTING") and not self.manually_stopped and not self.camera_running:
            if self._thread is None or not self._thread.is_alive():
                self.start()

    def _run_loop(self):
        detector = self._get_detector()
        cap = cv2.VideoCapture(CAMERA_INDEX)
        if not cap.isOpened():
            with self._lock:
                self.camera_running = False
                self.camera_error = f"Unable to open camera index {CAMERA_INDEX}"
                self._latest_jpeg = _build_placeholder_jpeg(
                    "Camera Unavailable", f"Could not access camera index {CAMERA_INDEX}."
                )
            cap.release()
            return

        with self._lock:
            self.camera_running = True
            self.camera_error = None

        os.makedirs(_SNAPSHOT_ABS_DIR, exist_ok=True)
        prev_time = time.perf_counter()

        try:
            while not self._stop_event.is_set() and cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    with self._lock:
                        self.camera_error = "Failed to read frame from camera"
                        self._latest_jpeg = _build_placeholder_jpeg(
                            "Camera Read Error", "Lost connection to video device."
                        )
                    break

                frame = cv2.flip(frame, 1)
                processed_frame, is_drowsy, avg_ear = detector.process_frame(frame)

                now = time.perf_counter()
                dt = max(now - prev_time, 1e-6)
                prev_time = now
                inst_fps = 1.0 / dt

                if is_drowsy and not self.alert_active:
                    self.alert_active = True
                    self.session_alerts += 1
                    self.iot.send_alert("drowsy", avg_ear)
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    cv2.imwrite(
                        os.path.join(_SNAPSHOT_ABS_DIR, f"alert_{timestamp}.jpg"),
                        processed_frame,
                    )
                elif not is_drowsy and self.alert_active:
                    self.alert_active = False
                    self.iot.send_alert("normal")

                ok, encoded = cv2.imencode(".jpg", processed_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])

                with self._lock:
                    self.is_drowsy = is_drowsy
                    self.face_detected = detector.face_detected
                    self.current_ear = round(float(avg_ear), 3)
                    self.closed_frames = int(detector.closed_frames)
                    self.fps = round(0.85 * self.fps + 0.15 * inst_fps, 1) if self.fps else round(inst_fps, 1)
                    self.ear_history.append({
                        "t": datetime.now().strftime("%H:%M:%S"),
                        "ear": self.current_ear,
                        "face": detector.face_detected,
                    })
                    if ok:
                        self._latest_jpeg = encoded.tobytes()
        finally:
            cap.release()
            with self._lock:
                self.camera_running = False

    def get_frame_bytes(self):
        with self._lock:
            return self._latest_jpeg

    def update_config(self, ear_threshold=None, closed_frames_limit=None, esp32_ip=None):
        with self._lock:
            if ear_threshold is not None:
                val = float(ear_threshold)
                if not 0.10 <= val <= 0.45:
                    raise ValueError("EAR threshold must be between 0.10 and 0.45")
                self.ear_threshold = round(val, 3)
                if self._detector is not None:
                    self._detector.ear_threshold = self.ear_threshold

            if closed_frames_limit is not None:
                frames = int(closed_frames_limit)
                if not 5 <= frames <= 120:
                    raise ValueError("Closed frames limit must be between 5 and 120")
                self.closed_frames_limit = frames
                if self._detector is not None:
                    self._detector.closed_frames_limit = self.closed_frames_limit

            if esp32_ip is not None:
                cleaned_ip = str(esp32_ip).strip()
                if not _HOST_RE.match(cleaned_ip):
                    raise ValueError("Invalid ESP32 IP or hostname")
                self.iot.esp32_ip = cleaned_ip

    def get_status(self):
        with self._lock:
            return {
                "ear": self.current_ear,
                "ear_threshold": self.ear_threshold,
                "closed_frames": self.closed_frames,
                "closed_frames_limit": self.closed_frames_limit,
                "is_drowsy": self.is_drowsy,
                "alert_active": self.alert_active,
                "face_detected": self.face_detected,
                "camera_running": self.camera_running,
                "camera_paused": self.camera_paused,
                "camera_error": self.camera_error,
                "fps": self.fps,
                "session_alerts": self.session_alerts,
                "ear_history": list(self.ear_history),
                "iot": self.iot.get_status(),
            }


monitor = MonitorService()


def _generate_mjpeg():
    while True:
        frame_bytes = monitor.get_frame_bytes()
        if frame_bytes:
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
        time.sleep(0.035)


@app.route("/")
def index():
    monitor.ensure_started()
    resp = app.make_response(render_template("index.html"))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/video_feed")
def video_feed():
    monitor.ensure_started()
    return Response(_generate_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/status")
def api_status():
    return jsonify(monitor.get_status())


@app.route("/api/camera/toggle", methods=["POST"])
def api_camera_toggle():
    running = monitor.toggle_camera()
    return jsonify({"camera_running": running, "camera_paused": not running})


@app.route("/api/config", methods=["POST"])
def api_config():
    payload = request.get_json(silent=True) or {}
    try:
        monitor.update_config(
            ear_threshold=payload.get("ear_threshold"),
            closed_frames_limit=payload.get("closed_frames_limit"),
            esp32_ip=payload.get("esp32_ip"),
        )
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"ok": True, "status": monitor.get_status()})


@app.route("/api/iot/test", methods=["POST"])
def api_iot_test():
    payload = request.get_json(silent=True) or {}
    status = payload.get("status", "drowsy")
    if status not in ("drowsy", "normal"):
        return jsonify({"error": "Status must be 'drowsy' or 'normal'"}), 400
    ok = monitor.iot.send_alert_sync(status)
    return jsonify({"ok": ok, "iot": monitor.iot.get_status()})


@app.route("/api/events")
def api_events():
    events = []
    if os.path.exists(_LOG_ABS_PATH):
        with monitor.iot._lock:
            with open(_LOG_ABS_PATH, mode="r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ts = (row.get("Timestamp") or "").strip()
                    snapshot_name = None
                    if ts:
                        compact_ts = ts.replace("-", "").replace(":", "").replace(" ", "_")
                        candidate = f"alert_{compact_ts}.jpg"
                        if os.path.exists(os.path.join(_SNAPSHOT_ABS_DIR, candidate)):
                            snapshot_name = candidate
                    events.append({
                        "timestamp": ts,
                        "status": (row.get("Status") or "DROWSY").strip(),
                        "ear_value": row.get("EAR_Value", "0"),
                        "snapshot_url": f"/snapshots/{snapshot_name}" if snapshot_name else None,
                    })
    events.reverse()
    return jsonify({"total": len(events), "events": events[:50]})


@app.route("/snapshots/<path:filename>")
def serve_snapshot(filename):
    safe_name = os.path.basename(filename)
    if safe_name != filename or not safe_name.lower().endswith(".jpg"):
        return jsonify({"error": "Invalid snapshot filename"}), 400
    return send_from_directory(_SNAPSHOT_ABS_DIR, safe_name)


if __name__ == "__main__":
    monitor.start()
    print("Dashboard running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True, use_reloader=False)
