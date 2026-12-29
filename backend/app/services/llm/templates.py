"""Offline question banks, document-grounded generators, and adaptive follow-ups."""

from __future__ import annotations

from typing import Any

ROLE_QUESTION_BANK: dict[str, list[dict[str, Any]]] = {
    "Software Developer": [
        {
            "question_type": "technical",
            "prompt_text": "Walk me through the difference between processes and threads, and when you would choose async I/O over multithreading.",
            "ideal_answer_rubric": "Processes have isolated memory spaces while threads share memory. Use async I/O for high-concurrency I/O-bound workloads and multiprocessing for CPU-bound tasks to avoid GIL contention.",
            "expected_keywords": ["memory", "concurrency", "async", "cpu", "thread", "process"],
        },
        {
            "question_type": "technical",
            "prompt_text": "How do you design a REST API endpoint to handle pagination, validation, and idempotency safely?",
            "ideal_answer_rubric": "Use cursor or limit/offset pagination, strict request schema validation with 4xx status codes, idempotency keys for mutating requests, and proper caching/indexing.",
            "expected_keywords": ["pagination", "validation", "idempotency", "status", "schema", "index"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Tell me about a time you debugged a tricky production or capstone bug under a tight deadline.",
            "ideal_answer_rubric": "Describe the situation, your responsibility, diagnostic actions (logs, bisect, reproduction), and measurable result.",
            "expected_keywords": ["bug", "logs", "root cause", "test", "result"],
        },
    ],
    "AI / ML Engineer": [
        {
            "question_type": "technical",
            "prompt_text": "How do you diagnose and fix overfitting versus underfitting in a supervised learning model?",
            "ideal_answer_rubric": "Compare train vs validation loss. Fix overfitting with regularization, dropout, more data, or simpler models; fix underfitting with richer features, longer training, or higher capacity.",
            "expected_keywords": ["overfitting", "underfitting", "validation", "regularization", "data", "bias", "variance"],
        },
        {
            "question_type": "technical",
            "prompt_text": "Explain how Retrieval-Augmented Generation (RAG) reduces hallucinations compared to standalone prompting.",
            "ideal_answer_rubric": "RAG chunks and embeds documents into a vector index, retrieves top-k grounded passages by semantic similarity, and injects citations into the LLM context window.",
            "expected_keywords": ["embeddings", "vector", "retrieval", "similarity", "context", "hallucination"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Describe an ML experiment where your initial accuracy was lower than expected and how you improved it.",
            "ideal_answer_rubric": "Use STAR structure covering data cleaning, error analysis, feature engineering, baseline comparison, and final metric improvement.",
            "expected_keywords": ["baseline", "metrics", "features", "error analysis", "improved"],
        },
    ],
    "Data Analyst": [
        {
            "question_type": "technical",
            "prompt_text": "What is the difference between INNER JOIN, LEFT JOIN, and window functions like ROW_NUMBER() in SQL?",
            "ideal_answer_rubric": "INNER JOIN returns matched rows only, LEFT JOIN preserves all left rows with NULLs for missing matches, and window functions compute aggregates/ranks without collapsing rows.",
            "expected_keywords": ["inner join", "left join", "null", "window", "partition", "aggregate"],
        },
        {
            "question_type": "technical",
            "prompt_text": "How do you handle missing values and outliers before building a business dashboard?",
            "ideal_answer_rubric": "Inspect root cause (MCAR/MAR), distinguish data entry errors from true anomalies, apply median/group imputation or flagging, and document assumptions clearly.",
            "expected_keywords": ["missing", "outlier", "imputation", "median", "clean", "assumption"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Tell me about a time your analysis changed a stakeholder's decision.",
            "ideal_answer_rubric": "Explain the business question, your analytical approach, visualization/storytelling, and measurable outcome.",
            "expected_keywords": ["stakeholder", "insight", "data", "dashboard", "outcome"],
        },
    ],
    "Frontend Developer": [
        {
            "question_type": "technical",
            "prompt_text": "How do React state updates, reconciliation, and memoization affect rendering performance?",
            "ideal_answer_rubric": "State updates trigger re-renders; React diffs the virtual DOM via reconciliation and keys. Memoization (useMemo, useCallback, React.memo) prevents expensive recalculations.",
            "expected_keywords": ["state", "render", "virtual dom", "keys", "memo", "performance"],
        },
        {
            "question_type": "technical",
            "prompt_text": "How do you ensure a web application is accessible (a11y) and responsive across screen sizes?",
            "ideal_answer_rubric": "Semantic HTML, keyboard navigation, ARIA labels, color contrast, responsive flex/grid layouts, and screen-reader testing.",
            "expected_keywords": ["semantic", "aria", "keyboard", "contrast", "responsive", "grid"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Describe a UI/UX problem you solved based on user or tester feedback.",
            "ideal_answer_rubric": "Share context, specific usability friction, iterative redesign, and post-change user impact.",
            "expected_keywords": ["feedback", "usability", "design", "tested", "improved"],
        },
    ],
    "Backend Developer": [
        {
            "question_type": "technical",
            "prompt_text": "How do database indexes work, and what are the trade-offs of adding too many indexes?",
            "ideal_answer_rubric": "B-tree indexes speed up reads/filters at the cost of slower writes, extra storage, and maintenance overhead during inserts/updates.",
            "expected_keywords": ["index", "btree", "read", "write", "storage", "query"],
        },
        {
            "question_type": "technical",
            "prompt_text": "How would you securely store user secrets and handle authentication tokens in a backend service?",
            "ideal_answer_rubric": "Hash passwords with bcrypt/Argon2, store API secrets in environment vaults/DPAPI, use short-lived JWTs or HTTP-only cookies, and validate permissions server-side.",
            "expected_keywords": ["hash", "token", "jwt", "secret", "auth", "permission"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Tell me about a time you improved the latency or reliability of an API or background job.",
            "ideal_answer_rubric": "STAR story detailing bottleneck profiling, caching/async/query optimization, and before/after latency metrics.",
            "expected_keywords": ["latency", "profiling", "cache", "optimization", "result"],
        },
    ],
    "HR / Behavioral": [
        {
            "question_type": "behavioral",
            "prompt_text": "Tell me about yourself and what excites you most about this role.",
            "ideal_answer_rubric": "Concise present-past-future narrative tying hands-on projects to the target role's goals.",
            "expected_keywords": ["project", "experience", "skills", "role", "goal"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Describe a conflict or disagreement you had with a teammate and how you resolved it.",
            "ideal_answer_rubric": "Stay objective, show active listening, focus on shared goals, and highlight the collaborative outcome.",
            "expected_keywords": ["conflict", "listening", "compromise", "team", "resolved"],
        },
        {
            "question_type": "behavioral",
            "prompt_text": "Share a failure or setback you experienced and what you learned from it.",
            "ideal_answer_rubric": "Take ownership, explain corrective actions taken, and show measurable growth afterward.",
            "expected_keywords": ["mistake", "ownership", "learned", "improved", "next"],
        },
    ],
}


def build_resume_skill_questions(
    skills: list[str],
    projects: list[str],
    source_label: str,
    difficulty: str,
    limit: int = 2,
) -> list[dict[str, Any]]:
    """Create targeted deep-dive verification prompts grounded in extracted resume data."""
    questions: list[dict[str, Any]] = []
    project_ref = projects[0] if projects else "one of your recent projects"

    for skill in skills[:limit]:
        if difficulty == "advanced":
            prompt = (
                f"You listed {skill} on your resume. In '{project_ref}', what architectural trade-offs "
                f"or scalability bottlenecks did you encounter with {skill}, and how would you redesign it today?"
            )
        elif difficulty == "beginner":
            prompt = (
                f"You mentioned {skill} on your resume. Can you explain how you used {skill} in '{project_ref}' "
                f"and one challenge you solved with it?"
            )
        else:
            prompt = (
                f"You listed {skill} on your resume—how did you integrate, test, or handle edge cases "
                f"with {skill} while building '{project_ref}'?"
            )

        questions.append(
            {
                "question_type": "project_deep_dive",
                "prompt_text": prompt,
                "ideal_answer_rubric": f"Specific hands-on explanation of using {skill}, architectural decisions, edge cases, testing, and measurable outcome.",
                "expected_keywords": [skill, "project", "challenge", "test", "result"],
                "source_label": source_label,
                "difficulty": difficulty,
            }
        )
    return questions


def build_chunk_grounded_question(
    chunk: dict[str, Any],
    difficulty: str,
) -> dict[str, Any]:
    snippet = " ".join(chunk["content"].split()[:36])
    label = f"{chunk['file_name']} · {chunk.get('page_or_section') or 'Section'}"
    prompt = (
        f"Based on your notes ({label}): \"{snippet}…\" — "
        f"explain the core concept here in your own words and give a practical example."
    )
    # Extract a few capitalized/long keywords from the chunk as expected concepts
    words = [w.strip(".,:;()[]{}") for w in chunk["content"].split()]
    keywords = list(dict.fromkeys([w for w in words if len(w) >= 6 and w.isalpha()]))[:5]
    return {
        "question_type": "technical",
        "prompt_text": prompt,
        "ideal_answer_rubric": chunk["content"][:500],
        "expected_keywords": keywords,
        "source_chunk_ids": [chunk["chunk_id"]],
        "source_label": label,
        "difficulty": difficulty,
    }


def build_adaptive_follow_up(
    *,
    original_question: str,
    transcript: str,
    missing_keywords: list[str],
    technical_score: float,
    difficulty: str,
) -> dict[str, Any] | None:
    """Generate a targeted follow-up question when the answer is brief or misses core concepts."""
    words = len(transcript.split())
    if words < 18:
        prompt = (
            "Your answer was quite brief. Could you walk through a concrete example or "
            "step-by-step approach to support your point?"
        )
        return {
            "question_type": "follow_up",
            "prompt_text": prompt,
            "ideal_answer_rubric": f"Concrete example expanding on: {original_question}",
            "expected_keywords": missing_keywords[:4] or ["example", "approach", "result"],
            "difficulty": difficulty,
        }

    if missing_keywords and technical_score < 78.0:
        focus = missing_keywords[0]
        prompt = (
            f"Good start—let's go one layer deeper. You didn't mention **{focus}**. "
            f"How does {focus} fit into your answer, and what trade-off does it introduce?"
        )
        return {
            "question_type": "follow_up",
            "prompt_text": prompt,
            "ideal_answer_rubric": f"Explains {focus} and its trade-off in the context of the prior answer.",
            "expected_keywords": missing_keywords[:3],
            "difficulty": difficulty,
        }

    return None
