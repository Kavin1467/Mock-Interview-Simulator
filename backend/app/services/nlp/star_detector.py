"""STAR method (Situation, Task, Action, Result) detector for behavioral answers."""

from __future__ import annotations

import re
from typing import Any

_PATTERNS = {
    "S": [
        r"\b(when i was|during my|in my previous|at my last|last year|on a project|in college|while working|faced a situation|the context was)\b",
    ],
    "T": [
        r"\b(my responsibility|my task|i was tasked|goal was|objective was|needed to|had to|challenge was|assigned to|problem was)\b",
    ],
    "A": [
        r"\b(i built|i designed|i implemented|i led|i refactored|i debugged|i collaborated|i organized|i created|i analyzed|i migrated|i decided|i wrote|steps i took)\b",
    ],
    "R": [
        r"\b(as a result|resulted in|improved|reduced|increased|achieved|delivered|saved|launched|learned|outcome|successfully|faster|percent|%)\b",
        r"\b\d+\s*(%|x|ms|s|sec|seconds|minutes|hours|days|users|requests)\b",
    ],
}

_LABELS = {"S": "Situation", "T": "Task", "A": "Action", "R": "Result"}


def detect_star_structure(transcript: str) -> dict[str, Any]:
    """Return STAR component booleans, percentage score, and missing elements."""
    lower = transcript.lower()
    present: dict[str, bool] = {}
    for code, regexes in _PATTERNS.items():
        present[code] = any(re.search(pat, lower) for pat in regexes)

    # Slight extra credit if concrete metrics appear for Result
    count = sum(1 for v in present.values() if v)
    score = round((count / 4.0) * 100.0, 1)
    missing = [_LABELS[k] for k, v in present.items() if not v]

    return {
        "S": present["S"],
        "T": present["T"],
        "A": present["A"],
        "R": present["R"],
        "score": score,
        "missing": missing,
    }
