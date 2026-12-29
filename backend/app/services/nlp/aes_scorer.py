"""Automated Evaluation & Scoring (AES) engine + Unified Readiness Rubric."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.services.nlp.speech_metrics import SpeechMetrics, analyze_speech_delivery
from app.services.nlp.star_detector import detect_star_structure
from app.services.rag.embedder import EmbeddingService


@dataclass
class EvaluationResult:
    metrics: SpeechMetrics
    star: dict[str, Any]
    semantic_similarity: float
    keyword_coverage: float
    technical_score: float
    communication_score: float
    feedback_summary: str


def _pace_score(wpm: float, input_mode: str) -> float:
    """Optimal speaking pace: 120-155 WPM."""
    if input_mode != "voice" or wpm <= 0:
        return 82.0  # Neutral baseline when typing
    if 120.0 <= wpm <= 155.0:
        return 100.0
    if 105.0 <= wpm < 120.0:
        return 82.0 + (wpm - 105.0) * 1.2
    if 155.0 < wpm <= 175.0:
        return 100.0 - (wpm - 155.0) * 1.0
    if wpm < 105.0:
        return max(40.0, 82.0 - (105.0 - wpm) * 0.9)
    return max(40.0, 80.0 - (wpm - 175.0) * 0.85)


def evaluate_answer(
    *,
    transcript: str,
    question_type: str,
    ideal_rubric: str,
    expected_keywords: list[str],
    embedder: EmbeddingService,
    rag_context: str = "",
    input_mode: str = "text",
    audio_duration_sec: float = 0.0,
    pause_ratio: float = 0.0,
) -> EvaluationResult:
    metrics = analyze_speech_delivery(
        transcript,
        audio_duration_sec=audio_duration_sec,
        pause_ratio=pause_ratio,
        expected_keywords=expected_keywords,
    )
    star = detect_star_structure(transcript) if question_type == "behavioral" else {
        "S": False, "T": False, "A": False, "R": False, "score": 0.0, "missing": [],
    }

    # Technical Accuracy (0..100)
    reference_text = " ".join(part for part in (ideal_rubric, rag_context) if part).strip()
    if reference_text and transcript.strip():
        sim = embedder.cosine_similarity(transcript, reference_text)
    elif transcript.strip():
        sim = 0.55
    else:
        sim = 0.0

    kw_cov = (
        len(metrics.matched_keywords) / len(expected_keywords)
        if expected_keywords
        else min(1.0, sim * 1.1)
    )
    # Depth score rewards concise-but-substantive answers (30..180 words)
    if metrics.word_count == 0:
        depth = 0.0
    elif metrics.word_count < 12:
        depth = 30.0
    elif metrics.word_count < 30:
        depth = 58.0 + (metrics.word_count - 12) * 1.5
    elif metrics.word_count <= 220:
        depth = 92.0
    else:
        depth = 84.0

    # Normalize cosine similarity slightly upward because hashed TF/MiniLM scores rarely hit 1.0
    sim_scaled = min(100.0, sim * 135.0)
    if question_type == "behavioral":
        tech_score = star["score"] * 0.50 + sim_scaled * 0.30 + depth * 0.20
    else:
        tech_score = sim_scaled * 0.40 + (kw_cov * 100.0) * 0.42 + depth * 0.18
    tech_score = round(max(0.0, min(100.0, tech_score)), 1)

    # Communication & Verbal Delivery (0..100)
    if metrics.word_count == 0:
        comm_score = 0.0
    else:
        pace = _pace_score(metrics.wpm, input_mode)
        filler_ratio = metrics.filler_count / max(1, metrics.word_count)
        filler_penalty = min(32.0, filler_ratio * 260.0)
        pause_penalty = max(0.0, (metrics.pause_ratio - 0.22) * 60.0)
        ttr_bonus = 100.0 if 0.48 <= metrics.vocab_ttr <= 0.85 else 78.0
        sent_clarity = 95.0 if 8.0 <= metrics.avg_sentence_length <= 24.0 else 72.0

        base_comm = pace * 0.30 + ttr_bonus * 0.20 + sent_clarity * 0.25 + 88.0 * 0.25
        if question_type == "behavioral":
            base_comm = base_comm * 0.72 + star["score"] * 0.28
        comm_score = round(max(0.0, min(100.0, base_comm - filler_penalty - pause_penalty)), 1)

    # Actionable concise summary
    notes: list[str] = []
    if metrics.word_count < 20:
        notes.append("Expand your answer with concrete implementation details or examples.")
    if metrics.missing_keywords and question_type != "behavioral":
        notes.append(f"Consider covering: {', '.join(metrics.missing_keywords[:3])}.")
    if metrics.filler_count >= 3:
        notes.append(f"Watch filler words ({metrics.filler_count} detected); pause briefly instead.")
    if input_mode == "voice" and metrics.wpm > 0:
        if metrics.wpm < 110:
            notes.append(f"Speaking pace ({metrics.wpm:.0f} WPM) is a bit slow; aim for 120–155 WPM.")
        elif metrics.wpm > 165:
            notes.append(f"Speaking pace ({metrics.wpm:.0f} WPM) is slightly fast; slow down for clarity.")
    if question_type == "behavioral" and star["missing"]:
        notes.append(f"Strengthen STAR structure by adding: {', '.join(star['missing'])}.")
    if not notes:
        notes.append("Clear, well-structured answer with strong concept alignment.")

    return EvaluationResult(
        metrics=metrics,
        star=star,
        semantic_similarity=round(sim, 3),
        keyword_coverage=round(kw_cov, 3),
        technical_score=tech_score,
        communication_score=comm_score,
        feedback_summary=" ".join(notes),
    )


def compute_unified_readiness(
    *,
    technical_score: float,
    communication_score: float,
    behavior_score: float | None,
) -> dict[str, Any]:
    """Apply the capstone rubric: 45% Technical/Coding, 30% Communication, 25% Behavior."""
    if behavior_score is None:
        # Transparently re-normalize active pillars when camera-off fallback is used
        overall = (technical_score * (0.45 / 0.75)) + (communication_score * (0.30 / 0.75))
        return {
            "overall_readiness_score": round(max(0.0, min(100.0, overall)), 1),
            "weights_applied": {"technical": 0.60, "communication": 0.40, "behavior": 0.0},
            "camera_off_adjusted": True,
        }

    overall = (
        technical_score * 0.45
        + communication_score * 0.30
        + behavior_score * 0.25
    )
    return {
        "overall_readiness_score": round(max(0.0, min(100.0, overall)), 1),
        "weights_applied": {"technical": 0.45, "communication": 0.30, "behavior": 0.25},
        "camera_off_adjusted": False,
    }
