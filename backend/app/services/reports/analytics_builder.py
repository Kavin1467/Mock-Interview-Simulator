"""Aggregates Q&A, Quiz, Coding, Behavior & Resume-JD gap data into a unified report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.db.repositories.behavior_repo import BehaviorRepository
from app.db.repositories.coding_repo import CodingRepository
from app.db.repositories.interview_repo import InterviewRepository
from app.db.repositories.quiz_repo import QuizRepository
from app.db.repositories.reports_repo import ReportsRepository
from app.db.repositories.sessions_repo import SessionsRepository
from app.services.nlp.aes_scorer import compute_unified_readiness
from app.services.rag.pipeline import RagPipeline


def _build_recommendations(
    *,
    technical_pillar: float,
    quiz_accuracy: float | None,
    coding_score: float | None,
    communication_pillar: float,
    avg_wpm: float | None,
    total_fillers: int,
    behavior_summary: dict[str, Any],
    gap: dict[str, Any],
) -> list[str]:
    recs: list[str] = []

    if gap.get("missing_skills"):
        top_missing = ", ".join(gap["missing_skills"][:3])
        recs.append(f"Close your JD skill gap by reviewing hands-on fundamentals for: {top_missing}.")

    if total_fillers >= 4:
        recs.append(f"Reduce filler words ({total_fillers} detected). Practice a brief 1-second silent pause between thoughts.")

    if avg_wpm and avg_wpm > 0:
        if avg_wpm < 115:
            recs.append(f"Increase speaking energy slightly (avg {avg_wpm:.0f} WPM; target 120–155 WPM).")
        elif avg_wpm > 165:
            recs.append(f"Slow your speaking pace slightly (avg {avg_wpm:.0f} WPM; target 120–155 WPM).")

    if coding_score is not None and coding_score < 80:
        recs.append("Practice edge-case testing and dry-running inputs before submitting live code solutions.")

    if quiz_accuracy is not None and quiz_accuracy < 75:
        recs.append("Review core CS fundamentals and explanations for missed MCQ quiz topics.")

    eye_avg = behavior_summary.get("eye_contact_avg")
    if eye_avg is not None and eye_avg < 70:
        recs.append(f"Improve camera eye contact (avg {eye_avg:.0f}%). Position your webcam near eye level.")

    posture_avg = behavior_summary.get("posture_avg")
    if posture_avg is not None and posture_avg < 70:
        recs.append(f"Keep shoulders level and head centered (posture avg {posture_avg:.0f}%).")

    if technical_pillar < 70 and not recs:
        recs.append("Structure technical answers with concept definition, architecture trade-off, and concrete project example.")

    if communication_pillar >= 82 and technical_pillar >= 80 and len(recs) < 3:
        recs.append("Strong baseline! Step up to Advanced difficulty or target a tougher Job Description next.")

    if len(recs) < 3:
        recs.append("Use the STAR framework (Situation, Task, Action, Result) with quantifiable impact for behavioral prompts.")

    return recs[:5]


def build_session_analytics(
    *,
    session_id: str,
    db_path: Path,
    rag: RagPipeline,
) -> dict[str, Any]:
    s_repo = SessionsRepository(db_path)
    i_repo = InterviewRepository(db_path)
    q_repo = QuizRepository(db_path)
    c_repo = CodingRepository(db_path)
    b_repo = BehaviorRepository(db_path)
    r_repo = ReportsRepository(db_path)

    session = s_repo.get_by_id(session_id)
    if not session:
        raise ValueError("Session not found.")

    qa_items = i_repo.list_questions_with_responses(session_id)
    responses = [q["response"] for q in qa_items if q.get("response")]

    qa_tech_avg = (
        round(sum(r["technical_score"] for r in responses) / len(responses), 1)
        if responses
        else 0.0
    )
    comm_avg = (
        round(sum(r["communication_score"] for r in responses) / len(responses), 1)
        if responses
        else 0.0
    )
    voice_wpms = [r["wpm"] for r in responses if r["wpm"] and r["wpm"] > 0]
    avg_wpm = round(sum(voice_wpms) / len(voice_wpms), 1) if voice_wpms else None
    total_fillers = sum(int(r["filler_count"] or 0) for r in responses)

    quiz_summary = q_repo.summarize_session(session_id)
    quiz_accuracy = quiz_summary["accuracy_pct"]

    coding_subs = c_repo.list_by_session(session_id)
    coding_score = c_repo.best_score_for_session(session_id)

    # Blend active technical signals (Q&A AES, Quiz, Coding)
    tech_parts: list[tuple[float, float]] = []
    if responses:
        tech_parts.append((qa_tech_avg, 0.50))
    if coding_score is not None:
        tech_parts.append((coding_score, 0.30))
    if quiz_accuracy is not None:
        tech_parts.append((quiz_accuracy, 0.20))

    if tech_parts:
        weight_sum = sum(w for _, w in tech_parts)
        technical_pillar = round(sum(score * w for score, w in tech_parts) / weight_sum, 1)
    else:
        technical_pillar = 0.0

    # Behavior metrics
    behavior_summary = b_repo.summarize_session(session_id)
    behavior_samples = b_repo.list_by_session(session_id, limit=300)
    behavior_pillar = behavior_summary["behavior_pillar_score"]

    # Unified Readiness Rubric (45/30/25 or transparent 60/40 fallback if camera off)
    rubric = compute_unified_readiness(
        technical_score=technical_pillar,
        communication_score=comm_avg,
        behavior_score=behavior_pillar,
    )

    # Resume-to-JD Skill Gap (if both linked)
    gap: dict[str, Any] = {}
    if session.get("resume_doc_id") and session.get("jd_doc_id"):
        try:
            gap = rag.analyze_skill_gap(session["resume_doc_id"], session["jd_doc_id"])
        except Exception:
            gap = {}

    recommendations = _build_recommendations(
        technical_pillar=technical_pillar,
        quiz_accuracy=quiz_accuracy,
        coding_score=coding_score,
        communication_pillar=comm_avg,
        avg_wpm=avg_wpm,
        total_fillers=total_fillers,
        behavior_summary=behavior_summary,
        gap=gap,
    )

    radar_breakdown = {
        "Technical": technical_pillar,
        "Coding": coding_score if coding_score is not None else qa_tech_avg,
        "Communication": comm_avg,
        "Eye Contact": behavior_summary["eye_contact_avg"] or 0.0,
        "Composure": behavior_summary["composure_avg"] or 0.0,
        "Posture": behavior_summary["posture_avg"] or 0.0,
    }

    report = r_repo.upsert_report(
        session_id=session_id,
        data={
            "overall_readiness_score": rubric["overall_readiness_score"],
            "technical_pillar_score": technical_pillar,
            "quiz_accuracy_score": quiz_accuracy,
            "coding_score": coding_score,
            "communication_pillar_score": comm_avg,
            "behavior_pillar_score": behavior_pillar,
            "eye_contact_avg": behavior_summary["eye_contact_avg"],
            "composure_avg": behavior_summary["composure_avg"],
            "posture_avg": behavior_summary["posture_avg"],
            "avg_wpm": avg_wpm,
            "total_fillers": total_fillers,
            "resume_jd_gap": gap,
            "radar_breakdown": radar_breakdown,
            "recommendations": recommendations,
        },
    )

    radar_data = [{"metric": k, "score": v} for k, v in radar_breakdown.items()]
    timeline_data = [
        {
            "sec": round(s["timestamp_ms"] / 1000.0, 1),
            "confidence": s.get("confidence_proxy") or 0,
            "eye_contact": s.get("eye_contact_score") or 0,
            "posture": s.get("posture_score") or 0,
        }
        for s in behavior_samples
        if s.get("face_detected")
    ]

    return {
        "session": session,
        "report": report,
        "weights_applied": rubric["weights_applied"],
        "camera_off_adjusted": rubric["camera_off_adjusted"],
        "radar_data": radar_data,
        "behavior_timeline": timeline_data,
        "behavior_summary": behavior_summary,
        "quiz_summary": quiz_summary,
        "coding_submissions": coding_subs,
        "annotated_qa": qa_items,
    }
