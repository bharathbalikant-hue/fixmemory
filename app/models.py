"""Pydantic schemas for FixMemory API requests and responses."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


SeverityLevel = Literal["low", "medium", "high", "critical"]
RepairStatus = Literal["resolved", "monitoring", "escalated"]


class RepairRecordCreate(BaseModel):
    """Structured solar field repair report submitted by a technician."""

    site: str = Field(..., min_length=1, max_length=120, examples=["Kondapur"])
    equipment: str = Field(..., min_length=1, max_length=150, examples=["Growatt 5kW Inverter"])
    inverter_brand: str = Field(default="Growatt", max_length=80)
    power_kw: float | None = Field(default=None, ge=0.0, le=50000.0)
    error_code: str = Field(default="", max_length=60, examples=["Error 117"])
    symptom: str = Field(..., min_length=3, max_length=1000)
    root_cause: str = Field(default="", max_length=1000)
    resolution: str = Field(..., min_length=3, max_length=2000)
    parts_replaced: list[str] = Field(default_factory=list)
    technician: str = Field(default="Field Tech", max_length=100)
    severity: SeverityLevel = Field(default="medium")
    status: RepairStatus = Field(default="resolved")
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    tags: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=2000)


class RepairRecordOut(RepairRecordCreate):
    """Stored repair record with persistence metadata."""

    id: str
    created_at: str
    hindsight_synced: bool = False
    hindsight_error: str | None = None
    summary_text: str = ""


class QuickLogRequest(BaseModel):
    """Unstructured technician field note to be parsed by Groq AI and stored."""

    raw_notes: str = Field(..., min_length=5, max_length=4000)
    technician: str = Field(default="Field Tech", max_length=100)
    site_hint: str = Field(default="", max_length=120)
    save_immediately: bool = Field(default=True)
    groq_api_key_override: str | None = Field(default=None, exclude=True)
    hindsight_api_key_override: str | None = Field(default=None, exclude=True)


class QuickLogResponse(BaseModel):
    """Parsed repair fields and optional saved record."""

    parsed: RepairRecordCreate
    saved_record: RepairRecordOut | None = None
    parser_used: Literal["groq", "heuristic"]
    warning: str | None = None


class DiagnosisRequest(BaseModel):
    """Field technician troubleshooting query."""

    query: str = Field(..., min_length=2, max_length=1500)
    site: str | None = Field(default=None, max_length=120)
    error_code: str | None = Field(default=None, max_length=60)
    include_reflect: bool = Field(default=True)
    top_k: int = Field(default=6, ge=1, le=20)
    groq_api_key_override: str | None = Field(default=None)
    hindsight_api_key_override: str | None = Field(default=None)


class RecalledMemoryItem(BaseModel):
    """Normalized memory result returned from Hindsight or local fallback."""

    id: str
    text: str
    score: float | None = None
    source: Literal["hindsight", "local_fallback"]
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: str | None = None


class DiagnosisResponse(BaseModel):
    """Diagnostic recommendation synthesized from retrieved repair memories."""

    query: str
    diagnosis_markdown: str
    recalled_memories: list[RecalledMemoryItem]
    reflect_summary: str | None = None
    memory_backend: Literal["hindsight", "local_fallback"]
    ai_backend: Literal["groq", "extractive_fallback"]
    warnings: list[str] = Field(default_factory=list)


class SyncResponse(BaseModel):
    """Result of syncing unsynced local records to Hindsight."""

    attempted: int
    synced: int
    failed: int
    errors: list[str] = Field(default_factory=list)


class ConfigStatusResponse(BaseModel):
    """Safe configuration & connectivity status without exposing secret keys."""

    bank_id: str
    bank_name: str
    hindsight_url: str
    hindsight_configured: bool
    hindsight_reachable: bool
    hindsight_status_detail: str
    groq_configured: bool
    groq_model: str
    local_record_count: int
    unsynced_count: int
