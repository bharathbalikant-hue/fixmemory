"""FastAPI application for FixMemory Solar Field Team Repair Memory & Diagnostics."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from app.ai_service import AIService
from app.config import get_settings
from app.local_store import LocalRepairStore
from app.memory_service import MemoryService
from app.web_ui import LANDING_HTML
from app.models import (
    ConfigStatusResponse,
    DiagnosisRequest,
    DiagnosisResponse,
    QuickLogRequest,
    QuickLogResponse,
    RepairRecordCreate,
    RepairRecordOut,
    SyncResponse,
)

store = LocalRepairStore()
memory_service = MemoryService(store=store)
ai_service = AIService()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Ensure sample data is available on first launch if no local store exists yet."""
    _ensure_seeded()
    yield


def _ensure_seeded() -> None:
    if not store.file_path.exists():
        store.seed_samples(only_if_empty=True)


app = FastAPI(
    title="FixMemory — Solar Field Team API",
    description="Persistent AI repair memory (Hindsight) and field diagnostics (Groq) for solar technicians.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def web_home() -> HTMLResponse:
    """Serve the responsive FixMemory landing page & web application."""
    _ensure_seeded()
    return HTMLResponse(content=LANDING_HTML)


@app.get("/assets/solar-hero-bg.jpg", include_in_schema=False)
async def solar_hero_bg() -> FileResponse:
    """Serve the solar sunset landing background image."""
    img_path = Path(__file__).resolve().parent.parent / "assets" / "solar-hero-bg.jpg"
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Background asset not found")
    return FileResponse(img_path, media_type="image/jpeg")


@app.get("/health")
async def health() -> dict[str, Any]:
    """Liveness and store summary endpoint."""
    _ensure_seeded()
    settings = get_settings()
    stats = store.stats()
    return {
        "status": "ok",
        "bank_id": settings.hindsight_bank_id,
        "hindsight_configured": settings.hindsight_configured,
        "groq_configured": settings.groq_configured,
        **stats,
    }


@app.get("/api/config/status", response_model=ConfigStatusResponse)
async def config_status(
    x_hindsight_api_key: str | None = Header(default=None),
    x_groq_api_key: str | None = Header(default=None),
) -> ConfigStatusResponse:
    """Inspect active integration status without revealing secret values."""
    settings = get_settings()
    reachable, detail = await memory_service.check_connection(api_key_override=x_hindsight_api_key)
    stats = store.stats()
    groq_ok = settings.groq_configured or bool(x_groq_api_key and len(x_groq_api_key.strip()) >= 8)
    return ConfigStatusResponse(
        bank_id=settings.hindsight_bank_id,
        bank_name=settings.hindsight_bank_name,
        hindsight_url=settings.hindsight_url,
        hindsight_configured=settings.hindsight_configured or bool(x_hindsight_api_key),
        hindsight_reachable=reachable,
        hindsight_status_detail=detail,
        groq_configured=groq_ok,
        groq_model=settings.groq_model,
        local_record_count=stats["total"],
        unsynced_count=stats["unsynced"],
    )


@app.get("/api/repairs", response_model=list[RepairRecordOut])
async def list_repairs(
    site: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[RepairRecordOut]:
    """List repair records from the local index with optional filters."""
    _ensure_seeded()
    return store.list_records(site=site, brand=brand, severity=severity, search=search)


@app.post("/api/repairs", response_model=RepairRecordOut, status_code=201)
async def create_repair(
    payload: RepairRecordCreate,
    x_hindsight_api_key: str | None = Header(default=None),
) -> RepairRecordOut:
    """Store a structured repair record in Hindsight and the local index."""
    return await memory_service.retain_repair(payload, api_key_override=x_hindsight_api_key)


@app.post("/api/repairs/quick-log", response_model=QuickLogResponse)
async def quick_log_repair(
    payload: QuickLogRequest,
    x_hindsight_api_key: str | None = Header(default=None),
    x_groq_api_key: str | None = Header(default=None),
) -> QuickLogResponse:
    """Parse unstructured technician notes with Groq AI and optionally retain."""
    groq_key = payload.groq_api_key_override or x_groq_api_key
    hindsight_key = payload.hindsight_api_key_override or x_hindsight_api_key

    parsed, parser_used, warning = await ai_service.extract_repair_from_notes(
        payload.raw_notes,
        technician=payload.technician,
        site_hint=payload.site_hint,
        api_key_override=groq_key,
    )
    saved: RepairRecordOut | None = None
    if payload.save_immediately:
        saved = await memory_service.retain_repair(parsed, api_key_override=hindsight_key)

    return QuickLogResponse(
        parsed=parsed,
        saved_record=saved,
        parser_used=parser_used,  # type: ignore[arg-type]
        warning=warning,
    )


@app.delete("/api/repairs/{repair_id}")
async def delete_repair(repair_id: str) -> dict[str, Any]:
    """Delete a record from the local index."""
    deleted = store.delete_record(repair_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Repair '{repair_id}' not found")
    return {"deleted": True, "id": repair_id}


@app.post("/api/diagnose", response_model=DiagnosisResponse)
async def diagnose(
    payload: DiagnosisRequest,
    x_hindsight_api_key: str | None = Header(default=None),
    x_groq_api_key: str | None = Header(default=None),
) -> DiagnosisResponse:
    """Recall relevant solar repairs from Hindsight and synthesize guidance via Groq."""
    _ensure_seeded()
    hindsight_key = payload.hindsight_api_key_override or x_hindsight_api_key
    groq_key = payload.groq_api_key_override or x_groq_api_key

    memories, reflect_summary, memory_backend, warnings = await memory_service.recall_repairs(
        payload.query,
        site=payload.site,
        error_code=payload.error_code,
        top_k=payload.top_k,
        include_reflect=payload.include_reflect,
        api_key_override=hindsight_key,
    )
    diagnosis_md, ai_backend, ai_warning = await ai_service.synthesize_diagnosis(
        payload.query,
        memories,
        reflect_summary=reflect_summary,
        api_key_override=groq_key,
    )
    if ai_warning:
        warnings.append(ai_warning)

    return DiagnosisResponse(
        query=payload.query,
        diagnosis_markdown=diagnosis_md,
        recalled_memories=memories,
        reflect_summary=reflect_summary,
        memory_backend=memory_backend,  # type: ignore[arg-type]
        ai_backend=ai_backend,  # type: ignore[arg-type]
        warnings=warnings,
    )


@app.get("/api/hindsight/memories")
async def get_hindsight_memories(
    limit: int = Query(default=50, ge=1, le=200),
    x_hindsight_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    """Browse live memory units stored inside the Hindsight bank."""
    items, error = await memory_service.list_hindsight_memories(limit=limit, api_key_override=x_hindsight_api_key)
    return {"items": items, "count": len(items), "error": error}


@app.post("/api/sync", response_model=SyncResponse)
async def sync_to_hindsight(
    x_hindsight_api_key: str | None = Header(default=None),
) -> SyncResponse:
    """Push any locally queued repair records into Hindsight."""
    return await memory_service.sync_unsynced_to_hindsight(api_key_override=x_hindsight_api_key)


@app.post("/api/seed")
async def seed_sample_repairs() -> dict[str, Any]:
    """Load sample solar field repair records into the local index."""
    added = store.seed_samples(only_if_empty=False)
    return {"added_count": len(added), "total_count": store.stats()["total"]}
