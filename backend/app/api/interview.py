"""Interview question generation, RAG grounding, AES evaluation & adaptive follow-up API."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.db.repositories.chunks_repo import ChunksRepository
from app.db.repositories.documents_repo import DocumentsRepository
from app.db.repositories.interview_repo import InterviewRepository
from app.db.repositories.sessions_repo import SessionsRepository
from app.services.llm.templates import (
    ROLE_QUESTION_BANK,
    build_adaptive_follow_up,
    build_chunk_grounded_question,
    build_resume_skill_questions,
)
from app.services.nlp.aes_scorer import evaluate_answer

router = APIRouter(prefix="/api/interview", tags=["interview"])


class GenerateQuestionsRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=10)


class AnswerSubmitRequest(BaseModel):
    question_id: str
    transcript_text: str = Field(..., min_length=1, max_length=10000)
    input_mode: Literal["voice", "text"] = "text"
    audio_duration_sec: float = Field(default=0.0, ge=0.0)
    pause_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    allow_follow_up: bool = True


@router.post("/sessions/{session_id}/generate-questions")
def generate_questions(
    session_id: str,
    payload: GenerateQuestionsRequest,
    request: Request,
) -> dict[str, Any]:
    db_path = request.app.state.settings.db_path
    s_repo = SessionsRepository(db_path)
    i_repo = InterviewRepository(db_path)
    d_repo = DocumentsRepository(db_path)
    rag = request.app.state.rag

    session = s_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    existing = i_repo.list_questions_with_responses(session_id)
    if existing:
        return {"session_id": session_id, "questions": existing, "generated_new": False}

    drafts: list[dict[str, Any]] = []
    diff = session["difficulty"]

    # 1. Resume + JD grounded deep-dive questions
    if session["mode"] == "resume_jd":
        if session.get("resume_doc_id"):
            r_doc = d_repo.get_by_id(session["resume_doc_id"])
            if r_doc:
                skills = r_doc.get("extracted_skills", [])
                projects = r_doc.get("extracted_metadata", {}).get("projects", [])
                drafts.extend(
                    build_resume_skill_questions(
                        skills, projects, f"Resume · {r_doc['file_name']}", diff, limit=2
                    )
                )
        if session.get("jd_doc_id"):
            hits = rag.search("requirements responsibilities architecture skills", top_k=2, doc_ids=[session["jd_doc_id"]])
            for h in hits:
                drafts.append(build_chunk_grounded_question(h, diff))

    # 2. Study notes / project report grounded questions
    elif session["mode"] == "notes_drill" and session.get("notes_doc_ids"):
        hits = rag.search(
            "core concept algorithm architecture definition method",
            top_k=min(payload.count, 4),
            doc_ids=session["notes_doc_ids"],
        )
        for h in hits:
            drafts.append(build_chunk_grounded_question(h, diff))

    # 3. Fill remaining slots with role-specific + behavioral bank
    role_bank = ROLE_QUESTION_BANK.get(session["target_role"], ROLE_QUESTION_BANK["Software Developer"])
    for item in role_bank:
        if len(drafts) >= payload.count:
            break
        drafts.append({**item, "source_label": f"{session['target_role']} Bank", "difficulty": diff})

    created: list[dict[str, Any]] = []
    for idx, q in enumerate(drafts[: payload.count]):
        created.append(
            i_repo.add_question(
                session_id=session_id,
                prompt_text=q["prompt_text"],
                question_type=q["question_type"],
                difficulty=q.get("difficulty", diff),
                ideal_answer_rubric=q.get("ideal_answer_rubric", ""),
                expected_keywords=q.get("expected_keywords", []),
                source_chunk_ids=q.get("source_chunk_ids", []),
                source_label=q.get("source_label"),
                order_index=idx,
            )
        )

    i_repo.mark_session_in_progress(session_id)
    return {
        "session_id": session_id,
        "questions": [{**q, "response": None} for q in created],
        "generated_new": True,
    }


@router.get("/sessions/{session_id}/questions")
def list_session_questions(session_id: str, request: Request) -> dict[str, Any]:
    i_repo = InterviewRepository(request.app.state.settings.db_path)
    return {
        "session_id": session_id,
        "questions": i_repo.list_questions_with_responses(session_id),
    }


@router.post("/sessions/{session_id}/answer")
def submit_answer(
    session_id: str,
    payload: AnswerSubmitRequest,
    request: Request,
) -> dict[str, Any]:
    db_path = request.app.state.settings.db_path
    i_repo = InterviewRepository(db_path)
    c_repo = ChunksRepository(db_path)
    rag = request.app.state.rag

    question = i_repo.get_question(payload.question_id)
    if not question or question["session_id"] != session_id:
        raise HTTPException(status_code=404, detail="Question not found for this session.")

    rag_context = ""
    if question.get("source_chunk_ids"):
        chunk_map = c_repo.get_by_ids_with_doc(question["source_chunk_ids"])
        rag_context = " ".join(c["content"] for c in chunk_map.values())

    ev = evaluate_answer(
        transcript=payload.transcript_text.strip(),
        question_type=question["question_type"],
        ideal_rubric=question["ideal_answer_rubric"],
        expected_keywords=question["expected_keywords"],
        embedder=rag.embedder,
        rag_context=rag_context,
        input_mode=payload.input_mode,
        audio_duration_sec=payload.audio_duration_sec,
        pause_ratio=payload.pause_ratio,
    )

    saved = i_repo.save_response(
        session_id=session_id,
        question_id=question["id"],
        transcript_text=payload.transcript_text.strip(),
        input_mode=payload.input_mode,
        audio_duration_sec=payload.audio_duration_sec,
        word_count=ev.metrics.word_count,
        wpm=ev.metrics.wpm,
        filler_count=ev.metrics.filler_count,
        filler_breakdown=ev.metrics.filler_breakdown,
        pause_ratio=ev.metrics.pause_ratio,
        avg_sentence_length=ev.metrics.avg_sentence_length,
        vocab_ttr=ev.metrics.vocab_ttr,
        star_breakdown=ev.star,
        semantic_similarity=ev.semantic_similarity,
        keyword_coverage=ev.keyword_coverage,
        matched_keywords=ev.metrics.matched_keywords,
        missing_keywords=ev.metrics.missing_keywords,
        technical_score=ev.technical_score,
        communication_score=ev.communication_score,
        annotated_tokens=ev.metrics.annotated_tokens,
        feedback_summary=ev.feedback_summary,
    )

    follow_up_created = None
    if (
        payload.allow_follow_up
        and question["question_type"] != "follow_up"
        and not i_repo.has_follow_up(question["id"])
    ):
        fu = build_adaptive_follow_up(
            original_question=question["prompt_text"],
            transcript=payload.transcript_text,
            missing_keywords=ev.metrics.missing_keywords,
            technical_score=ev.technical_score,
            difficulty=question["difficulty"],
        )
        if fu:
            follow_up_created = i_repo.add_question(
                session_id=session_id,
                parent_question_id=question["id"],
                prompt_text=fu["prompt_text"],
                question_type="follow_up",
                difficulty=fu["difficulty"],
                ideal_answer_rubric=fu["ideal_answer_rubric"],
                expected_keywords=fu["expected_keywords"],
                source_label="Adaptive Follow-Up",
            )

    return {
        "response": saved,
        "follow_up_question": follow_up_created,
    }
