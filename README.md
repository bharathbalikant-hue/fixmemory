# FixMemory — Solar Field Team AI Repair Memory

FixMemory is an AI-powered repair memory and diagnostic platform for solar PV field technicians.
It combines **Hindsight** (long-term episodic/semantic memory with `retain`, `recall`, and `reflect`) and **Groq** (fast LLM parsing and diagnostic synthesis) behind a **FastAPI** backend and **Streamlit** field operations dashboard.

## Features

- **Diagnose & Ask Memory**: Query past repairs by symptom, site, or error code (`recall` + `reflect` + Groq diagnostic checklist).
- **AI Quick Note Logging**: Paste raw technician field notes and let Groq parse structured fields (site, inverter brand, capacity, error code, parts replaced, severity) before storing in Hindsight.
- **Structured Repair Form**: Log full solar repair reports with automatic site coordinates and tagging.
- **Site Map & Analytics**: Interactive `pydeck` incident map and `altair` charts by inverter brand, site, severity, and status.
- **Offline / Fallback Mode**: If `.env` still has placeholder API keys, FixMemory stores records locally in `data/repairs.json` and lets you sync them to Hindsight once keys are configured.

## Project Structure

```text
fixmemory/
├── app/
│   ├── __init__.py
│   ├── ai_service.py      # Groq field-note parser & diagnostic synthesizer
│   ├── api.py             # FastAPI REST API
│   ├── config.py          # .env settings & validation
│   ├── local_store.py     # JSON persistence, sample data & local fallback recall
│   ├── memory_service.py  # Hindsight async client integration & sync
│   └── models.py          # Pydantic schemas
├── tests/
│   └── test_app.py        # Unit & FastAPI endpoint tests
├── dashboard.py           # Streamlit technician UI
├── test_memory.py         # Hindsight connectivity smoke test
├── run_app.ps1            # Convenience launcher (API + Dashboard)
├── requirements.txt
└── .env.example
```

## Setup & Configuration

1. Copy `.env.example` to `.env` (already present) and fill in your real API keys:
   ```env
   HINDSIGHT_URL=https://api.hindsight.ai
   HINDSIGHT_API_KEY=your_real_hindsight_key
   GROQ_API_KEY=your_real_groq_key
   ```
2. Verify Hindsight connectivity (once keys are set):
   ```powershell
   .\.venv\Scripts\python.exe test_memory.py
   ```

## Running the Project

### Option 1: Single PowerShell Launcher
```powershell
.\run_app.ps1
```
- FastAPI API Docs: http://127.0.0.1:8000/docs
- Streamlit Dashboard: http://127.0.0.1:8501

### Option 2: Run Manually in Two Terminals
Terminal 1 (FastAPI):
```powershell
.\.venv\Scripts\uvicorn.exe app.api:app --host 127.0.0.1 --port 8000 --reload
```
Terminal 2 (Streamlit):
```powershell
.\.venv\Scripts\streamlit.exe run dashboard.py --server.port 8501
```

## Running Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Deploying to Vercel (FastAPI + Web UI)
- `pyproject.toml` sets `[tool.vercel] entrypoint = "app.api:app"`.
- `requirements.txt` contains the lightweight FastAPI/Hindsight/Groq runtime dependencies for Vercel serverless. (For the optional local Streamlit UI, install `requirements-dashboard.txt`.)
- In Vercel Project Settings → Environment Variables, add `GROQ_API_KEY`, `GROQ_MODEL` (`openai/gpt-oss-120b`), `HINDSIGHT_URL`, and `HINDSIGHT_API_KEY`.

