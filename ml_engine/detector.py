import os
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np
from config import EAR_THRESHOLD, CLOSED_FRAMES_LIMIT

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DrowsinessDetector:
    """Detects driver drowsiness from facial eye landmarks using Eye Aspect Ratio (EAR)."""

    def __init__(
        self,
        model_path="face_landmarker.task",
        ear_threshold=EAR_THRESHOLD,
        closed_frames_limit=CLOSED_FRAMES_LIMIT,
    ):
        if not os.path.exists(model_path):
            candidate = os.path.join(_PROJECT_ROOT, model_path)
            if os.path.exists(candidate):
                model_path = candidate

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.detector = vision.FaceLandmarker.create_from_options(options)

        self.LEFT_EYE = [362, 385, 387, 263, 373, 380]
        self.RIGHT_EYE = [33, 160, 158, 133, 153, 144]
        self.ear_threshold = float(ear_threshold)
        self.closed_frames_limit = int(closed_frames_limit)
        self.closed_frames = 0
        self.face_detected = False
        self.last_ear = 0.0
        self.is_drowsy = False

    def _calculate_ear(self, landmarks, eye_indices, img_w, img_h):
        coords = [(int(landmarks[i].x * img_w), int(landmarks[i].y * img_h)) for i in eye_indices]
        v1 = np.linalg.norm(np.array(coords[1]) - np.array(coords[5]))
        v2 = np.linalg.norm(np.array(coords[2]) - np.array(coords[4]))
        h = np.linalg.norm(np.array(coords[0]) - np.array(coords[3]))
        if h == 0:
            return 0.0, coords
        ear = (v1 + v2) / (2.0 * h)
        return float(ear), coords

    def process_frame(self, frame):
        img_h, img_w, _ = frame.shape
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # OpenCV frame එක MediaPipe Image format එකට හැරවීම
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        detection_result = self.detector.detect(mp_image)

        is_drowsy = False
        avg_ear = 0.0

        if detection_result.face_landmarks:
            self.face_detected = True
            landmarks = detection_result.face_landmarks[0]
            left_ear, left_coords = self._calculate_ear(landmarks, self.LEFT_EYE, img_w, img_h)
            right_ear, right_coords = self._calculate_ear(landmarks, self.RIGHT_EYE, img_w, img_h)
            avg_ear = (left_ear + right_ear) / 2.0

            # ඇස් වටා තිත් ඇඳීම
            for pt in left_coords + right_coords:
                cv2.circle(frame, pt, 2, (0, 255, 0), -1)

            if avg_ear < self.ear_threshold:
                self.closed_frames += 1
                if self.closed_frames >= self.closed_frames_limit:
                    is_drowsy = True
                    cv2.putText(frame, "DROWSINESS ALERT!", (30, 80),
                                cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
            else:
                self.closed_frames = 0

            cv2.putText(frame, f"EAR: {avg_ear:.2f}", (30, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        else:
            self.face_detected = False
            self.closed_frames = 0

        self.last_ear = avg_ear
        self.is_drowsy = is_drowsy
        return frame, is_drowsy, avg_ear