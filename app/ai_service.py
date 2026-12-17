"""Groq LLM integration for field repair extraction and diagnostic synthesis."""

from __future__ import annotations

import json
import re
from typing import Any

from groq import AsyncGroq

from app.config import get_settings, is_valid_secret
from app.models import RecalledMemoryItem, RepairRecordCreate

KNOWN_BRANDS = ("Growatt", "Sungrow", "Luminous", "Fronius", "GoodWe", "Huawei", "SMA", "Delta", "Havells")
KNOWN_SITES = (
    "Kondapur",
    "Gachibowli",
    "Madhapur",
    "Jubilee Hills",
    "Banjara Hills",
    "Kukatpally",
    "HITEC City",
    "Secunderabad",
    "Uppal",
    "Shamshabad",
)


def _get_groq_client(api_key_override: str | None = None) -> tuple[AsyncGroq | None, str]:
    settings = get_settings()
    key = api_key_override.strip() if api_key_override and is_valid_secret(api_key_override) else settings.groq_api_key
    if not is_valid_secret(key):
        return None, settings.groq_model
    return AsyncGroq(api_key=key, timeout=25.0), settings.groq_model


def _heuristic_extract_repair(raw_notes: str, technician: str, site_hint: str) -> RepairRecordCreate:
    """Deterministic fallback parser when GROQ_API_KEY is not configured."""
    text = raw_notes.strip()
    lower = text.lower()

    site = site_hint.strip() or "Unknown Site"
    for candidate in KNOWN_SITES:
        if candidate.lower() in lower:
            site = candidate
            break

    brand = "Solar Inverter"
    for b in KNOWN_BRANDS:
        if b.lower() in lower:
            brand = b
            break

    kw_match = re.search(r"(\d+(?:\.\d+)?)\s*kw\b", lower)
    power_kw = float(kw_match.group(1)) if kw_match else None

    err_match = re.search(r"(error\s*[-#:]?\s*\w+|state\s+\d+|iso\s*fault|vac\s*failure|fault\s*[-#:]?\s*\w+)", text, re.I)
    error_code = err_match.group(1).strip() if err_match else ""

    equipment_parts = [brand]
    if power_kw is not None:
        equipment_parts.append(f"{power_kw:g}kW")
    equipment_parts.append("Inverter")
    equipment = " ".join(equipment_parts)

    severity = "medium"
    if any(w in lower for w in ("fire", "arc", "smoke", "burnt", "critical", "charred")):
        severity = "critical"
    elif any(w in lower for w in ("trip", "fault", "offline", "zero export", "failed", "down")):
        severity = "high"

    sentences = [s.strip() for s in re.split(r"[.;\n]+", text) if s.strip()]
    symptom = sentences[0] if sentences else text[:300]
    resolution = sentences[-1] if len(sentences) > 1 else f"Inspected and serviced per field notes: {text[:300]}"

    parts_replaced: list[str] = []
    part_match = re.search(r"replaced\s+(?:the\s+)?([^.;,\n]+)", text, re.I)
    if part_match:
        parts_replaced.append(part_match.group(1).strip())

    return RepairRecordCreate(
        site=site,
        equipment=equipment,
        inverter_brand=brand,
        power_kw=power_kw,
        error_code=error_code,
        symptom=symptom,
        root_cause="Parsed heuristically from technician field notes.",
        resolution=resolution,
        parts_replaced=parts_replaced,
        technician=technician or "Field Tech",
        severity=severity,  # type: ignore[arg-type]
        status="resolved",
        notes=text,
    )


def _extractive_diagnosis(
    query: str,
    recalled_memories: list[RecalledMemoryItem],
    reflect_summary: str | None,
) -> str:
    """Create a structured diagnostic summary without calling Groq."""
    if not recalled_memories and not reflect_summary:
        return (
            "### No Matching Past Repairs Found\n\n"
            f"No historical repair records matched **\"{query}\"**.\n\n"
            "**Next Steps:**\n"
            "- Log this incident once resolved so future technicians can recall it.\n"
            "- Load sample solar field repairs or add a valid `GROQ_API_KEY` and `HINDSIGHT_API_KEY` in `.env`."
        )

    lines: list[str] = [
        "### Field Diagnostic Summary (Extractive Mode)",
        "_Add a valid `GROQ_API_KEY` in `.env` to enable full Groq LLM troubleshooting synthesis._\n",
    ]
    if reflect_summary:
        lines.append("#### Hindsight Reflection")
        lines.append(reflect_summary.strip())
        lines.append("")

    lines.append(f"#### Top {len(recalled_memories)} Relevant Past Repairs")
    for idx, mem in enumerate(recalled_memories, start=1):
        score_str = f" (relevance {mem.score:.2f})" if mem.score is not None else ""
        lines.append(f"{idx}. **{mem.metadata.get('site', 'Site')} · {mem.metadata.get('error_code', 'Repair')}**{score_str}: {mem.text}")

    lines.append("\n#### Recommended Field Verification")
    lines.append("- Verify DC & AC isolation before inspecting terminals, MC4 connectors, or relay modules.")
    lines.append("- Cross-check the parts replaced in the top matching historical repair above.")
    return "\n".join(lines)


class AIService:
    """Groq-powered parsing and field diagnostic reasoning."""

    async def extract_repair_from_notes(
        self,
        raw_notes: str,
        *,
        technician: str = "Field Tech",
        site_hint: str = "",
        api_key_override: str | None = None,
    ) -> tuple[RepairRecordCreate, str, str | None]:
        """Parse unstructured technician notes into a RepairRecordCreate."""
        client, model = _get_groq_client(api_key_override)
        if client is None:
            parsed = _heuristic_extract_repair(raw_notes, technician, site_hint)
            return parsed, "heuristic", "GROQ_API_KEY is not configured; used local heuristic parser."

        system_prompt = (
            "You extract structured solar PV field repair reports from technician notes. "
            "Return ONLY valid JSON matching these keys: "
            "site (string), equipment (string), inverter_brand (string), power_kw (number or null), "
            "error_code (string), symptom (string), root_cause (string), resolution (string), "
            "parts_replaced (array of strings), technician (string), "
            "severity (one of: low, medium, high, critical), status (one of: resolved, monitoring, escalated), "
            "tags (array of lowercase hyphenated strings), notes (string)."
        )
        user_prompt = (
            f"Technician name: {technician}\n"
            f"Site hint (if any): {site_hint or 'none'}\n"
            f"Field notes:\n{raw_notes}"
        )

        try:
            completion = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            raw_json = completion.choices[0].message.content or "{}"
            data: dict[str, Any] = json.loads(raw_json)
            if not data.get("technician"):
                data["technician"] = technician
            if site_hint and (not data.get("site") or data.get("site") == "Unknown Site"):
                data["site"] = site_hint
            if not data.get("notes"):
                data["notes"] = raw_notes
            record = RepairRecordCreate(**data)
            return record, "groq", None
        except Exception as exc:
            parsed = _heuristic_extract_repair(raw_notes, technician, site_hint)
            return parsed, "heuristic", f"Groq extraction failed ({exc}); fell back to heuristic parser."
        finally:
            await client.close()

    async def synthesize_diagnosis(
        self,
        query: str,
        recalled_memories: list[RecalledMemoryItem],
        *,
        reflect_summary: str | None = None,
        api_key_override: str | None = None,
    ) -> tuple[str, str, str | None]:
        """Generate actionable solar field diagnostic guidance from recalled memories."""
        client, model = _get_groq_client(api_key_override)
        if client is None:
            return (
                _extractive_diagnosis(query, recalled_memories, reflect_summary),
                "extractive_fallback",
                "GROQ_API_KEY is not configured; showing extractive summary from recalled memories.",
            )

        memory_context = "\n".join(
            f"- [Memory {i} | source={m.source} | id={m.id}] {m.text}"
            for i, m in enumerate(recalled_memories, start=1)
        ) or "No prior matching repair memories found."

        reflect_block = f"\nHindsight Reflection Summary:\n{reflect_summary}\n" if reflect_summary else ""

        system_prompt = (
            "You are FixMemory, a senior solar PV & inverter field engineering assistant. "
            "Use ONLY the provided historical repair memories to advise the field technician. "
            "Be concise, practical, and safety-first. Format your answer in clean markdown with sections:\n"
            "1. **Probable Root Cause** (cite matching past repairs)\n"
            "2. **Step-by-Step Field Checks**\n"
            "3. **Recommended Fix & Spare Parts**\n"
            "4. **Safety Precaution**\n"
            "If the memories do not cover the exact issue, say so explicitly and avoid inventing history."
        )
        user_prompt = (
            f"Technician Question:\n{query}\n\n"
            f"Retrieved Historical Repairs:\n{memory_context}\n"
            f"{reflect_block}"
        )

        try:
            completion = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=900,
            )
            answer = (completion.choices[0].message.content or "").strip()
            if not answer:
                raise ValueError("Empty response from Groq")
            return answer, "groq", None
        except Exception as exc:
            return (
                _extractive_diagnosis(query, recalled_memories, reflect_summary),
                "extractive_fallback",
                f"Groq diagnosis failed ({exc}); showing extractive summary.",
            )
        finally:
            await client.close()
