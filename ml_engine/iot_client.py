import requests
import threading
import csv
import os
from datetime import datetime
from config import ESP32_IP, LOG_FILE_PATH

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class IoTClient:
    """Manages HTTP alert delivery to the ESP32-S3 node and CSV event logging."""

    def __init__(self, esp32_ip=ESP32_IP, log_file_path=LOG_FILE_PATH):
        self.esp32_ip = esp32_ip
        if not os.path.isabs(log_file_path):
            log_file_path = os.path.join(_PROJECT_ROOT, log_file_path)
        self.log_file_path = log_file_path
        self._lock = threading.Lock()
        self.esp32_status = "unknown"
        self.last_sync_time = None
        self.last_error = None
        self.last_sent_status = "normal"
        self._init_csv()

    def _init_csv(self):
        # CSV file එක නැත්නම් headers සමඟ අලුතින් සාදයි
        log_dir = os.path.dirname(self.log_file_path)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        with self._lock:
            if not os.path.exists(self.log_file_path) or os.path.getsize(self.log_file_path) == 0:
                with open(self.log_file_path, mode='w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(["Timestamp", "Status", "EAR_Value"])

    def send_alert(self, status, ear_value=0.0, log_event=True):
        # Background thread එකක් හරහා ESP32 එකට HTTP request එක යවයි
        self.last_sent_status = status
        threading.Thread(target=self._http_request, args=(status,), daemon=True).start()

        if status == "drowsy" and log_event:
            self._log_event(status, ear_value)

    def send_alert_sync(self, status):
        """Sends an alert status synchronously and returns whether the ESP32 responded."""
        self.last_sent_status = status
        return self._http_request(status)

    def _http_request(self, status):
        target_ip = self.esp32_ip
        try:
            url = f"http://{target_ip}/alert?status={status}"
            response = requests.get(url, timeout=0.5)
            response.raise_for_status()
            with self._lock:
                self.esp32_status = "connected"
                self.last_sync_time = datetime.now().strftime("%H:%M:%S")
                self.last_error = None
            return True
        except requests.exceptions.RequestException as exc:
            with self._lock:
                self.esp32_status = "unreachable"
                self.last_sync_time = datetime.now().strftime("%H:%M:%S")
                self.last_error = str(exc)
            print(f"[WARNING] ESP32 ({target_ip}) සමඟ සම්බන්ධ වීමට නොහැකි විය.")
            return False

    def _log_event(self, status, ear_value):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            with open(self.log_file_path, mode='a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([timestamp, status.upper(), round(ear_value, 3)])

    def get_status(self):
        with self._lock:
            return {
                "esp32_ip": self.esp32_ip,
                "esp32_status": self.esp32_status,
                "last_sync_time": self.last_sync_time,
                "last_error": self.last_error,
                "last_sent_status": self.last_sent_status,
            }