"""Posture alignment, slouch detection, head fidgeting, and nodding tracker."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass


@dataclass
class PostureEstimate:
    posture_score: float
    shoulder_tilt_deg: float
    head_movement_score: float
    is_nodding: bool


class PostureTracker:
    """Tracks rolling head position & tilt to detect slouching, leaning, fidgeting, and nodding."""

    def __init__(self, history_size: int = 12) -> None:
        self._nose_history: deque[tuple[float, float]] = deque(maxlen=history_size)
        self._baseline_y: float | None = None

    def reset(self) -> None:
        self._nose_history.clear()
        self._baseline_y = None

    def update(
        self,
        *,
        nose_xy: tuple[float, float],
        eye_roll_deg: float,
        face_scale: float,
    ) -> PostureEstimate:
        """Compute posture & steadiness from normalized (0..1) nose position and head roll.

        face_scale: inter-ocular distance / frame width (used to sense leaning too far/close).
        """
        nx, ny = nose_xy
        self._nose_history.append((nx, ny))

        if self._baseline_y is None:
            self._baseline_y = ny
        else:
            # Very slow adaptive baseline so gradual camera adjustment doesn't permanently penalize
            self._baseline_y = self._baseline_y * 0.992 + ny * 0.008

        # Head/shoulder tilt penalty (ideal < 5 degrees)
        tilt_abs = abs(eye_roll_deg)
        tilt_penalty = max(0.0, (tilt_abs - 4.5) * 2.8)

        # Horizontal centering penalty (centered between 0.34 and 0.66 is comfortable)
        center_offset = abs(nx - 0.5)
        center_penalty = max(0.0, (center_offset - 0.14) * 140.0)

        # Vertical slouching penalty (head sitting noticeably low or drooping below baseline)
        slouch_drop = max(0.0, ny - self._baseline_y - 0.06)
        frame_low = max(0.0, ny - 0.62)
        slouch_penalty = slouch_drop * 180.0 + frame_low * 110.0

        # Distance penalty (too close/far from webcam)
        distance_penalty = 0.0
        if face_scale > 0:
            if face_scale < 0.065:
                distance_penalty = (0.065 - face_scale) * 320.0
            elif face_scale > 0.28:
                distance_penalty = (face_scale - 0.28) * 160.0

        posture_score = max(
            0.0,
            min(100.0, 100.0 - tilt_penalty - center_penalty - slouch_penalty - distance_penalty),
        )

        # Rolling fidgeting vs calm steadiness score
        head_movement_score = 92.0
        is_nodding = False
        if len(self._nose_history) >= 4:
            pts = list(self._nose_history)
            steps = [
                math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
                for i in range(1, len(pts))
            ]
            avg_step = sum(steps) / len(steps)
            # Small subtle vertical oscillation indicates nodding, not fidgeting
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            x_span = max(xs) - min(xs)
            y_span = max(ys) - min(ys)
            if 0.025 <= y_span <= 0.10 and y_span > x_span * 1.8:
                is_nodding = True
            # Penalize rapid lateral/erratic movement
            raw_penalty = max(0.0, (avg_step - 0.012) * 1400.0)
            if is_nodding:
                raw_penalty *= 0.35
            head_movement_score = max(15.0, min(100.0, 100.0 - raw_penalty))

        return PostureEstimate(
            posture_score=round(posture_score, 1),
            shoulder_tilt_deg=round(eye_roll_deg, 1),
            head_movement_score=round(head_movement_score, 1),
            is_nodding=is_nodding,
        )
