"""NLP speech delivery metrics, filler detection, TTR, and transcript annotation."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

SINGLE_FILLERS = {"um", "uh", "er", "ah", "hmm", "like", "basically", "actually", "literally", "well"}
PHRASE_FILLERS = ("you know", "sort of", "kind of", "i mean", "right now", "to be honest")


@dataclass
class SpeechMetrics:
    word_count: int
    wpm: float
    filler_count: int
    filler_breakdown: dict[str, int]
    pause_ratio: float
    avg_sentence_length: float
    vocab_ttr: float
    annotated_tokens: list[dict[str, str]]
    matched_keywords: list[str]
    missing_keywords: list[str]


def _count_phrases(text_lower: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for phrase in PHRASE_FILLERS:
        hits = len(re.findall(rf"\b{re.escape(phrase)}\b", text_lower))
        if hits:
            counts[phrase] = hits
    return counts


def _annotate_transcript(
    transcript: str,
    matched_keywords: list[str],
) -> list[dict[str, str]]:
    """Produce ordered highlight segments: normal | filler | keyword."""
    lower = transcript.lower()
    spans: list[tuple[int, int, str]] = []

    for phrase in PHRASE_FILLERS:
        for m in re.finditer(rf"\b{re.escape(phrase)}\b", lower):
            spans.append((m.start(), m.end(), "filler"))

    for filler in SINGLE_FILLERS:
        for m in re.finditer(rf"\b{re.escape(filler)}\b", lower):
            spans.append((m.start(), m.end(), "filler"))

    for kw in sorted(matched_keywords, key=len, reverse=True):
        if len(kw) < 2:
            continue
        for m in re.finditer(rf"(?<![a-zA-Z0-9_]){re.escape(kw.lower())}(?![a-zA-Z0-9_])", lower):
            spans.append((m.start(), m.end(), "keyword"))

    # Resolve overlaps favoring longer/earlier matches, prioritizing keywords over single fillers
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0]), 0 if s[2] == "keyword" else 1))
    merged: list[tuple[int, int, str]] = []
    for start, end, kind in spans:
        if merged and start < merged[-1][1]:
            continue
        merged.append((start, end, kind))

    tokens: list[dict[str, str]] = []
    cursor = 0
    for start, end, kind in merged:
        if start > cursor:
            tokens.append({"text": transcript[cursor:start], "kind": "normal"})
        tokens.append({"text": transcript[start:end], "kind": kind})
        cursor = end
    if cursor < len(transcript):
        tokens.append({"text": transcript[cursor:], "kind": "normal"})
    return tokens


def match_keywords(transcript: str, expected_keywords: list[str]) -> tuple[list[str], list[str]]:
    lower = transcript.lower()
    matched: list[str] = []
    missing: list[str] = []
    for kw in expected_keywords:
        clean = kw.strip()
        if not clean:
            continue
        pat = rf"(?<![a-zA-Z0-9_]){re.escape(clean.lower())}(?![a-zA-Z0-9_])"
        if re.search(pat, lower):
            matched.append(clean)
        else:
            missing.append(clean)
    return matched, missing


def analyze_speech_delivery(
    transcript: str,
    *,
    audio_duration_sec: float = 0.0,
    pause_ratio: float = 0.0,
    expected_keywords: list[str] | None = None,
) -> SpeechMetrics:
    words = re.findall(r"[A-Za-z0-9']+", transcript)
    word_count = len(words)
    lower_words = [w.lower() for w in words]
    text_lower = transcript.lower()

    # Speaking pace (WPM)
    if audio_duration_sec > 0.5 and word_count > 0:
        wpm = round((word_count / audio_duration_sec) * 60.0, 1)
    else:
        wpm = 0.0

    # Filler counts (phrase fillers + standalone fillers)
    breakdown: Counter[str] = Counter(_count_phrases(text_lower))
    for w in lower_words:
        if w in SINGLE_FILLERS:
            # Skip simple single-word double counts for "well" in "as well"
            breakdown[w] += 1
    filler_breakdown = dict(breakdown)
    filler_count = sum(filler_breakdown.values())

    # Sentence length & vocabulary richness (type-token ratio)
    sentences = [s.strip() for s in re.split(r"[.!?]+", transcript) if s.strip()]
    avg_sentence_len = round(word_count / len(sentences), 1) if sentences else float(word_count)
    vocab_ttr = round(len(set(lower_words)) / word_count, 3) if word_count > 0 else 0.0

    matched, missing = match_keywords(transcript, expected_keywords or [])
    annotated = _annotate_transcript(transcript, matched)

    return SpeechMetrics(
        word_count=word_count,
        wpm=wpm,
        filler_count=filler_count,
        filler_breakdown=filler_breakdown,
        pause_ratio=round(max(0.0, min(1.0, pause_ratio)), 3),
        avg_sentence_length=avg_sentence_len,
        vocab_ttr=vocab_ttr,
        annotated_tokens=annotated,
        matched_keywords=matched,
        missing_keywords=missing,
    )
