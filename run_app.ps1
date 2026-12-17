$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "Virtual environment not found at $Python"
    exit 1
}

Write-Host "Starting FixMemory FastAPI backend on http://127.0.0.1:8000 ..."
$ApiProcess = Start-Process -FilePath $Python `
    -ArgumentList "-m", "uvicorn", "app.api:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $Root `
    -PassThru

try {
    Start-Sleep -Seconds 2
    Write-Host "Starting FixMemory Streamlit dashboard on http://127.0.0.1:8501 ..."
    & $Python -m streamlit run (Join-Path $Root "dashboard.py") --server.port 8501
}
finally {
    if ($ApiProcess -and -not $ApiProcess.HasExited) {
        Write-Host "Stopping FastAPI backend..."
        Stop-Process -Id $ApiProcess.Id -Force
    }
}
