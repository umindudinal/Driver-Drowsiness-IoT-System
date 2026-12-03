# ESP32-S3 Network Settings
ESP32_IP = "192.168.43.48"  # <-- ඔබේ ESP32-S3 එකේ IP Address එක මෙතනට දාන්න

# Drowsiness Detection Thresholds
EAR_THRESHOLD = 0.22        # ඇස් පියවී ඇති බව හඳුනාගන්නා EAR සීමාව
CLOSED_FRAMES_LIMIT = 20    # එක දිගට frames 20ක් ඇස් පියවී තිබුණොත් Alert වේ

# Camera & Logging Paths
CAMERA_INDEX = 0
LOG_FILE_PATH = "logs/drowsiness_events.csv"
SNAPSHOT_DIR = "logs/snapshots"