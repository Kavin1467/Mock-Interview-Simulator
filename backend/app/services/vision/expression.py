"""Geometric facial expression & attitude heuristic classifier from face landmarks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


@dataclass
class ExpressionEstimate:
    dominant_emotion: str  # 'neutral' | 'happy' | 'stressed' | 'surprised' | 'unknown'
    emotion_scores: dict[str, float]
    composure_score: float


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def estimate_expression(landmarks: Sequence[tuple[float, float]]) -> ExpressionEstimate:
    """Classify engagement/positivity/stress/surprise using scale-invariant Face Mesh ratios.

    Expected MediaPipe 468-landmark indices:
      33/263: outer eye corners, 159/145: left eye lids, 386/374: right eye lids
      61/291: mouth corners, 13/14: inner upper/lower lip
      70/105/107: left brow, 300/334/336: right brow
      10/152: forehead/chin (face height reference)
    """
    if len(landmarks) < 400:
        return ExpressionEstimate(
            dominant_emotion="unknown",
            emotion_scores={"neutral": 0.0, "happy": 0.0, "stressed": 0.0, "surprised": 0.0},
            composure_score=50.0,
        )

    left_eye_outer = landmarks[33]
    right_eye_outer = landmarks[263]
    interocular = _dist(left_eye_outer, right_eye_outer)
    if interocular < 1e-4:
        return ExpressionEstimate(
            dominant_emotion="unknown",
            emotion_scores={"neutral": 0.0, "happy": 0.0, "stressed": 0.0, "surprised": 0.0},
            composure_score=50.0,
        )

    face_height = max(_dist(landmarks[10], landmarks[152]), interocular * 1.1)

    # Mouth geometry (smile vs neutral vs open surprise)
    mouth_left = landmarks[61]
    mouth_right = landmarks[291]
    lip_top = landmarks[13]
    lip_bottom = landmarks[14]
    mouth_width = _dist(mouth_left, mouth_right) / interocular
    mouth_open = _dist(lip_top, lip_bottom) / face_height
    mouth_center_y = (lip_top[1] + lip_bottom[1]) * 0.5
    corners_avg_y = (mouth_left[1] + mouth_right[1]) * 0.5
    # In image coords smaller Y is higher -> positive smile_lift means corners raised above center
    smile_lift = (mouth_center_y - corners_avg_y) / face_height

    # Eye openness (EAR normalized by interocular)
    left_ear = _dist(landmarks[159], landmarks[145]) / interocular
    right_ear = _dist(landmarks[386], landmarks[374]) / interocular
    avg_ear = (left_ear + right_ear) * 0.5

    # Brow furrow / tension (inner brows closer together & lower relative to eyes)
    brow_dist = _dist(landmarks[107], landmarks[336]) / interocular
    left_brow_gap = (landmarks[159][1] - landmarks[105][1]) / face_height
    right_brow_gap = (landmarks[386][1] - landmarks[334][1]) / face_height
    avg_brow_gap = (left_brow_gap + right_brow_gap) * 0.5

    # Raw heuristic activations
    happy_raw = _clamp01((smile_lift - 0.008) / 0.045) * 0.7 + _clamp01((mouth_width - 0.58) / 0.18) * 0.3
    surprised_raw = _clamp01((mouth_open - 0.065) / 0.09) * 0.55 + _clamp01((avg_ear - 0.135) / 0.05) * 0.25 + _clamp01((avg_brow_gap - 0.115) / 0.04) * 0.20
    frown_drop = _clamp01((-smile_lift - 0.008) / 0.035)
    brow_pinch = _clamp01((0.36 - brow_dist) / 0.10)
    brow_low = _clamp01((0.088 - avg_brow_gap) / 0.032)
    stressed_raw = _clamp01(frown_drop * 0.45 + brow_pinch * 0.35 + brow_low * 0.20)
    neutral_raw = _clamp01(1.0 - max(happy_raw, surprised_raw, stressed_raw) * 0.85)

    total = happy_raw + surprised_raw + stressed_raw + neutral_raw
    if total <= 1e-6:
        scores = {"neutral": 1.0, "happy": 0.0, "stressed": 0.0, "surprised": 0.0}
    else:
        scores = {
            "neutral": round(neutral_raw / total, 3),
            "happy": round(happy_raw / total, 3),
            "stressed": round(stressed_raw / total, 3),
            "surprised": round(surprised_raw / total, 3),
        }

    dominant = max(scores, key=scores.get)
    # Composure rewards calm neutral + positive smiling, penalizes stress/surprise spikes
    composure = (
        scores["neutral"] * 84.0
        + scores["happy"] * 96.0
        + scores["surprised"] * 52.0
        + scores["stressed"] * 38.0
    )
    return ExpressionEstimate(
        dominant_emotion=dominant,
        emotion_scores=scores,
        composure_score=round(max(0.0, min(100.0, composure)), 1),
    )
