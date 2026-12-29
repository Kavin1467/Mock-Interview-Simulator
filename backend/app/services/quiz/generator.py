"""Offline curated MCQ bank + RAG document-grounded quiz question builder."""

from __future__ import annotations

import random
from typing import Any

MCQ_BANK: dict[str, list[dict[str, Any]]] = {
    "Software Developer": [
        {
            "question_text": "What is the average time complexity of lookup in a well-sized hash table?",
            "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
            "correct_option_index": 0,
            "topic_tag": "DSA",
            "explanation": "With a good hash function and low load factor, hash table lookups take O(1) expected time.",
        },
        {
            "question_text": "Which HTTP status code best indicates a duplicate resource conflict?",
            "options": ["400 Bad Request", "401 Unauthorized", "409 Conflict", "422 Unprocessable Entity"],
            "correct_option_index": 2,
            "topic_tag": "REST APIs",
            "explanation": "409 Conflict signals that the request could not complete due to a conflict with current state (e.g., duplicate file hash).",
        },
        {
            "question_text": "Which SOLID principle states that classes should be open for extension but closed for modification?",
            "options": ["Single Responsibility", "Open-Closed Principle", "Liskov Substitution", "Interface Segregation"],
            "correct_option_index": 1,
            "topic_tag": "OOP",
            "explanation": "The Open-Closed Principle lets you extend behavior via new abstractions without modifying existing tested code.",
        },
        {
            "question_text": "In SQL, which clause filters rows AFTER aggregation (GROUP BY) has been applied?",
            "options": ["WHERE", "ORDER BY", "HAVING", "DISTINCT"],
            "correct_option_index": 2,
            "topic_tag": "SQL",
            "explanation": "WHERE filters individual rows before grouping; HAVING filters grouped aggregate results.",
        },
    ],
    "AI / ML Engineer": [
        {
            "question_text": "Which technique directly reduces overfitting in deep neural networks by randomly zeroing activations during training?",
            "options": ["Batch Expansion", "Dropout", "Gradient Explosion", "Label Shuffling"],
            "correct_option_index": 1,
            "topic_tag": "Deep Learning",
            "explanation": "Dropout discourages co-adaptation of neurons and acts like an ensemble regularizer.",
        },
        {
            "question_text": "What does cosine similarity measure between two L2-normalized embedding vectors?",
            "options": ["Euclidean pixel error", "Their dot product (angular alignment)", "Variance ratio", "Token count difference"],
            "correct_option_index": 1,
            "topic_tag": "NLP / RAG",
            "explanation": "When vectors are L2-normalized to unit length, inner product equals exact cosine similarity.",
        },
        {
            "question_text": "Which metric is most informative on a heavily imbalanced binary classification dataset?",
            "options": ["Raw Accuracy", "F1-score / PR-AUC", "Mean Squared Error", "Perplexity"],
            "correct_option_index": 1,
            "topic_tag": "Evaluation",
            "explanation": "High accuracy can hide missed minority cases; F1 and PR-AUC capture precision/recall trade-offs.",
        },
    ],
    "Data Analyst": [
        {
            "question_text": "Which SQL join preserves ALL rows from the left table even when no matching row exists on the right?",
            "options": ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "SELF JOIN"],
            "correct_option_index": 1,
            "topic_tag": "SQL",
            "explanation": "LEFT JOIN keeps every left-table row and fills unmatched right columns with NULL.",
        },
        {
            "question_text": "When a numeric column has extreme outliers, which measure of central tendency is more robust?",
            "options": ["Mean", "Median", "Range", "Variance"],
            "correct_option_index": 1,
            "topic_tag": "Statistics",
            "explanation": "The median depends on rank order rather than magnitude, resisting skew from outliers.",
        },
    ],
    "Frontend Developer": [
        {
            "question_text": "Why should list items in React use stable unique `key` props instead of array indices when items reorder?",
            "options": [
                "To speed up CSS downloads",
                "To help React match existing DOM/state instances accurately during reconciliation",
                "Because keys are required by TypeScript syntax",
                "To prevent CORS errors",
            ],
            "correct_option_index": 1,
            "topic_tag": "React",
            "explanation": "Unstable index keys can mix up component state across reordered or deleted list rows.",
        },
        {
            "question_text": "Which ARIA attribute gives an icon-only button an accessible label for screen readers?",
            "options": ["data-label", "aria-label", "role-name", "tabindex"],
            "correct_option_index": 1,
            "topic_tag": "Accessibility",
            "explanation": "aria-label supplies an accessible name when visible text isn't rendered.",
        },
    ],
    "Backend Developer": [
        {
            "question_text": "What is the main trade-off of adding many B-tree indexes to a write-heavy database table?",
            "options": [
                "SELECT queries stop working",
                "INSERT/UPDATE operations slow down and disk usage rises",
                "Transactions lose ACID guarantees",
                "Foreign keys are disabled",
            ],
            "correct_option_index": 1,
            "topic_tag": "Databases",
            "explanation": "Every write must update each associated index, adding I/O and storage overhead.",
        },
        {
            "question_text": "Why is HMAC constant-time comparison (`hmac.compare_digest`) used when verifying API tokens?",
            "options": [
                "To compress the token",
                "To defend against timing side-channel attacks",
                "To enable CORS preflight caching",
                "To encrypt SQLite rows",
            ],
            "correct_option_index": 1,
            "topic_tag": "Security",
            "explanation": "Constant-time comparison avoids leaking how many prefix bytes matched via response latency.",
        },
    ],
    "HR / Behavioral": [
        {
            "question_text": "In the STAR interview framework, which component should receive the strongest emphasis to highlight personal ownership?",
            "options": ["Situation", "Task", "Action", "Random trivia"],
            "correct_option_index": 2,
            "topic_tag": "Communication",
            "explanation": "Interviewers look primarily at the specific Actions you personally took and the measurable Result.",
        },
        {
            "question_text": "What speaking pace range is generally considered clear and engaging during technical interviews?",
            "options": ["60–80 WPM", "120–155 WPM", "210–250 WPM", "As fast as possible"],
            "correct_option_index": 1,
            "topic_tag": "Delivery",
            "explanation": "120–155 WPM balances energy and comprehension while leaving room for concise pauses.",
        },
    ],
}


def generate_mcqs(
    *,
    target_role: str,
    count: int = 5,
    doc_skills: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Combine role-specific MCQs with general CS fallback (and optional skill tag match)."""
    pool: list[dict[str, Any]] = []
    pool.extend(MCQ_BANK.get(target_role, []))
    for role_name, items in MCQ_BANK.items():
        if role_name != target_role:
            pool.extend(items)

    # Deduplicate by question_text while preserving order
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in pool:
        if item["question_text"] not in seen:
            seen.add(item["question_text"])
            unique.append(item)

    # Lightly bubble up items matching uploaded document skills
    if doc_skills:
        skill_lower = " ".join(s.lower() for s in doc_skills)
        unique.sort(
            key=lambda q: 0 if q["topic_tag"].lower() in skill_lower else 1
        )

    selected = unique[:count]
    if len(selected) < count:
        random.shuffle(unique)
        selected = unique[:count]
    return selected
