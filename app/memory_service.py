"""Hindsight memory integration with transparent local fallback."""

from __future__ import annotations

from typing import Any

from hindsight_client import Hindsight

from app.config import Settings, get_settings, is_valid_secret
from app.local_store import LocalRepairStore, format_repair_summary, iter_repair_tags
from app.models import RecalledMemoryItem, RepairRecordCreate, RepairRecordOut, SyncResponse

BANK_MISSION = (
    "Long-term field engineering memory for solar PV installations, inverters, "
    "combiner boxes, error codes, root causes, replaced parts, and repair resolutions."
)


class MemoryService:
    """Coordinates Hindsight cloud/server memory with local persistent storage."""

    def __init__(self, store: LocalRepairStore | None = None) -> None:
        self.store = store or LocalRepairStore()

    def _build_client(self, settings: Settings, api_key_override: str | None = None) -> Hindsight | None:
        key = api_key_override.strip() if api_key_override and is_valid_secret(api_key_override) else settings.hindsight_api_key
        if not settings.hindsight_url or not is_valid_secret(key):
            return None
        return Hindsight(
            base_url=settings.hindsight_url,
            api_key=key,
            timeout=20.0,
            user_agent="fixmemory-solar/1.0.0",
        )

    async def check_connection(self, api_key_override: str | None = None) -> tuple[bool, str]:
        """Verify Hindsight connectivity and ensure the target bank exists."""
        settings = get_settings()
        client = self._build_client(settings, api_key_override)
        if client is None:
            return False, "HINDSIGHT_API_KEY is missing or still set to a placeholder in .env."
        try:
            try:
                await client.acreate_bank(
                    bank_id=settings.hindsight_bank_id,
                    name=settings.hindsight_bank_name,
                    mission=BANK_MISSION,
                )
            except Exception as bank_exc:
                # Bank-scoped keys may not permit PUT /banks/{id}; verify memory access before failing.
                try:
                    await client.alist_memories(bank_id=settings.hindsight_bank_id, limit=1)
                except Exception as list_exc:
                    detail = getattr(list_exc, "body", None) or str(list_exc) or str(bank_exc)
                    return False, f"Hindsight connection failed: {detail}"
            return True, f"Connected to Hindsight ({settings.hindsight_url}) · bank '{settings.hindsight_bank_id}'"
        except Exception as exc:
            return False, f"Hindsight connection failed: {exc}"
        finally:
            await client.aclose()

    async def retain_repair(
        self,
        payload: RepairRecordCreate,
        api_key_override: str | None = None,
    ) -> RepairRecordOut:
        """Persist repair locally and retain it in Hindsight when available."""
        settings = get_settings()
        summary = format_repair_summary(payload)
        tags = iter_repair_tags(payload)
        metadata = {
            "site": payload.site,
            "equipment": payload.equipment,
            "inverter_brand": payload.inverter_brand,
            "error_code": payload.error_code,
            "technician": payload.technician,
            "severity": payload.severity,
            "status": payload.status,
        }

        hindsight_synced = False
        hindsight_error: str | None = None
        client = self._build_client(settings, api_key_override)
        if client is None:
            hindsight_error = "Hindsight API key not configured; saved to local store only."
        else:
            try:
                try:
                    await client.acreate_bank(
                        bank_id=settings.hindsight_bank_id,
                        name=settings.hindsight_bank_name,
                        mission=BANK_MISSION,
                    )
                except Exception:
                    # Bank may already exist or key may be bank-scoped without PUT /banks permission.
                    pass
                await client.aretain(
                    bank_id=settings.hindsight_bank_id,
                    content=summary,
                    context=f"Solar field repair at {payload.site} ({payload.equipment})",
                    metadata=metadata,
                    tags=tags,
                )
                hindsight_synced = True
            except Exception as exc:
                hindsight_error = f"Hindsight retain failed: {exc}"
            finally:
                await client.aclose()

        return self.store.add_record(
            payload,
            hindsight_synced=hindsight_synced,
            hindsight_error=hindsight_error,
        )

    async def recall_repairs(
        self,
        query: str,
        *,
        site: str | None = None,
        error_code: str | None = None,
        top_k: int = 6,
        include_reflect: bool = True,
        api_key_override: str | None = None,
    ) -> tuple[list[RecalledMemoryItem], str | None, str, list[str]]:
        """Recall relevant repair memories from Hindsight, or fall back to local search."""
        settings = get_settings()
        warnings: list[str] = []
        enriched_query = query.strip()
        if site:
            enriched_query = f"{enriched_query} (Site: {site})"
        if error_code:
            enriched_query = f"{enriched_query} (Error code: {error_code})"

        client = self._build_client(settings, api_key_override)
        if client is None:
            warnings.append("Hindsight API key is not configured; using local fallback search.")
            local_items = self.store.search_records(query, site=site, error_code=error_code, top_k=top_k)
            return local_items, None, "local_fallback", warnings

        try:
            recall_resp = await client.arecall(
                bank_id=settings.hindsight_bank_id,
                query=enriched_query,
                budget="mid",
                max_tokens=4096,
            )
            items: list[RecalledMemoryItem] = []
            for res in (recall_resp.results or [])[:top_k]:
                score_val: float | None = None
                if res.scores is not None:
                    score_val = (
                        getattr(res.scores, "final", None)
                        if getattr(res.scores, "final", None) is not None
                        else getattr(res.scores, "reranker", None)
                    )
                items.append(
                    RecalledMemoryItem(
                        id=res.id,
                        text=res.text,
                        score=score_val,
                        source="hindsight",
                        tags=list(res.tags or []),
                        metadata=dict(res.metadata or {}),
                        occurred_at=res.occurred_start or res.mentioned_at,
                    )
                )

            reflect_text: str | None = None
            if include_reflect:
                try:
                    reflect_resp = await client.areflect(
                        bank_id=settings.hindsight_bank_id,
                        query=enriched_query,
                        budget="low",
                        context="Provide concise solar field diagnostic insights from past repairs.",
                    )
                    reflect_text = reflect_resp.text
                except Exception as reflect_exc:
                    warnings.append(f"Hindsight reflect unavailable: {reflect_exc}")

            return items, reflect_text, "hindsight", warnings
        except Exception as exc:
            warnings.append(f"Hindsight recall failed ({exc}); fell back to local store.")
            local_items = self.store.search_records(query, site=site, error_code=error_code, top_k=top_k)
            return local_items, None, "local_fallback", warnings
        finally:
            await client.aclose()

    async def list_hindsight_memories(
        self,
        limit: int = 50,
        api_key_override: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Fetch raw memory units directly from Hindsight bank if connected."""
        settings = get_settings()
        client = self._build_client(settings, api_key_override)
        if client is None:
            return [], "Hindsight API key not configured."
        try:
            resp = await client.alist_memories(bank_id=settings.hindsight_bank_id, limit=limit)
            items = [
                {
                    "id": m.id,
                    "text": m.text,
                    "type": m.type,
                    "context": m.context,
                    "tags": list(m.tags or []),
                    "metadata": dict(m.metadata or {}),
                    "occurred_start": m.occurred_start,
                }
                for m in (resp.items or [])
            ]
            return items, None
        except Exception as exc:
            return [], str(exc)
        finally:
            await client.aclose()

    async def sync_unsynced_to_hindsight(self, api_key_override: str | None = None) -> SyncResponse:
        """Push locally queued repair records into Hindsight."""
        settings = get_settings()
        pending = self.store.unsynced_records()
        if not pending:
            return SyncResponse(attempted=0, synced=0, failed=0, errors=[])

        client = self._build_client(settings, api_key_override)
        if client is None:
            return SyncResponse(
                attempted=len(pending),
                synced=0,
                failed=len(pending),
                errors=["Hindsight API key is not configured."],
            )

        synced = 0
        failed = 0
        errors: list[str] = []
        try:
            try:
                await client.acreate_bank(
                    bank_id=settings.hindsight_bank_id,
                    name=settings.hindsight_bank_name,
                    mission=BANK_MISSION,
                )
            except Exception:
                # Bank may already exist or key may be bank-scoped without PUT /banks permission.
                pass
            for rec in pending:
                try:
                    await client.aretain(
                        bank_id=settings.hindsight_bank_id,
                        content=rec.summary_text or format_repair_summary(rec),
                        context=f"Solar field repair at {rec.site} ({rec.equipment})",
                        timestamp=rec.created_at,
                        metadata={
                            "site": rec.site,
                            "equipment": rec.equipment,
                            "inverter_brand": rec.inverter_brand,
                            "error_code": rec.error_code,
                            "technician": rec.technician,
                            "severity": rec.severity,
                            "status": rec.status,
                        },
                        tags=iter_repair_tags(rec),
                    )
                    self.store.mark_synced(rec.id, True, None)
                    synced += 1
                except Exception as exc:
                    failed += 1
                    err_msg = f"{rec.id}: {exc}"
                    errors.append(err_msg)
                    self.store.mark_synced(rec.id, False, str(exc))
        except Exception as exc:
            return SyncResponse(
                attempted=len(pending),
                synced=synced,
                failed=len(pending) - synced,
                errors=[f"Bank initialization failed: {exc}"],
            )
        finally:
            await client.aclose()

        return SyncResponse(attempted=len(pending), synced=synced, failed=failed, errors=errors)
