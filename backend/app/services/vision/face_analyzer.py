"""Multimodal face, gaze/eye-contact, head-pose, expression & posture frame analyzer.

Backends (in priority order):
  1. MediaPipe Face Mesh (`mp.solutions.face_mesh` with refine_landmarks=True for iris tracking)
  2. MediaPipe Face Landmarker (`mp.tasks.vision.FaceLandmarker` if local .task model cached)
  3. OpenCV Haar Cascade fallback (centeredness, roll/framing, movement heuristics)
"""

from __future__ import annotations

import logging
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.services.vision.expression import estimate_expression
from app.services.vision.posture import PostureTracker

logger = logging.getLogger(__name__)

# Generic 3D face model points (mm) for cv2.solvePnP head pose estimation
_FACE_3D_MODEL = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip (1)
        (0.0, -330.0, -65.0),     # Chin (152)
        (-225.0, 170.0, -135.0),  # Left eye outer corner (33)
        (225.0, 170.0, -135.0),   # Right eye outer corner (263)
        (-150.0, -150.0, -125.0), # Left mouth corner (61)
        (150.0, -150.0, -125.0),  # Right mouth corner (291)
    ],
    dtype=np.float64,
)
_POSE_INDICES = (1, 152, 33, 263, 61, 291)


@dataclass
class BehaviorSample:
    timestamp_ms: int
    face_detected: bool
    eye_contact_score: float | None
    gaze_pitch_deg: float | None
    gaze_yaw_deg: float | None
    gaze_roll_deg: float | None
    dominant_emotion: str
    emotion_scores: dict[str, float]
    composure_score: float | None
    posture_score: float | None
    shoulder_tilt_deg: float | None
    head_movement_score: float | None
    is_nodding: bool
    confidence_proxy: float | None
    analyzer_backend: str
    nudge: str  # 'good' | 'look_at_camera' | 'relax_posture' | 'steady_head' | 'face_missing'

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_nudge(sample: BehaviorSample) -> str:
    if not sample.face_detected:
        return "face_missing"
    if sample.eye_contact_score is not None and sample.eye_contact_score < 58.0:
        return "look_at_camera"
    if sample.posture_score is not None and sample.posture_score < 60.0:
        return "relax_posture"
    if sample.head_movement_score is not None and sample.head_movement_score < 55.0:
        return "steady_head"
    return "good"


def _compute_head_pose_pnp(
    cv2_mod: Any,
    landmarks_px: list[tuple[float, float]],
    width: int,
    height: int,
) -> tuple[float, float, float]:
    """Estimate (pitch, yaw, roll) in degrees using solvePnP."""
    pts_2d = np.array([landmarks_px[i] for i in _POSE_INDICES], dtype=np.float64)
    focal = float(width)
    cam_matrix = np.array(
        [[focal, 0.0, width * 0.5], [0.0, focal, height * 0.5], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)
    ok, rvec, _tvec = cv2_mod.solvePnP(
        _FACE_3D_MODEL, pts_2d, cam_matrix, dist_coeffs, flags=cv2_mod.SOLVEPNP_ITERATIVE
    )
    if not ok:
        return 0.0, 0.0, 0.0
    rmat, _ = cv2_mod.Rodrigues(rvec)
    angles, *_ = cv2_mod.RQDecomp3x3(rmat)
    pitch = max(-60.0, min(60.0, float(angles[0])))
    yaw = max(-60.0, min(60.0, float(angles[1])))
    roll = max(-45.0, min(45.0, float(angles[2])))
    return round(pitch, 1), round(yaw, 1), round(roll, 1)


def _compute_iris_gaze_offset(landmarks: list[tuple[float, float]]) -> float:
    """Return normalized horizontal iris deviation from eye center (0 = dead center)."""
    if len(landmarks) < 474:
        return 0.0
    # Left eye: 33 outer, 133 inner, 468 iris center
    lx_min, lx_max = min(landmarks[33][0], landmarks[133][0]), max(landmarks[33][0], landmarks[133][0])
    lw = max(1e-4, lx_max - lx_min)
    l_ratio = (landmarks[468][0] - lx_min) / lw
    # Right eye: 362 inner, 263 outer, 473 iris center
    rx_min, rx_max = min(landmarks[362][0], landmarks[263][0]), max(landmarks[362][0], landmarks[263][0])
    rw = max(1e-4, rx_max - rx_min)
    r_ratio = (landmarks[473][0] - rx_min) / rw
    avg_offset = (abs(l_ratio - 0.5) + abs(r_ratio - 0.5)) * 0.5
    return min(0.5, avg_offset)


class FaceBehaviorAnalyzer:
    """Processes BGR OpenCV frames into lightweight BehaviorSample telemetry."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = (models_dir / "mediapipe") if models_dir else None
        self.posture = PostureTracker()
        self._cv2 = None
        self._face_mesh = None
        self._face_landmarker = None
        self._haar = None
        self._backend = "none"
        self._init_backends()

    @property
    def backend_name(self) -> str:
        return self._backend

    def reset(self) -> None:
        self.posture.reset()

    def _init_backends(self) -> None:
        try:
            import cv2

            self._cv2 = cv2
        except ImportError:
            logger.warning("OpenCV (cv2) not installed; vision analyzer inactive.")
            return

        # 1. Try MediaPipe Face Mesh (solutions API)
        try:
            import mediapipe as mp

            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
                self._face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=False,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
                self._backend = "mediapipe_face_mesh"
                logger.info("Initialized MediaPipe Face Mesh (468+10 iris landmarks).")
                return

            # 2. Try MediaPipe Tasks FaceLandmarker if local .task file exists
            if self.models_dir and hasattr(mp, "tasks"):
                task_path = self.models_dir / "face_landmarker.task"
                if task_path.exists():
                    from mediapipe.tasks.python import BaseOptions, vision

                    opts = vision.FaceLandmarkerOptions(
                        base_options=BaseOptions(model_asset_path=str(task_path)),
                        num_faces=1,
                    )
                    self._face_landmarker = vision.FaceLandmarker.create_from_options(opts)
                    self._backend = "mediapipe_tasks_landmarker"
                    logger.info("Initialized MediaPipe Tasks FaceLandmarker.")
                    return
        except Exception as exc:
            logger.warning("MediaPipe init skipped (%s); falling back to OpenCV Haar.", exc)

        # 3. Fallback: OpenCV Haar Cascade
        try:
            xml = Path(self._cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            if xml.exists():
                cascade = self._cv2.CascadeClassifier(str(xml))
                if not cascade.empty():
                    self._haar = cascade
                    self._backend = "opencv_haar_fallback"
                    logger.info("Initialized OpenCV Haar fallback analyzer.")
        except Exception as exc:
            logger.warning("OpenCV Haar init failed: %s", exc)

    def close(self) -> None:
        if self._face_mesh is not None:
            try:
                self._face_mesh.close()
            except Exception:
                pass
            self._face_mesh = None
        if self._face_landmarker is not None:
            try:
                self._face_landmarker.close()
            except Exception:
                pass
            self._face_landmarker = None

    def _from_landmarks(
        self,
        landmarks_norm: list[tuple[float, float]],
        width: int,
        height: int,
        timestamp_ms: int,
    ) -> BehaviorSample:
        landmarks_px = [(x * width, y * height) for x, y in landmarks_norm]
        pitch, yaw, roll = _compute_head_pose_pnp(self._cv2, landmarks_px, width, height)
        iris_offset = _compute_iris_gaze_offset(landmarks_norm)

        # Eye contact rewards small yaw/pitch angles + centered iris
        pose_penalty = max(0.0, (abs(yaw) - 8.0) * 2.2) + max(0.0, (abs(pitch) - 10.0) * 1.9)
        iris_penalty = max(0.0, (iris_offset - 0.08) * 165.0)
        eye_contact = max(0.0, min(100.0, 100.0 - pose_penalty - iris_penalty))

        expr = estimate_expression(landmarks_norm)

        # Interocular distance normalized by width for leaning proximity
        interocular_norm = math.hypot(
            landmarks_norm[33][0] - landmarks_norm[263][0],
            landmarks_norm[33][1] - landmarks_norm[263][1],
        )
        posture_est = self.posture.update(
            nose_xy=landmarks_norm[1],
            eye_roll_deg=roll,
            face_scale=interocular_norm,
        )

        # Weighted Behavior & Attitude confidence proxy
        confidence = (
            eye_contact * 0.40
            + expr.composure_score * 0.30
            + posture_est.posture_score * 0.20
            + posture_est.head_movement_score * 0.10
        )

        sample = BehaviorSample(
            timestamp_ms=timestamp_ms,
            face_detected=True,
            eye_contact_score=round(eye_contact, 1),
            gaze_pitch_deg=pitch,
            gaze_yaw_deg=yaw,
            gaze_roll_deg=roll,
            dominant_emotion=expr.dominant_emotion,
            emotion_scores=expr.emotion_scores,
            composure_score=expr.composure_score,
            posture_score=posture_est.posture_score,
            shoulder_tilt_deg=posture_est.shoulder_tilt_deg,
            head_movement_score=posture_est.head_movement_score,
            is_nodding=posture_est.is_nodding,
            confidence_proxy=round(max(0.0, min(100.0, confidence)), 1),
            analyzer_backend=self._backend,
            nudge="good",
        )
        sample.nudge = _compute_nudge(sample)
        return sample

    def _missing_face(self, timestamp_ms: int) -> BehaviorSample:
        return BehaviorSample(
            timestamp_ms=timestamp_ms,
            face_detected=False,
            eye_contact_score=None,
            gaze_pitch_deg=None,
            gaze_yaw_deg=None,
            gaze_roll_deg=None,
            dominant_emotion="unknown",
            emotion_scores={},
            composure_score=None,
            posture_score=None,
            shoulder_tilt_deg=None,
            head_movement_score=None,
            is_nodding=False,
            confidence_proxy=None,
            analyzer_backend=self._backend,
            nudge="face_missing",
        )

    def analyze_frame(self, bgr_frame: np.ndarray, timestamp_ms: int) -> BehaviorSample:
        if self._cv2 is None or bgr_frame is None or bgr_frame.size == 0:
            return self._missing_face(timestamp_ms)

        h, w = bgr_frame.shape[:2]

        if self._face_mesh is not None:
            rgb = self._cv2.cvtColor(bgr_frame, self._cv2.COLOR_BGR2RGB)
            result = self._face_mesh.process(rgb)
            if not result.multi_face_landmarks:
                return self._missing_face(timestamp_ms)
            pts = [(lm.x, lm.y) for lm in result.multi_face_landmarks[0].landmark]
            return self._from_landmarks(pts, w, h, timestamp_ms)

        if self._face_landmarker is not None:
            import mediapipe as mp

            rgb = self._cv2.cvtColor(bgr_frame, self._cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._face_landmarker.detect(mp_img)
            if not result.face_landmarks:
                return self._missing_face(timestamp_ms)
            pts = [(lm.x, lm.y) for lm in result.face_landmarks[0]]
            return self._from_landmarks(pts, w, h, timestamp_ms)

        if self._haar is not None:
            gray = self._cv2.cvtColor(bgr_frame, self._cv2.COLOR_BGR2GRAY)
            faces = self._haar.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(60, 60))
            if len(faces) == 0:
                return self._missing_face(timestamp_ms)
            # Pick largest detected face
            fx, fy, fw, fh = max(faces, key=lambda box: box[2] * box[3])
            cx = (fx + fw * 0.5) / w
            cy = (fy + fh * 0.5) / h
            yaw_proxy = max(-45.0, min(45.0, (cx - 0.5) * 65.0))
            pitch_proxy = max(-35.0, min(35.0, (cy - 0.45) * 55.0))
            eye_contact = max(25.0, min(100.0, 100.0 - abs(yaw_proxy) * 1.4 - abs(pitch_proxy) * 1.1))
            posture_est = self.posture.update(nose_xy=(cx, cy), eye_roll_deg=0.0, face_scale=(fw / w) * 0.45)
            confidence = eye_contact * 0.45 + 80.0 * 0.25 + posture_est.posture_score * 0.20 + posture_est.head_movement_score * 0.10
            sample = BehaviorSample(
                timestamp_ms=timestamp_ms,
                face_detected=True,
                eye_contact_score=round(eye_contact, 1),
                gaze_pitch_deg=round(pitch_proxy, 1),
                gaze_yaw_deg=round(yaw_proxy, 1),
                gaze_roll_deg=0.0,
                dominant_emotion="neutral",
                emotion_scores={"neutral": 0.85, "happy": 0.10, "stressed": 0.03, "surprised": 0.02},
                composure_score=82.0,
                posture_score=posture_est.posture_score,
                shoulder_tilt_deg=0.0,
                head_movement_score=posture_est.head_movement_score,
                is_nodding=posture_est.is_nodding,
                confidence_proxy=round(max(0.0, min(100.0, confidence)), 1),
                analyzer_backend=self._backend,
                nudge="good",
            )
            sample.nudge = _compute_nudge(sample)
            return sample

        return self._missing_face(timestamp_ms)
