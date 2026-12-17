"""Local JSON-backed repair memory store and fallback search engine."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from app.config import LOCAL_STORE_PATH
from app.models import RecalledMemoryItem, RepairRecordCreate, RepairRecordOut

# Approximate coordinates for common solar installation sites (Hyderabad region)
KNOWN_SITE_COORDS: dict[str, tuple[float, float]] = {
    "kondapur": (17.4622, 78.3568),
    "gachibowli": (17.4401, 78.3489),
    "madhapur": (17.4486, 78.3908),
    "jubilee hills": (17.4326, 78.4071),
    "banjara hills": (17.4156, 78.4347),
    "kukatpally": (17.4948, 78.3996),
    "hitec city": (17.4435, 78.3772),
    "secunderabad": (17.4399, 78.4983),
    "uppal": (17.4018, 78.5602),
    "shamshabad": (17.2403, 78.4294),
}


def format_repair_summary(record: RepairRecordCreate) -> str:
    """Create a rich, searchable narrative string for Hindsight retain & display."""
    parts = ", ".join(record.parts_replaced) if record.parts_replaced else "None"
    kw_text = f" ({record.power_kw:g}kW)" if record.power_kw is not None else ""
    code_text = f" reported {record.error_code}" if record.error_code else ""
    root_text = f" Root cause: {record.root_cause}" if record.root_cause else ""
    notes_text = f" Notes: {record.notes}" if record.notes else ""
    return (
        f"[{record.severity.upper()} | {record.status}] {record.equipment}{kw_text} at {record.site}"
        f"{code_text}. Symptom: {record.symptom}{root_text} "
        f"Resolution: {record.resolution} Parts replaced: {parts}. "
        f"Technician: {record.technician}."
        f"{notes_text}"
    )


def infer_site_coordinates(site: str, lat: float | None, lon: float | None) -> tuple[float | None, float | None]:
    """Fill known site coordinates when caller leaves lat/lon blank."""
    if lat is not None and lon is not None:
        return lat, lon
    coords = KNOWN_SITE_COORDS.get(site.strip().lower())
    if coords:
        return coords
    return lat, lon


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class LocalRepairStore:
    """Thread-safe JSON storage for repair records and local keyword recall."""

    def __init__(self, file_path: Path = LOCAL_STORE_PATH) -> None:
        self.file_path = file_path
        self._lock = threading.RLock()

    def _ensure_parent(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def _read_all_raw(self) -> list[dict]:
        with self._lock:
            if not self.file_path.exists():
                return []
            try:
                content = self.file_path.read_text(encoding="utf-8").strip()
                if not content:
                    return []
                data = json.loads(content)
                return data if isinstance(data, list) else []
            except (json.JSONDecodeError, OSError):
                return []

    def _write_all_raw(self, records: list[dict]) -> None:
        with self._lock:
            self._ensure_parent()
            tmp_path = self.file_path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp_path.replace(self.file_path)

    def list_records(
        self,
        site: str | None = None,
        brand: str | None = None,
        severity: str | None = None,
        search: str | None = None,
    ) -> list[RepairRecordOut]:
        """List stored repair records newest-first with optional filters."""
        raw_items = self._read_all_raw()
        records = [RepairRecordOut(**item) for item in raw_items]
        records.sort(key=lambda r: r.created_at, reverse=True)

        if site and site.strip():
            site_q = site.strip().lower()
            records = [r for r in records if site_q in r.site.lower()]
        if brand and brand.strip():
            brand_q = brand.strip().lower()
            records = [r for r in records if brand_q in r.inverter_brand.lower() or brand_q in r.equipment.lower()]
        if severity and severity.strip():
            sev_q = severity.strip().lower()
            records = [r for r in records if r.severity.lower() == sev_q]
        if search and search.strip():
            q_lower = search.strip().lower()
            records = [
                r
                for r in records
                if q_lower in r.summary_text.lower()
                or q_lower in r.error_code.lower()
                or any(q_lower in t.lower() for t in r.tags)
            ]
        return records

    def add_record(
        self,
        payload: RepairRecordCreate,
        *,
        hindsight_synced: bool = False,
        hindsight_error: str | None = None,
        record_id: str | None = None,
        created_at: str | None = None,
    ) -> RepairRecordOut:
        """Create and persist a repair record locally."""
        lat, lon = infer_site_coordinates(payload.site, payload.latitude, payload.longitude)
        normalized_tags = sorted(
            {
                t.strip().lower()
                for t in [
                    *payload.tags,
                    payload.site.lower().replace(" ", "-"),
                    payload.inverter_brand.lower(),
                    payload.error_code.lower().replace(" ", "-"),
                ]
                if t and t.strip()
            }
        )
        enriched = payload.model_copy(
            update={
                "latitude": lat,
                "longitude": lon,
                "tags": normalized_tags,
            }
        )
        record = RepairRecordOut(
            **enriched.model_dump(),
            id=record_id or f"rep-{uuid.uuid4().hex[:10]}",
            created_at=created_at or datetime.now(timezone.utc).isoformat(),
            hindsight_synced=hindsight_synced,
            hindsight_error=hindsight_error,
            summary_text=format_repair_summary(enriched),
        )
        with self._lock:
            existing = self._read_all_raw()
            existing.append(record.model_dump())
            self._write_all_raw(existing)
        return record

    def mark_synced(self, record_id: str, synced: bool, error: str | None = None) -> bool:
        """Update sync state for an existing record."""
        with self._lock:
            items = self._read_all_raw()
            updated = False
            for item in items:
                if item.get("id") == record_id:
                    item["hindsight_synced"] = synced
                    item["hindsight_error"] = error
                    updated = True
                    break
            if updated:
                self._write_all_raw(items)
            return updated

    def delete_record(self, record_id: str) -> bool:
        """Delete a local repair record by ID."""
        with self._lock:
            items = self._read_all_raw()
            filtered = [item for item in items if item.get("id") != record_id]
            if len(filtered) == len(items):
                return False
            self._write_all_raw(filtered)
            return True

    def unsynced_records(self) -> list[RepairRecordOut]:
        """Return records that have not yet been retained in Hindsight."""
        return [r for r in self.list_records() if not r.hindsight_synced]

    def search_records(
        self,
        query: str,
        *,
        site: str | None = None,
        error_code: str | None = None,
        top_k: int = 6,
    ) -> list[RecalledMemoryItem]:
        """Weighted keyword overlap recall for offline/fallback mode."""
        records = self.list_records(site=site)
        if not records:
            return []

        query_tokens = _tokenize(query)
        if error_code:
            query_tokens |= _tokenize(error_code)

        scored: list[tuple[float, RepairRecordOut]] = []
        for rec in records:
            haystack = " ".join(
                [
                    rec.site,
                    rec.equipment,
                    rec.inverter_brand,
                    rec.error_code,
                    rec.symptom,
                    rec.root_cause,
                    rec.resolution,
                    " ".join(rec.parts_replaced),
                    " ".join(rec.tags),
                ]
            )
            doc_tokens = _tokenize(haystack)
            if not query_tokens:
                score = 0.5
            else:
                overlap = len(query_tokens & doc_tokens)
                score = overlap / max(len(query_tokens), 1)
                if error_code and error_code.strip().lower() in rec.error_code.lower():
                    score += 0.5
                if site and site.strip().lower() in rec.site.lower():
                    score += 0.25
                # Exact phrase boost for error numbers like "117"
                for tok in query_tokens:
                    if tok.isdigit() and tok in rec.error_code.lower():
                        score += 0.4
            if score > 0 or not query_tokens:
                scored.append((round(min(score, 1.0), 4), rec))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        # If nothing matched tokens, return the most recent records with low score
        if not scored:
            scored = [(0.1, rec) for rec in records[:top_k]]

        results: list[RecalledMemoryItem] = []
        for score, rec in scored[:top_k]:
            results.append(
                RecalledMemoryItem(
                    id=rec.id,
                    text=rec.summary_text,
                    score=score,
                    source="local_fallback",
                    tags=rec.tags,
                    metadata={
                        "site": rec.site,
                        "equipment": rec.equipment,
                        "inverter_brand": rec.inverter_brand,
                        "error_code": rec.error_code,
                        "technician": rec.technician,
                        "severity": rec.severity,
                        "status": rec.status,
                    },
                    occurred_at=rec.created_at,
                )
            )
        return results

    def stats(self) -> dict[str, int]:
        records = self.list_records()
        return {
            "total": len(records),
            "unsynced": sum(1 for r in records if not r.hindsight_synced),
        }


def iter_repair_tags(record: RepairRecordCreate) -> list[str]:
    """Build normalized Hindsight tags for a repair record."""
    raw: Iterable[str] = [
        *record.tags,
        record.site.lower().replace(" ", "-"),
        record.inverter_brand.lower(),
        record.error_code.lower().replace(" ", "-"),
        f"severity-{record.severity}",
    ]
    return sorted({t.strip() for t in raw if t and t.strip()})
