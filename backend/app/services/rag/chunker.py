"""Sentence/paragraph-aware sliding window chunker for local RAG."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.rag.parser import ParsedDocument


@dataclass
class TextChunk:
    chunk_index: int
    page_or_section: str
    content: str
    token_estimate: int


def _estimate_tokens(text: str) -> int:
    # Fast English approximation (~1.3 tokens per whitespace word)
    return max(1, int(round(len(text.split()) * 1.3)))


def _split_into_units(text: str) -> list[str]:
    """Split a segment into paragraphs; break oversized paragraphs into sentences."""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para.split()) <= 160:
            units.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for s in sentences:
                s = s.strip()
                if s:
                    units.append(s)
    return units


def chunk_document(
    parsed: ParsedDocument,
    *,
    target_words: int = 160,
    overlap_words: int = 35,
    min_words: int = 6,
) -> list[TextChunk]:
    """Chunk parsed segments while preserving page/section attribution and overlap."""
    chunks: list[TextChunk] = []
    chunk_index = 0

    for segment in parsed.segments:
        units = _split_into_units(segment.text)
        if not units:
            continue

        current_words: list[str] = []
        for unit in units:
            unit_words = unit.split()
            if not unit_words:
                continue

            # Flush when adding this unit would overshoot target substantially
            if current_words and len(current_words) + len(unit_words) > target_words:
                chunk_text = " ".join(current_words).strip()
                if len(current_words) >= min_words:
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_index,
                            page_or_section=segment.label,
                            content=chunk_text,
                            token_estimate=_estimate_tokens(chunk_text),
                        )
                    )
                    chunk_index += 1
                # Retain trailing overlap window for cross-boundary continuity
                current_words = current_words[-overlap_words:] if overlap_words > 0 else []

            # Handle a single unusually long unit (e.g., unbroken table dump)
            if len(unit_words) > target_words * 1.5:
                step = max(20, target_words - overlap_words)
                for start in range(0, len(unit_words), step):
                    slice_words = unit_words[start : start + target_words]
                    if len(slice_words) < min_words and chunks:
                        continue
                    chunk_text = " ".join(slice_words).strip()
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_index,
                            page_or_section=segment.label,
                            content=chunk_text,
                            token_estimate=_estimate_tokens(chunk_text),
                        )
                    )
                    chunk_index += 1
                current_words = []
            else:
                current_words.extend(unit_words)

        if current_words and (len(current_words) >= min_words or not chunks):
            chunk_text = " ".join(current_words).strip()
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    page_or_section=segment.label,
                    content=chunk_text,
                    token_estimate=_estimate_tokens(chunk_text),
                )
            )
            chunk_index += 1

    return chunks
