"""Shared request and response schemas for Phase 1 APIs."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DocRole = Literal["resume", "job_description", "project_report", "study_notes"]
InterviewMode = Literal["resume_jd", "notes_drill", "general_role"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
LlmProvider = Literal["offline_rules", "ollama", "gemini"]


class DocumentOut(BaseModel):
    id: str
    file_name: str
    file_ext: str
    file_size_bytes: int
    sha256_hash: str
    doc_role: DocRole
    page_count: int | None = None
    chunk_count: int = 0
    status: str
    error_message: str | None = None
    extracted_skills: list[str] = Field(default_factory=list)
    extracted_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class DocumentRoleUpdate(BaseModel):
    doc_role: DocRole


class SessionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    mode: InterviewMode
    target_role: str = Field(..., min_length=2, max_length=80)
    difficulty: Difficulty
    resume_doc_id: str | None = None
    jd_doc_id: str | None = None
    notes_doc_ids: list[str] = Field(default_factory=list)
    camera_enabled: bool = True
    voice_enabled: bool = True
    llm_provider_used: LlmProvider = "offline_rules"
    consent_accepted_at: str | None = None


class SessionOut(BaseModel):
    id: str
    title: str
    mode: InterviewMode
    target_role: str
    difficulty: Difficulty
    resume_doc_id: str | None = None
    jd_doc_id: str | None = None
    notes_doc_ids: list[str] = Field(default_factory=list)
    camera_enabled: bool
    voice_enabled: bool
    llm_provider_used: LlmProvider
    status: str
    consent_accepted_at: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    duration_seconds: int = 0
    created_at: str


class HealthOut(BaseModel):
    status: str
    version: str
    phase: str
    data_dir: str
    db_initialized: bool


class ToolchainInfo(BaseModel):
    available: bool
    path: str | None = None
    version: str | None = None


class CapabilitiesOut(BaseModel):
    toolchains: dict[str, ToolchainInfo]
    features: dict[str, bool]


class ChunkOut(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    page_or_section: str | None = None
    content: str
    token_estimate: int = 0
    faiss_vector_id: int | None = None


class RagSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    doc_ids: list[str] | None = None
    doc_roles: list[DocRole] | None = None


class RagSearchHit(BaseModel):
    chunk_id: str
    document_id: str
    file_name: str
    doc_role: DocRole
    page_or_section: str | None = None
    content: str
    score: float


class RagSearchOut(BaseModel):
    query: str
    hits: list[RagSearchHit]
    embedding_backend: str
    vector_store_backend: str


class SkillGapRequest(BaseModel):
    resume_doc_id: str
    jd_doc_id: str


class SkillGapOut(BaseModel):
    resume_doc_id: str
    resume_file_name: str
    jd_doc_id: str
    jd_file_name: str
    match_pct: float
    semantic_alignment_pct: float
    matched_skills: list[str]
    missing_skills: list[str]
    bonus_skills: list[str]
    priority_topics: list[str]
    summary: str
    embedding_backend: str


class RagStatusOut(BaseModel):
    embedding_backend: str
    minilm_cached: bool
    vector_store_backend: str
    dimension: int
    vector_count: int
    index_size_bytes: int
    chunk_count_db: int

