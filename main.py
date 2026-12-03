import cv2
import os
from datetime import datetime
from config import CAMERA_INDEX, SNAPSHOT_DIR
from ml_engine.detector import DrowsinessDetector
from ml_engine.iot_client import IoTClient

def main():
    detector = DrowsinessDetector()
    iot = IoTClient()
    cap = cv2.VideoCapture(CAMERA_INDEX)
    alert_active = False

    print("System Started. Press 'q' to quit.")

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.flip(frame, 1)
        processed_frame, is_drowsy, avg_ear = detector.process_frame(frame)

        if is_drowsy and not alert_active:
            alert_active = True
            iot.send_alert("drowsy", avg_ear)
            
            # Alert වූ අවස්ථාවේ Snapshot එකක් save කිරීම
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            cv2.imwrite(os.path.join(SNAPSHOT_DIR, f"alert_{timestamp}.jpg"), processed_frame)

        elif not is_drowsy and alert_active:
            alert_active = False
            iot.send_alert("normal")

        cv2.imshow("Driver Drowsiness IoT System", processed_frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()