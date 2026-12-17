"""Streamlit web application & responsive dashboard for FixMemory — Solar Field AI."""

from __future__ import annotations

import asyncio
import base64
import html
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import pydeck as pdk
import streamlit as st

from app.ai_service import AIService
from app.config import get_settings
from app.local_store import LocalRepairStore
from app.memory_service import MemoryService
from app.models import DiagnosisRequest, QuickLogRequest, RepairRecordCreate

st.set_page_config(
    page_title="FixMemory · Solar Field AI",
    page_icon=":material/solar_power:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

NAV_PAGES = ["Home", "Diagnose", "Log Repair", "Fleet Map", "Records"]


def _run_async(coro):
    return asyncio.run(coro)


@st.cache_data
def _load_hero_bg_data_uri() -> str:
    img_path = Path(__file__).resolve().parent / "assets" / "solar-hero-bg.jpg"
    if not img_path.exists():
        return ""
    encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


class BackendBridge:
    """Internal backend bridge: talks to FastAPI server or falls back transparently to backend services."""

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.backend_url.rstrip("/")
        self._store = LocalRepairStore()
        self._memory = MemoryService(store=self._store)
        self._ai = AIService()
        self.via_api = self._check_api_alive()

    def _check_api_alive(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/health", timeout=1.2)
            return resp.status_code == 200
        except Exception:
            return False

    def list_repairs(
        self,
        site: str | None = None,
        brand: str | None = None,
        severity: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        if self.via_api:
            params = {k: v for k, v in {"site": site, "brand": brand, "severity": severity, "search": search}.items() if v}
            resp = httpx.get(f"{self.base_url}/api/repairs", params=params, timeout=10.0)
            resp.raise_for_status()
            return resp.json()
        return [r.model_dump() for r in self._store.list_records(site=site, brand=brand, severity=severity, search=search)]

    def create_repair(self, payload: RepairRecordCreate) -> dict[str, Any]:
        if self.via_api:
            resp = httpx.post(f"{self.base_url}/api/repairs", json=payload.model_dump(), timeout=25.0)
            resp.raise_for_status()
            return resp.json()
        rec = _run_async(self._memory.retain_repair(payload))
        return rec.model_dump()

    def quick_log(self, raw_notes: str, technician: str, site_hint: str) -> dict[str, Any]:
        req = QuickLogRequest(
            raw_notes=raw_notes,
            technician=technician,
            site_hint=site_hint,
            save_immediately=True,
        )
        if self.via_api:
            resp = httpx.post(f"{self.base_url}/api/repairs/quick-log", json=req.model_dump(), timeout=35.0)
            resp.raise_for_status()
            return resp.json()

        async def _run():
            parsed, parser_used, warning = await self._ai.extract_repair_from_notes(
                raw_notes,
                technician=technician,
                site_hint=site_hint,
            )
            saved = (await self._memory.retain_repair(parsed)).model_dump()
            return {
                "parsed": parsed.model_dump(),
                "saved_record": saved,
                "parser_used": parser_used,
                "warning": warning,
            }

        return _run_async(_run())

    def diagnose(self, query: str, site: str | None, error_code: str | None, include_reflect: bool = True) -> dict[str, Any]:
        req = DiagnosisRequest(
            query=query,
            site=site or None,
            error_code=error_code or None,
            include_reflect=include_reflect,
        )
        if self.via_api:
            resp = httpx.post(f"{self.base_url}/api/diagnose", json=req.model_dump(), timeout=45.0)
            resp.raise_for_status()
            return resp.json()

        async def _run():
            memories, reflect_summary, memory_backend, warnings = await self._memory.recall_repairs(
                query,
                site=site or None,
                error_code=error_code or None,
                include_reflect=include_reflect,
            )
            diagnosis_md, ai_backend, ai_warning = await self._ai.synthesize_diagnosis(
                query,
                memories,
                reflect_summary=reflect_summary,
            )
            if ai_warning:
                warnings.append(ai_warning)
            return {
                "query": query,
                "diagnosis_markdown": diagnosis_md,
                "recalled_memories": [m.model_dump() for m in memories],
                "reflect_summary": reflect_summary,
                "memory_backend": memory_backend,
                "ai_backend": ai_backend,
                "warnings": warnings,
            }

        return _run_async(_run())

    def delete_repair(self, repair_id: str) -> None:
        if self.via_api:
            resp = httpx.delete(f"{self.base_url}/api/repairs/{repair_id}", timeout=10.0)
            resp.raise_for_status()
            return
        self._store.delete_record(repair_id)


# ---------------------------------------------------------------------------
# Session state initialization & navigation callbacks
# ---------------------------------------------------------------------------
if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home"
if "diag_query" not in st.session_state:
    st.session_state["diag_query"] = ""


def go_to(page: str) -> None:
    st.session_state["nav_page"] = page


def set_preset_and_diagnose_view(preset_query: str) -> None:
    st.session_state["diag_query"] = preset_query
    st.session_state["nav_page"] = "Diagnose"


backend = BackendBridge()
all_repairs = backend.list_repairs()
resolved_count = sum(1 for r in all_repairs if r.get("status") == "resolved")
active_sites = sorted({r.get("site", "") for r in all_repairs if r.get("site")})
active_techs = sorted({r.get("technician", "") for r in all_repairs if r.get("technician")})
_live_sig = (len(all_repairs), all_repairs[0]["id"] if all_repairs else "")


@st.fragment(run_every="5s")
def _realtime_sync_watcher() -> None:
    """Detect real-time updates from external API clients and refresh view when data changes."""
    if st.session_state.get("nav_page") == "Log Repair":
        return
    latest = backend.list_repairs()
    new_sig = (len(latest), latest[0]["id"] if latest else "")
    if new_sig != _live_sig:
        st.rerun()


_realtime_sync_watcher()


# ---------------------------------------------------------------------------
# Global Responsive Glassmorphism CSS + Solar Background Image
# ---------------------------------------------------------------------------
_hero_bg_uri = _load_hero_bg_data_uri()
_hero_bg_layer = (
    f"linear-gradient(125deg, rgba(7, 25, 52, 0.80) 0%, rgba(10, 46, 92, 0.62) 55%, rgba(180, 83, 9, 0.45) 100%), url('{_hero_bg_uri}')"
    if _hero_bg_uri
    else "linear-gradient(135deg, #072247 0%, #0A2E5C 62%, #114382 100%)"
)
_steps_bg_layer = (
    f"linear-gradient(135deg, rgba(7, 25, 52, 0.86) 0%, rgba(10, 46, 92, 0.78) 100%), url('{_hero_bg_uri}')"
    if _hero_bg_uri
    else "linear-gradient(135deg, #072247 0%, #0A2E5C 100%)"
)
_page_bg_css = (
    f"""
      .stApp {{
        background:
          radial-gradient(circle at 12% 10%, rgba(251, 146, 60, 0.14), transparent 42%),
          radial-gradient(circle at 88% 18%, rgba(14, 116, 144, 0.12), transparent 45%),
          linear-gradient(180deg, rgba(248, 250, 252, 0.90) 0%, rgba(241, 245, 249, 0.96) 100%),
          url('{_hero_bg_uri}') center top / cover fixed no-repeat;
      }}
    """
    if _hero_bg_uri
    else ""
)

st.html(
    f"""
    <style>
      {_page_bg_css}
      .st-key-top_navbar {{
        background: rgba(255, 255, 255, 0.72);
        backdrop-filter: blur(16px) saturate(160%);
        -webkit-backdrop-filter: blur(16px) saturate(160%);
        border: 1px solid rgba(255, 255, 255, 0.78);
        border-radius: 14px;
        padding: 10px 16px;
        box-shadow: 0 8px 24px rgba(10, 46, 92, 0.08);
        margin-bottom: 12px;
      }}
      .fm-nav-brand {{
        display: flex;
        align-items: center;
        gap: 10px;
      }}
      .fm-nav-logo {{
        width: 34px;
        height: 34px;
        border-radius: 8px;
        background: linear-gradient(135deg, #0A2E5C 0%, #EA580C 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 16px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        box-shadow: 0 4px 10px rgba(234, 88, 12, 0.28);
      }}
      .fm-nav-title {{
        font-family: 'Barlow Condensed', 'Inter', sans-serif;
        font-size: 22px;
        font-weight: 800;
        color: #0A2E5C;
        line-height: 1;
        letter-spacing: 0.02em;
      }}
      .fm-nav-sub {{
        font-size: 11px;
        font-weight: 600;
        color: #475569;
      }}
      .fm-hero {{
        position: relative;
        overflow: hidden;
        background: {_hero_bg_layer};
        background-size: cover;
        background-position: center;
        border-radius: 18px;
        padding: 38px 36px 42px 36px;
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 0.25);
        box-shadow: 0 18px 42px rgba(7, 25, 52, 0.26);
        margin-bottom: 12px;
      }}
      .fm-hero::after {{
        content: "";
        position: absolute;
        top: -40px;
        right: -55px;
        width: 240px;
        height: 140%;
        background: linear-gradient(180deg, rgba(234, 88, 12, 0.55), rgba(249, 115, 22, 0.20));
        transform: skewX(-16deg);
        opacity: 0.35;
        pointer-events: none;
      }}
      .fm-hero-grid {{
        position: relative;
        z-index: 1;
        display: grid;
        grid-template-columns: 1.5fr 1fr;
        gap: 28px;
        align-items: center;
      }}
      .fm-eyebrow {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #FED7AA;
        background: rgba(15, 23, 42, 0.36);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.22);
        padding: 5px 12px;
        border-radius: 999px;
        margin-bottom: 12px;
      }}
      .fm-dot {{
        width: 8px;
        height: 8px;
        border-radius: 999px;
        background: #FB923C;
        display: inline-block;
      }}
      .fm-title {{
        font-family: 'Barlow Condensed', 'Inter', sans-serif;
        font-size: 40px;
        font-weight: 800;
        line-height: 1.04;
        letter-spacing: 0.01em;
        text-transform: uppercase;
        margin: 0 0 14px 0;
        color: #FFFFFF;
        text-shadow: 0 2px 14px rgba(2, 12, 27, 0.38);
      }}
      .fm-lead {{
        font-size: 14px;
        color: #F1F5F9;
        line-height: 1.55;
        margin: 0 0 16px 0;
        max-width: 560px;
      }}
      .fm-checks {{
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px 18px;
        font-size: 14px;
        color: #F8FAFC;
      }}
      .fm-check-item {{
        display: flex;
        align-items: center;
        gap: 8px;
        font-weight: 500;
      }}
      .fm-check-icon {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 18px;
        height: 18px;
        border-radius: 999px;
        background: #EA580C;
        color: #FFFFFF;
        font-size: 11px;
        font-weight: 800;
        flex-shrink: 0;
      }}
      .fm-hero-card {{
        background: rgba(15, 23, 42, 0.48);
        backdrop-filter: blur(20px) saturate(165%);
        -webkit-backdrop-filter: blur(20px) saturate(165%);
        color: #FFFFFF;
        border-radius: 16px;
        padding: 22px;
        border: 1px solid rgba(255, 255, 255, 0.28);
        border-top: 3px solid #FB923C;
        box-shadow: 0 14px 32px rgba(2, 12, 27, 0.35);
      }}
      .fm-hero-card-title {{
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #FDBA74;
        margin-bottom: 4px;
      }}
      .fm-hero-card-main {{
        font-family: 'Barlow Condensed', 'Inter', sans-serif;
        font-size: 24px;
        font-weight: 700;
        color: #FFFFFF;
        margin-bottom: 12px;
      }}
      .fm-mini-stats {{
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 10px;
      }}
      .fm-mini-stat {{
        background: rgba(255, 255, 255, 0.12);
        border: 1px solid rgba(255, 255, 255, 0.20);
        border-radius: 10px;
        padding: 10px 12px;
      }}
      .fm-mini-val {{
        font-size: 21px;
        font-weight: 800;
        color: #FFFFFF;
        line-height: 1.1;
      }}
      .fm-mini-lbl {{
        font-size: 11px;
        font-weight: 600;
        color: #E2E8F0;
        margin-top: 2px;
      }}
      .fm-brands {{
        display: flex;
        flex-wrap: wrap;
        justify-content: space-around;
        align-items: center;
        gap: 12px 20px;
        padding: 14px 18px;
        margin: 10px 0 16px 0;
        background: rgba(255, 255, 255, 0.68);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.78);
        box-shadow: 0 6px 20px rgba(10, 46, 92, 0.05);
        border-radius: 12px;
        color: #0A2E5C;
        font-family: 'Barlow Condensed', 'Inter', sans-serif;
        font-weight: 700;
        font-size: 18px;
        letter-spacing: 0.08em;
      }}
      .fm-chat-band {{
        background: {_steps_bg_layer};
        background-size: cover;
        background-position: center bottom;
        border: 1px solid rgba(255, 255, 255, 0.24);
        border-radius: 18px;
        padding: 26px 28px;
        color: #FFFFFF;
        margin: 14px 0;
        box-shadow: 0 16px 36px rgba(7, 25, 52, 0.20);
      }}
      .fm-chat-shell {{
        background: rgba(15, 23, 42, 0.54);
        backdrop-filter: blur(18px) saturate(160%);
        -webkit-backdrop-filter: blur(18px) saturate(160%);
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 14px;
        padding: 16px 18px;
        margin-top: 14px;
      }}
      .fm-chat-topbar {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-bottom: 10px;
        margin-bottom: 14px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.14);
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.05em;
        color: #E2E8F0;
      }}
      .fm-chat-stream {{
        display: flex;
        flex-direction: column;
        gap: 12px;
      }}
      .fm-chat-row {{
        display: flex;
        align-items: flex-end;
        gap: 10px;
        opacity: 0;
        animation: fmChatReveal 12s infinite;
      }}
      .fm-chat-row.tech {{
        justify-content: flex-end;
      }}
      .fm-chat-row.ai {{
        justify-content: flex-start;
      }}
      .fm-chat-row.m1 {{ animation-delay: 0s; }}
      .fm-chat-row.m2 {{ animation-delay: 0s; }}
      .fm-chat-row.m3 {{ animation-delay: 0s; }}
      .fm-chat-row.m4 {{ animation-delay: 0s; }}
      .fm-chat-avatar {{
        width: 30px;
        height: 30px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 800;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
      }}
      .fm-chat-avatar.ai {{
        background: linear-gradient(135deg, #EA580C, #FB923C);
        color: #FFFFFF;
      }}
      .fm-chat-avatar.tech {{
        background: rgba(255, 255, 255, 0.22);
        border: 1px solid rgba(255, 255, 255, 0.35);
        color: #FFFFFF;
      }}
      .fm-chat-bubble {{
        max-width: 78%;
        border-radius: 14px;
        padding: 10px 14px;
        font-size: 13px;
        line-height: 1.45;
      }}
      .fm-chat-row.tech .fm-chat-bubble {{
        background: linear-gradient(135deg, rgba(234, 88, 12, 0.92), rgba(249, 115, 22, 0.88));
        color: #FFFFFF;
        border-bottom-right-radius: 4px;
        box-shadow: 0 6px 18px rgba(234, 88, 12, 0.25);
      }}
      .fm-chat-row.ai .fm-chat-bubble {{
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.24);
        color: #F8FAFC;
        border-bottom-left-radius: 4px;
      }}
      .fm-chat-tag {{
        display: block;
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #FED7AA;
        margin-bottom: 3px;
      }}
      .fm-typing {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 2px 4px;
      }}
      .fm-typing span {{
        width: 6px;
        height: 6px;
        border-radius: 999px;
        background: #FDBA74;
        animation: fmTypingDot 1.2s infinite ease-in-out;
      }}
      .fm-typing span:nth-child(2) {{ animation-delay: 0.2s; }}
      .fm-typing span:nth-child(3) {{ animation-delay: 0.4s; }}
      @keyframes fmTypingDot {{
        0%, 80%, 100% {{ transform: translateY(0); opacity: 0.45; }}
        40% {{ transform: translateY(-4px); opacity: 1; }}
      }}
      @keyframes fmChatStep1 {{
        0%, 4% {{ opacity: 0; transform: translateY(10px); }}
        10%, 92% {{ opacity: 1; transform: translateY(0); }}
        97%, 100% {{ opacity: 0; transform: translateY(-4px); }}
      }}
      @keyframes fmChatStep2 {{
        0%, 18% {{ opacity: 0; transform: translateY(10px); }}
        26%, 92% {{ opacity: 1; transform: translateY(0); }}
        97%, 100% {{ opacity: 0; transform: translateY(-4px); }}
      }}
      @keyframes fmChatStep3 {{
        0%, 40% {{ opacity: 0; transform: translateY(10px); }}
        48%, 92% {{ opacity: 1; transform: translateY(0); }}
        97%, 100% {{ opacity: 0; transform: translateY(-4px); }}
      }}
      @keyframes fmChatStep4 {{
        0%, 62% {{ opacity: 0; transform: translateY(10px); }}
        70%, 92% {{ opacity: 1; transform: translateY(0); }}
        97%, 100% {{ opacity: 0; transform: translateY(-4px); }}
      }}
      .fm-chat-row.m1 {{ animation: fmChatStep1 11s infinite; }}
      .fm-chat-row.m2 {{ animation: fmChatStep2 11s infinite; }}
      .fm-chat-row.m3 {{ animation: fmChatStep3 11s infinite; }}
      .fm-chat-row.m4 {{ animation: fmChatStep4 11s infinite; }}
      .fm-section-hdr {{
        text-align: center;
        margin: 18px 0 12px 0;
      }}
      .fm-section-eyebrow {{
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.08em;
        color: #EA580C;
        text-transform: uppercase;
      }}
      .fm-section-title {{
        font-family: 'Barlow Condensed', 'Inter', sans-serif;
        font-size: 30px;
        font-weight: 800;
        color: #0A2E5C;
        text-transform: uppercase;
        margin: 4px 0 4px 0;
      }}
      .fm-footer {{
        background: rgba(7, 34, 71, 0.90);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.16);
        color: #CBD5E1;
        border-radius: 14px;
        padding: 20px 24px;
        margin-top: 22px;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        font-size: 13px;
      }}
      .st-key-quick_diag_card {{
        background: rgba(255, 255, 255, 0.78);
        backdrop-filter: blur(18px) saturate(160%);
        -webkit-backdrop-filter: blur(18px) saturate(160%);
        border: 1px solid rgba(255, 255, 255, 0.85);
        box-shadow: 0 12px 30px rgba(10, 46, 92, 0.10);
        border-radius: 14px;
      }}
      /* Tablet responsiveness */
      @media (max-width: 960px) {{
        .fm-hero-grid {{ grid-template-columns: 1fr; gap: 18px; }}
        .fm-title {{ font-size: 32px; }}
      }}
      /* Mobile responsiveness */
      @media (max-width: 640px) {{
        .fm-hero {{ padding: 22px 18px 24px 18px; }}
        .fm-title {{ font-size: 27px; }}
        .fm-checks {{ grid-template-columns: 1fr; font-size: 13px; }}
        .fm-chat-band {{ padding: 18px 14px; }}
        .fm-chat-bubble {{ max-width: 88%; font-size: 12px; }}
        .fm-brands {{ font-size: 15px; padding: 12px; gap: 10px 16px; }}
        .fm-section-title {{ font-size: 24px; }}
        .fm-footer {{ flex-direction: column; align-items: flex-start; }}
      }}
    </style>
    """
)


# ---------------------------------------------------------------------------
# Minimal Sidebar (Navigation + Site Quick Filter Only; No Backend Internals)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### :material/solar_power: FixMemory")
    st.caption("Solar Field Operations")
    for p in NAV_PAGES:
        btn_type = "primary" if st.session_state["nav_page"] == p else "secondary"
        st.button(p, key=f"side_nav_{p}", type=btn_type, width="stretch", on_click=go_to, args=(p,))
    st.space("small")
    st.metric("Verified repairs", resolved_count, border=True)
    st.metric("Active solar sites", len(active_sites), border=True)


# ---------------------------------------------------------------------------
# Top Responsive Navigation Bar (Desktop + Mobile)
# ---------------------------------------------------------------------------
with st.container(key="top_navbar"):
    nav_left, nav_mid, nav_right = st.columns([1.4, 3.2, 1.1], vertical_alignment="center")
    with nav_left:
        st.html(
            """
            <div class="fm-nav-brand">
              <div class="fm-nav-logo">FM</div>
              <div>
                <div class="fm-nav-title">FIXMEMORY</div>
                <div class="fm-nav-sub">Solar Field AI</div>
              </div>
            </div>
            """
        )
    with nav_mid:
        with st.container(horizontal=True, horizontal_alignment="center", vertical_alignment="center"):
            nav_icons = {
                "Home": ":material/home:",
                "Diagnose": ":material/medical_services:",
                "Log Repair": ":material/build:",
                "Fleet Map": ":material/location_on:",
                "Records": ":material/inventory_2:",
            }
            for page_name in NAV_PAGES:
                is_active = st.session_state["nav_page"] == page_name
                st.button(
                    page_name,
                    key=f"top_nav_{page_name}",
                    icon=nav_icons[page_name],
                    type="primary" if is_active else "tertiary",
                    on_click=go_to,
                    args=(page_name,),
                )
    with nav_right:
        st.button(
            "Report fix",
            key="nav_cta_report",
            type="primary",
            icon=":material/add_circle:",
            width="stretch",
            on_click=go_to,
            args=("Log Repair",),
        )


def render_quick_diagnosis_bar(*, show_presets: bool = True) -> None:
    """Shared floating quick-diagnosis card used on Landing Page and Diagnose view."""
    with st.container(border=True, key="quick_diag_card"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown("**Run instant field diagnosis**")
            st.caption("Search historical inverter faults, root causes, and spare parts")

        q_c1, q_c2, q_c3, q_c4 = st.columns([3.2, 1.3, 1.3, 1.1], vertical_alignment="center")
        with q_c1:
            query_text = st.text_input(
                "Diagnostic query",
                key="diag_query",
                label_visibility="collapsed",
                placeholder="Describe inverter issue, brand, or error code...",
            )
        with q_c2:
            filter_site = st.text_input(
                "Site filter",
                key="diag_site_filter",
                label_visibility="collapsed",
                placeholder="Site (e.g. Kondapur)",
            )
        with q_c3:
            filter_err = st.text_input(
                "Error code",
                key="diag_err_filter",
                label_visibility="collapsed",
                placeholder="Error (e.g. Error 117)",
            )
        with q_c4:
            run_diag_clicked = st.button("Diagnose", key="run_diag_btn", type="primary", icon=":material/search:", width="stretch")

        if show_presets:
            recent_presets = [
                (
                    f"{rec.get('site', 'Site')} · {rec.get('error_code') or rec.get('inverter_brand', 'Repair')}",
                    f"How was {rec.get('error_code') or rec.get('equipment')} at {rec.get('site')} resolved?",
                )
                for rec in all_repairs[:4]
            ]
            if recent_presets:
                with st.container(horizontal=True, vertical_alignment="center"):
                    for idx, (label, preset_q) in enumerate(recent_presets):
                        st.button(
                            label,
                            key=f"preset_{idx}_{label}",
                            on_click=set_preset_and_diagnose_view,
                            args=(preset_q,),
                        )
            else:
                st.caption("No repairs logged yet — submit your first real repair to build live diagnostic memory.")

        if run_diag_clicked:
            if not query_text.strip():
                st.error("Please enter a symptom, site, or error code to diagnose.")
            else:
                with st.spinner("Analyzing historical solar field repairs..."):
                    diag_result = backend.diagnose(query_text, filter_site, filter_err, include_reflect=True)
                st.session_state["last_diagnosis"] = diag_result
                st.session_state["nav_page"] = "Diagnose"
                st.rerun()


def render_recent_cases_cards() -> None:
    """3-column verified field cases grid styled after reference testimonials."""
    st.html(
        """
        <div class="fm-section-hdr">
          <div class="fm-section-eyebrow">• VERIFIED FIELD RESOLUTIONS</div>
          <div class="fm-section-title">What our technicians resolved recently</div>
        </div>
        """
    )
    top_cases = all_repairs[:3]
    if not top_cases:
        with st.container(border=True):
            st.markdown("**No field repairs logged yet**")
            st.caption("Submit your first real repair report to populate live case cards and diagnostic history.")
            st.button(
                "Log first repair",
                key="empty_cases_log_btn",
                type="primary",
                icon=":material/add_circle:",
                on_click=go_to,
                args=("Log Repair",),
            )
        return

    avatar_colors = ["#B91C1C", "#16A34A", "#1D4ED8"]
    case_cols = st.columns(3)
    for idx, (col, rec) in enumerate(zip(case_cols, top_cases)):
        tech = rec.get("technician") or "Field Tech"
        initial = html.escape(tech.strip()[0].upper()) if tech.strip() else "F"
        color = avatar_colors[idx % len(avatar_colors)]
        site_name = html.escape(rec.get("site", "Site"))
        err_code = html.escape(rec.get("error_code") or "General Fault")
        equip = html.escape(rec.get("equipment", "Solar Inverter"))
        raw_res = rec.get("resolution") or rec.get("symptom") or ""
        snippet = html.escape(raw_res[:175] + ("..." if len(raw_res) > 175 else ""))
        sev = (rec.get("severity") or "medium").upper()

        with col:
            with st.container(border=True, height="stretch"):
                st.html(
                    f"""
                    <div style="text-align:center; padding-top:4px;">
                      <div style="width:44px; height:44px; border-radius:999px; background:{color}; color:#fff;
                                  font-weight:800; font-size:18px; display:inline-flex; align-items:center;
                                  justify-content:center; margin-bottom:8px;">{initial}</div>
                      <div style="font-weight:800; font-size:14px; color:#0A2E5C; text-transform:uppercase;">
                        {html.escape(tech)}
                      </div>
                      <div style="font-size:12px; color:#64748B; margin-bottom:4px;">
                        {site_name} · {err_code}
                      </div>
                      <div style="color:#EA580C; font-size:13px; letter-spacing:1px; margin-bottom:8px;">
                        ★★★★★ <span style="color:#475569; font-size:11px; font-weight:700;">{sev}</span>
                      </div>
                      <div style="font-size:12px; font-weight:600; color:#0F172A; margin-bottom:6px;">
                        {equip}
                      </div>
                      <p style="font-size:13px; color:#334155; line-height:1.45; margin:0 0 8px 0;">
                        "{snippet}"
                      </p>
                    </div>
                    """
                )
                st.space("stretch")
                preset_str = f"How was {rec.get('error_code') or rec.get('equipment')} at {rec.get('site')} resolved?"
                st.button(
                    "Inspect fix",
                    key=f"inspect_case_{rec['id']}",
                    icon=":material/arrow_forward:",
                    width="stretch",
                    on_click=set_preset_and_diagnose_view,
                    args=(preset_str,),
                )


def render_service_areas_and_map() -> None:
    """Split coverage list + interactive map section matching bottom-right of reference."""
    if not all_repairs:
        st.info("No geolocated field repairs yet.")
        return

    df = pd.DataFrame(all_repairs)
    site_counts = df.groupby("site").size().to_dict()
    ordered_sites = list(site_counts.keys())
    mid = (len(ordered_sites) + 1) // 2
    col_a_sites = ordered_sites[:mid]
    col_b_sites = ordered_sites[mid:]

    def _site_rows(items: list[str]) -> str:
        rows = []
        for s in items:
            cnt = site_counts.get(s, 0)
            badge = f"{cnt} fix{'es' if cnt != 1 else ''}"
            rows.append(
                f'<div style="display:flex; align-items:center; gap:8px; margin-bottom:9px; font-size:13px;">'
                f'<span style="width:18px; height:18px; border-radius:999px; background:#EA580C; color:#fff; '
                f'font-size:11px; font-weight:800; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;">•</span>'
                f'<span style="font-weight:600; color:#0F172A;">{html.escape(s)}</span>'
                f'<span style="color:#64748B; font-size:12px;">({badge})</span>'
                f"</div>"
            )
        return "".join(rows)

    area_left, area_right = st.columns([1.05, 1.2], vertical_alignment="top")
    with area_left:
        with st.container(border=True, height="stretch"):
            st.html(
                f"""
                <div>
                  <div style="font-size:12px; font-weight:700; letter-spacing:0.08em; color:#EA580C; text-transform:uppercase; margin-bottom:4px;">
                    • SERVICE AREAS
                  </div>
                  <h3 style="font-family:'Barlow Condensed','Inter',sans-serif; font-size:28px; font-weight:800; color:#0A2E5C; margin:0 0 8px 0; text-transform:uppercase;">
                    Serving Hyderabad solar sites &amp; fleet
                  </h3>
                  <p style="font-size:13px; color:#475569; line-height:1.5; margin-bottom:14px;">
                    Field repair intelligence covers residential rooftops and commercial PV installations across Greater Hyderabad.
                  </p>
                  <div style="font-weight:700; font-size:13px; color:#0A2E5C; margin-bottom:10px;">Active coverage zones</div>
                  <div style="display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:6px 14px;">
                    <div>{_site_rows(col_a_sites)}</div>
                    <div>{_site_rows(col_b_sites)}</div>
                  </div>
                </div>
                """
            )

    with area_right:
        with st.container(border=True, height="stretch"):
            st.markdown("**Live solar site map**")
            geo_df = df.dropna(subset=["latitude", "longitude"]).copy()
            if geo_df.empty:
                st.info("No geolocated sites available.")
            else:
                severity_colors = {
                    "low": [37, 99, 235, 200],
                    "medium": [234, 88, 12, 210],
                    "high": [220, 38, 38, 225],
                    "critical": [153, 27, 27, 245],
                }
                geo_df["color"] = geo_df["severity"].map(lambda s: severity_colors.get(s, [234, 88, 12, 215]))
                layer = pdk.Layer(
                    "ScatterplotLayer",
                    data=geo_df,
                    get_position="[longitude, latitude]",
                    get_fill_color="color",
                    get_radius=480,
                    pickable=True,
                )
                view_state = pdk.ViewState(
                    latitude=float(geo_df["latitude"].mean()),
                    longitude=float(geo_df["longitude"].mean()),
                    zoom=11,
                    pitch=15,
                )
                st.pydeck_chart(
                    pdk.Deck(
                        layers=[layer],
                        initial_view_state=view_state,
                        tooltip={"text": "{site}\n{equipment}\n{error_code} ({severity})"},
                    ),
                    height=330,
                    alt="Interactive map of Hyderabad solar installation sites color-coded by incident severity",
                )


def render_footer() -> None:
    st.html(
        f"""
        <div class="fm-footer">
          <div>
            <strong style="color:#FFFFFF; font-size:15px;">FIXMEMORY · SOLAR FIELD AI</strong><br/>
            <span>Persistent field engineering knowledge for inverter diagnostics &amp; maintenance teams.</span>
          </div>
          <div>
            <span>{len(all_repairs)} Repairs Logged · {len(active_sites)} Active Sites · {len(active_techs)} Field Technicians</span>
          </div>
        </div>
        """
    )


# ===========================================================================
# PAGE 1: LANDING PAGE (Home)
# ===========================================================================
current_page = st.session_state["nav_page"]

if current_page == "Home":
    st.html(
        f"""
        <div class="fm-hero">
          <div class="fm-hero-grid">
            <div>
              <h1 class="fm-title">Solar field team's most trusted AI repair memory &amp; diagnostics</h1>
              <p class="fm-lead">
                Instant fault troubleshooting backed by every past inverter repair, spare part replacement,
                and field resolution across your solar fleet.
              </p>
              <div class="fm-checks">
                <div class="fm-check-item"><span class="fm-check-icon">✓</span>24/7 Fault Memory Recall</div>
                <div class="fm-check-item"><span class="fm-check-icon">✓</span>Same-Visit Resolution Steps</div>
                <div class="fm-check-item"><span class="fm-check-icon">✓</span>AI-Verified Root Causes</div>
                <div class="fm-check-item"><span class="fm-check-icon">✓</span>Full Site &amp; Parts History</div>
              </div>
            </div>
            <div class="fm-hero-card">
              <div class="fm-hero-card-title">Field Operations Snapshot</div>
              <div class="fm-hero-card-main">Ready for Dispatch</div>
              <div class="fm-mini-stats">
                <div class="fm-mini-stat">
                  <div class="fm-mini-val">{len(all_repairs)}</div>
                  <div class="fm-mini-lbl">Logged Repairs</div>
                </div>
                <div class="fm-mini-stat">
                  <div class="fm-mini-val">{resolved_count}</div>
                  <div class="fm-mini-lbl">Verified Fixes</div>
                </div>
                <div class="fm-mini-stat">
                  <div class="fm-mini-val">{len(active_sites)}</div>
                  <div class="fm-mini-lbl">Solar Sites</div>
                </div>
                <div class="fm-mini-stat">
                  <div class="fm-mini-val">{len(active_techs)}</div>
                  <div class="fm-mini-lbl">Technicians</div>
                </div>
              </div>
            </div>
          </div>
        </div>
        """
    )

    # Hero action buttons (clean native CTA pair)
    cta1, cta2, cta_spacer = st.columns([1.2, 1.2, 2.6], vertical_alignment="center")
    cta1.button(
        "Start AI diagnosis",
        key="hero_cta_diag",
        type="primary",
        icon=":material/medical_services:",
        width="stretch",
        on_click=go_to,
        args=("Diagnose",),
    )
    cta2.button(
        "Log completed repair",
        key="hero_cta_log",
        type="secondary",
        icon=":material/build:",
        width="stretch",
        on_click=go_to,
        args=("Log Repair",),
    )

    # Floating Quick-Diagnosis Bar
    render_quick_diagnosis_bar(show_presets=True)

    # Inverter Brand Strip
    st.html(
        """
        <div class="fm-brands">
          <span>GROWATT</span>
          <span>SUNGROW</span>
          <span>LUMINOUS</span>
          <span>FRONIUS</span>
          <span>GOODWE</span>
          <span>HUAWEI</span>
        </div>
        """
    )

    # Services Overview (mirrors "Complete HVAC Services" section in reference)
    st.html(
        """
        <div class="fm-section-hdr">
          <div class="fm-section-eyebrow">• SERVICES OVERVIEW</div>
          <div class="fm-section-title">Complete solar field intelligence — diagnose, log &amp; track</div>
        </div>
        """
    )
    svc1, svc2, svc3 = st.columns(3)
    services = [
        (
            svc1,
            ":material/troubleshoot:",
            "Fault diagnostics",
            "Look up error codes like Error 117, ISO Fault, or State 560 and get step-by-step checks and spare part lists.",
            "Open diagnostics",
            "Diagnose",
        ),
        (
            svc2,
            ":material/note_add:",
            "Field note capture",
            "Paste rough technician WhatsApp updates or structured repair logs—automatically parsed and saved for the team.",
            "Log a repair",
            "Log Repair",
        ),
        (
            svc3,
            ":material/map:",
            "Fleet map & analytics",
            "Monitor site incident hotspots, inverter brand reliability, and repair resolution rates across all coverage zones.",
            "Explore fleet map",
            "Fleet Map",
        ),
    ]
    for col, icon_name, title, desc, btn_lbl, target_pg in services:
        with col:
            with st.container(border=True, height="stretch"):
                st.markdown(f"#### {icon_name} {title}")
                st.write(desc)
                st.space("stretch")
                st.button(
                    btn_lbl,
                    key=f"svc_btn_{target_pg}",
                    type="secondary",
                    width="stretch",
                    on_click=go_to,
                    args=(target_pg,),
                )

    # Animated Chat Workflow Band
    st.html(
        """
        <div class="fm-chat-band">
          <div style="font-size:12px; font-weight:700; letter-spacing:0.08em; color:#FDBA74; text-transform:uppercase; margin-bottom:4px;">
            LIVE AI WORKFLOW
          </div>
          <div style="font-family:'Barlow Condensed','Inter',sans-serif; font-size:28px; font-weight:700;">
            INTERACTIVE FIELD DIAGNOSTICS &amp; MEMORY LOOP
          </div>
          <div class="fm-chat-shell">
            <div class="fm-chat-topbar">
              <span>⚡ FIXMEMORY FIELD ASSISTANT</span>
              <span class="fm-typing" aria-label="Live thinking"><span></span><span></span><span></span></span>
            </div>
            <div class="fm-chat-stream">
              <div class="fm-chat-row tech m1">
                <div class="fm-chat-bubble">
                  <span class="fm-chat-tag">01 · Technician Input</span>
                  Inverter tripped mid-shift with zero AC export — checking past team repairs for this fault.
                </div>
                <div class="fm-chat-avatar tech">FT</div>
              </div>
              <div class="fm-chat-row ai m2">
                <div class="fm-chat-avatar ai">AI</div>
                <div class="fm-chat-bubble">
                  <span class="fm-chat-tag">02 · Real-Time Memory Recall</span>
                  Found matching site repair history: inspect DC isolator terminals, relay continuity, and string voltage.
                </div>
              </div>
              <div class="fm-chat-row ai m3">
                <div class="fm-chat-avatar ai">AI</div>
                <div class="fm-chat-bubble">
                  <span class="fm-chat-tag">03 · Actionable Checklist</span>
                  Isolate PV + AC breakers first, test thermal hotspot, replace damaged module, and verify export load.
                </div>
              </div>
              <div class="fm-chat-row tech m4">
                <div class="fm-chat-bubble">
                  <span class="fm-chat-tag">04 · Resolution Retained</span>
                  Fault resolved &amp; verified — logged fix into live team memory for instant recall next time.
                </div>
                <div class="fm-chat-avatar tech">FT</div>
              </div>
            </div>
          </div>
        </div>
        """
    )

    # Recent Verified Field Fixes
    render_recent_cases_cards()

    # Service Areas & Map
    st.space("small")
    render_service_areas_and_map()


# ===========================================================================
# PAGE 2: DIAGNOSE
# ===========================================================================
elif current_page == "Diagnose":
    st.subheader("AI field diagnosis & repair recall", icon=":material/medical_services:")
    st.caption("Ask about any solar inverter error code, symptom, or site to retrieve past repairs and troubleshooting steps.")

    render_quick_diagnosis_bar(show_presets=True)

    if "last_diagnosis" in st.session_state:
        diag = st.session_state["last_diagnosis"]
        with st.container(border=True):
            st.markdown(f"#### Diagnostic plan for: *{diag['query']}*")
            st.markdown(diag["diagnosis_markdown"])

            if diag.get("reflect_summary"):
                with st.expander("Historical pattern summary", icon=":material/psychology:", expanded=False):
                    st.markdown(diag["reflect_summary"])

            recalled = diag.get("recalled_memories", [])
            if recalled:
                st.markdown(f"**Matching past repairs ({len(recalled)})**")
                for idx, mem in enumerate(recalled, start=1):
                    meta = mem.get("metadata") or {}
                    title = f"#{idx} · {meta.get('site', 'Solar site')} · {meta.get('error_code', 'Repair')}"
                    with st.expander(title, expanded=(idx == 1)):
                        st.write(mem["text"])
                        if mem.get("tags"):
                            st.caption("Tags: " + ", ".join(f"`{t}`" for t in mem["tags"]))
    else:
        st.info("Enter a symptom, site, or error code above and click **Diagnose** to search real-time repair memory.")

    render_recent_cases_cards()


# ===========================================================================
# PAGE 3: LOG REPAIR
# ===========================================================================
elif current_page == "Log Repair":
    st.subheader("Log a field repair", icon=":material/build:")
    st.caption("Record a completed repair so future technicians can instantly recall the root cause and fix.")

    entry_mode = st.segmented_control(
        "Entry mode",
        ["Quick note (AI auto-extract)", "Structured repair form"],
        default="Quick note (AI auto-extract)",
        label_visibility="collapsed",
    )

    if entry_mode == "Quick note (AI auto-extract)":
        with st.container(border=True):
            ql_col1, ql_col2 = st.columns(2)
            ql_tech = ql_col1.text_input("Technician name", value="", placeholder="Technician name", key="ql_tech")
            ql_site = ql_col2.text_input("Site name (optional)", placeholder="Site name", key="ql_site")
            raw_notes = st.text_area(
                "Field notes",
                height=140,
                placeholder="Paste real technician notes: site, inverter model/brand, error code, root cause, and parts replaced...",
            )
            if st.button("Save repair report", type="primary", icon=":material/save:"):
                if len(raw_notes.strip()) < 5:
                    st.error("Please enter at least 5 characters of field notes.")
                else:
                    with st.spinner("Extracting repair details and saving..."):
                        res = backend.quick_log(raw_notes, ql_tech, ql_site)
                    saved = res["saved_record"]
                    st.success(f"Repair `{saved['id']}` saved for **{saved['site']}**!", icon=":material/check_circle:")
                    with st.expander("Extracted repair summary", expanded=True):
                        st.write(saved["summary_text"])
    else:
        with st.form("structured_repair_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            site = c1.text_input("Site *", placeholder="Kondapur")
            inverter_brand = c2.selectbox(
                "Inverter brand",
                ["Growatt", "Sungrow", "Luminous", "Fronius", "GoodWe", "Huawei", "SMA", "Delta", "Other"],
            )
            power_kw = c3.number_input("Capacity (kW)", min_value=0.0, max_value=5000.0, value=5.0, step=0.5)

            c4, c5, c6 = st.columns(3)
            equipment = c4.text_input("Equipment model *", placeholder="Inverter model")
            error_code = c5.text_input("Error / fault code", placeholder="Error code")
            technician = c6.text_input("Technician", value="", placeholder="Technician name")

            c7, c8, c9 = st.columns(3)
            severity = c7.selectbox("Severity", ["low", "medium", "high", "critical"], index=2)
            repair_status = c8.selectbox("Status", ["resolved", "monitoring", "escalated"], index=0)
            parts_raw = c9.text_input("Parts replaced (comma-separated)", placeholder="Parts replaced")

            symptom = st.text_area("Observed symptom *", placeholder="Describe observed fault symptom...")
            root_cause = st.text_input("Root cause", placeholder="Identified root cause")
            resolution = st.text_area("Resolution / fix applied *", placeholder="Describe repair steps and verification...")
            notes = st.text_input("Extra notes (optional)")

            submitted = st.form_submit_button("Save repair report", type="primary", icon=":material/save:")
            if submitted:
                if not site.strip() or not equipment.strip() or len(symptom.strip()) < 3 or len(resolution.strip()) < 3:
                    st.error("Site, Equipment, Symptom, and Resolution are required.")
                else:
                    parts_list = [p.strip() for p in parts_raw.split(",") if p.strip()]
                    payload = RepairRecordCreate(
                        site=site.strip(),
                        equipment=equipment.strip(),
                        inverter_brand=inverter_brand,
                        power_kw=power_kw,
                        error_code=error_code.strip(),
                        symptom=symptom.strip(),
                        root_cause=root_cause.strip(),
                        resolution=resolution.strip(),
                        parts_replaced=parts_list,
                        technician=technician.strip() or "Field Tech",
                        severity=severity,  # type: ignore[arg-type]
                        status=repair_status,  # type: ignore[arg-type]
                        notes=notes.strip(),
                    )
                    saved = backend.create_repair(payload)
                    st.success(f"Repair `{saved['id']}` saved for **{saved['site']}**!", icon=":material/check_circle:")


# ===========================================================================
# PAGE 4: FLEET MAP & ANALYTICS
# ===========================================================================
elif current_page == "Fleet Map":
    st.subheader("Solar fleet coverage & incident analytics", icon=":material/analytics:")
    if not all_repairs:
        st.info("No repairs logged yet.")
    else:
        df = pd.DataFrame(all_repairs)

        with st.grid(4, gap="medium"):
            st.metric("Total incidents", len(df), border=True, height="stretch")
            st.metric("Verified resolved", int((df["status"] == "resolved").sum()), border=True, height="stretch")
            st.metric("High / critical", int(df["severity"].isin(["high", "critical"]).sum()), border=True, height="stretch")
            st.metric("Active sites", len(active_sites), border=True, height="stretch")

        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            with st.container(border=True):
                st.markdown("**Incidents by inverter brand**")
                brand_df = df.groupby("inverter_brand", as_index=False).size().rename(columns={"size": "incidents"})
                brand_df = brand_df.sort_values("incidents", ascending=False)
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis"},
                        "dataset": {"source": brand_df},
                        "xAxis": {"type": "category"},
                        "yAxis": {"type": "value", "minInterval": 1},
                        "series": [
                            {
                                "type": "bar",
                                "name": "Incidents",
                                "encode": {"x": "inverter_brand", "y": "incidents"},
                                "itemStyle": {"color": "#EA580C"},
                            }
                        ],
                    },
                    height=280,
                    alt="Bar chart showing solar repair incident counts across inverter brands",
                )

        with chart_col2:
            with st.container(border=True):
                st.markdown("**Incidents by severity**")
                sev_df = df.groupby("severity", as_index=False).size().rename(columns={"size": "incidents"})
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "item"},
                        "dataset": {"source": sev_df},
                        "series": [
                            {
                                "type": "pie",
                                "radius": ["45%", "72%"],
                                "encode": {"itemName": "severity", "value": "incidents"},
                                "label": {"formatter": "{b}: {c} ({d}%)"},
                            }
                        ],
                    },
                    height=280,
                    alt="Donut chart showing solar repair distribution by severity level",
                )

        st.space("small")
        render_service_areas_and_map()


# ===========================================================================
# PAGE 5: FIELD RECORDS
# ===========================================================================
else:
    st.subheader("Field repair records", icon=":material/inventory_2:")
    st.caption("Search, inspect, and manage historical repair records across all solar sites.")

    f_col1, f_col2, f_col3 = st.columns([2.2, 1.2, 1.0], vertical_alignment="bottom")
    search_filter = f_col1.text_input("Search repairs", placeholder="Search error code, site, brand, or spare part...")
    site_filter_list = ["All sites", *active_sites]
    selected_site = f_col2.selectbox("Filter by site", site_filter_list)
    if f_col3.button("Refresh live data", icon=":material/refresh:", width="stretch"):
        st.rerun()

    records = backend.list_repairs(
        site=None if selected_site == "All sites" else selected_site,
        search=search_filter or None,
    )
    if records:
        table_df = pd.DataFrame(records)[
            ["id", "site", "inverter_brand", "error_code", "severity", "status", "technician", "tags", "created_at"]
        ]
        st.dataframe(
            table_df,
            width="stretch",
            hide_index=True,
            column_config={
                "id": st.column_config.TextColumn("ID"),
                "site": st.column_config.TextColumn("Site"),
                "inverter_brand": st.column_config.TextColumn("Brand"),
                "error_code": st.column_config.TextColumn("Error code"),
                "severity": st.column_config.TextColumn("Severity"),
                "status": st.column_config.TextColumn("Status"),
                "technician": st.column_config.TextColumn("Technician"),
                "tags": st.column_config.MultiselectColumn("Tags", color="auto"),
                "created_at": st.column_config.DatetimeColumn("Logged at", format="MMM DD, YYYY HH:mm"),
            },
            alt="Table of logged solar field repair records across sites",
        )

        with st.container(border=True):
            del_c1, del_c2 = st.columns([3, 1], vertical_alignment="bottom")
            delete_id = del_c1.selectbox("Inspect or remove a record", [r["id"] for r in records])
            selected = next(r for r in records if r["id"] == delete_id)
            st.caption(selected["summary_text"])
            if del_c2.button("Delete record", type="secondary", icon=":material/delete:", width="stretch"):
                backend.delete_repair(delete_id)
                st.success(f"Removed `{delete_id}`")
                st.rerun()
    else:
        st.info("No repair records match your filter.")

render_footer()
