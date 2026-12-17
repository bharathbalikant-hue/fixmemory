"""Automated tests for FixMemory store, services, and FastAPI endpoints."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import api as api_module
from app.ai_service import AIService
from app.local_store import LocalRepairStore
from app.memory_service import MemoryService
from app.models import RepairRecordCreate


class FixMemoryTests(unittest.TestCase):
    """Unit and API integration tests using an isolated temporary repair store."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store_path = Path(self.temp_dir.name) / "repairs.json"
        self.store = LocalRepairStore(file_path=self.store_path)

        # Point FastAPI module globals to isolated test store & services
        self.orig_store = api_module.store
        self.orig_mem = api_module.memory_service
        api_module.store = self.store
        api_module.memory_service = MemoryService(store=self.store)
        self.client = TestClient(api_module.app)

    def tearDown(self) -> None:
        api_module.store = self.orig_store
        api_module.memory_service = self.orig_mem
        self.temp_dir.cleanup()

    def test_local_store_crud_and_search(self) -> None:
        self.assertEqual(self.store.list_records(), [])

        first_rec = self.store.add_record(
            RepairRecordCreate(
                site="Kondapur",
                equipment="Growatt 5kW Inverter",
                inverter_brand="Growatt",
                power_kw=5.0,
                error_code="Error 117",
                symptom="Tripped on Error 117 with zero export",
                resolution="Replaced burnt 32A DC isolator switch",
                parts_replaced=["32A DC Isolator"],
                technician="Field Tech",
            )
        )
        self.assertEqual(len(self.store.list_records()), 1)

        matches = self.store.search_records("Growatt Error 117", site="Kondapur", error_code="Error 117")
        self.assertTrue(matches)
        self.assertIn("Error 117", matches[0].text)
        self.assertEqual(matches[0].source, "local_fallback")

        new_rec = self.store.add_record(
            RepairRecordCreate(
                site="Uppal",
                equipment="Huawei 15kW Inverter",
                inverter_brand="Huawei",
                power_kw=15.0,
                error_code="Alarm 2064",
                symptom="Grid frequency out of range",
                resolution="Adjusted grid code frequency band and tightened AC breaker",
            )
        )
        self.assertEqual(new_rec.site, "Uppal")
        self.assertIsNotNone(new_rec.latitude)
        self.assertTrue(self.store.delete_record(new_rec.id))
        self.assertTrue(self.store.delete_record(first_rec.id))
        self.assertFalse(self.store.delete_record("nonexistent-id"))

    def test_fastapi_endpoints_fallback_mode(self) -> None:
        # Force unconfigured keys so tests never depend on external network
        with patch("app.memory_service.get_settings") as mock_mem_cfg, patch(
            "app.ai_service.get_settings"
        ) as mock_ai_cfg, patch("app.api.get_settings") as mock_api_cfg:
            fake_settings = SimpleNamespace(
                hindsight_url="https://api.hindsight.ai",
                hindsight_api_key="YOUR_NEW_API_KEY",
                hindsight_bank_id="solar-field-team",
                hindsight_bank_name="Solar Field Team",
                groq_api_key="YOUR_GROQ_API_KEY",
                groq_model="openai/gpt-oss-120b",
                backend_url="http://127.0.0.1:8000",
                hindsight_configured=False,
                groq_configured=False,
            )
            mock_mem_cfg.return_value = fake_settings
            mock_ai_cfg.return_value = fake_settings
            mock_api_cfg.return_value = fake_settings

            home = self.client.get("/")
            self.assertEqual(home.status_code, 200)
            self.assertIn("FIXMEMORY", home.text)
            self.assertIn("Run instant field diagnosis", home.text)

            health = self.client.get("/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["status"], "ok")
            self.assertEqual(health.json()["total"], 0)

            repairs_empty = self.client.get("/api/repairs")
            self.assertEqual(repairs_empty.status_code, 200)
            self.assertEqual(repairs_empty.json(), [])

            quick_res = self.client.post(
                "/api/repairs/quick-log",
                json={
                    "raw_notes": "At Kondapur Growatt 5kW showed Error 117. Replaced burnt 32A DC isolator switch.",
                    "technician": "Test Tech",
                    "save_immediately": True,
                },
            )
            self.assertEqual(quick_res.status_code, 200)
            q_data = quick_res.json()
            self.assertEqual(q_data["parser_used"], "heuristic")
            self.assertEqual(q_data["parsed"]["site"], "Kondapur")
            self.assertIn("117", q_data["parsed"]["error_code"])
            self.assertIsNotNone(q_data["saved_record"])

            diag_res = self.client.post(
                "/api/diagnose",
                json={"query": "Growatt Error 117 at Kondapur", "include_reflect": True},
            )
            self.assertEqual(diag_res.status_code, 200)
            d_data = diag_res.json()
            self.assertEqual(d_data["memory_backend"], "local_fallback")
            self.assertEqual(d_data["ai_backend"], "extractive_fallback")
            self.assertGreaterEqual(len(d_data["recalled_memories"]), 1)

    def test_mocked_hindsight_and_groq_flow(self) -> None:
        fake_hindsight = SimpleNamespace(
            acreate_bank=AsyncMock(return_value=None),
            aretain=AsyncMock(return_value=SimpleNamespace(success=True)),
            arecall=AsyncMock(
                return_value=SimpleNamespace(
                    results=[
                        SimpleNamespace(
                            id="mem-1",
                            text="Growatt 5kW at Kondapur Error 117 resolved by replacing 32A DC isolator.",
                            scores=SimpleNamespace(final=0.94),
                            tags=["growatt", "error-117"],
                            metadata={"site": "Kondapur", "error_code": "Error 117"},
                            occurred_start="2026-12-01T10:00:00Z",
                            mentioned_at=None,
                        )
                    ]
                )
            ),
            areflect=AsyncMock(return_value=SimpleNamespace(text="Error 117 correlates with DC isolator overheating.")),
            alist_memories=AsyncMock(return_value=SimpleNamespace(items=[])),
            aclose=AsyncMock(return_value=None),
        )
        fake_groq_completion = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "site": "Kondapur",
                                "equipment": "Growatt 5kW Inverter",
                                "inverter_brand": "Growatt",
                                "power_kw": 5.0,
                                "error_code": "Error 117",
                                "symptom": "Tripped on Error 117",
                                "root_cause": "Burnt DC isolator",
                                "resolution": "Replaced DC isolator",
                                "parts_replaced": ["32A DC Isolator"],
                                "technician": "Ramesh",
                                "severity": "high",
                                "status": "resolved",
                                "tags": ["growatt", "error-117"],
                                "notes": "Verified full load",
                            }
                        )
                    )
                )
            ]
        )
        fake_groq_diag = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="### Probable Root Cause\nBurnt 32A DC isolator (Memory 1).")
                )
            ]
        )
        fake_groq = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=AsyncMock(side_effect=[fake_groq_completion, fake_groq_diag])
                )
            ),
            close=AsyncMock(return_value=None),
        )

        with patch.object(MemoryService, "_build_client", return_value=fake_hindsight), patch(
            "app.ai_service._get_groq_client", return_value=(fake_groq, "openai/gpt-oss-120b")
        ):
            quick = self.client.post(
                "/api/repairs/quick-log",
                json={"raw_notes": "Growatt 5kW Kondapur Error 117 fixed", "technician": "Ramesh"},
            )
            self.assertEqual(quick.status_code, 200)
            self.assertEqual(quick.json()["parser_used"], "groq")
            self.assertTrue(quick.json()["saved_record"]["hindsight_synced"])

            diag = self.client.post("/api/diagnose", json={"query": "Growatt Error 117"})
            self.assertEqual(diag.status_code, 200)
            body = diag.json()
            self.assertEqual(body["memory_backend"], "hindsight")
            self.assertEqual(body["ai_backend"], "groq")
            self.assertIn("Probable Root Cause", body["diagnosis_markdown"])
            self.assertIn("DC isolator", body["reflect_summary"])


if __name__ == "__main__":
    unittest.main()
