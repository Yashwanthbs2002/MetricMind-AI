# Start the API and the dashboard, each in its own window. Close both windows to stop.

function Wait-ForPage($name, $address) {
    Write-Host "Waiting for the $name..."
    foreach ($attempt in 1..60) {
        try {
            Invoke-WebRequest $address -UseBasicParsing -TimeoutSec 5 | Out-Null
            return
        }
        catch { Start-Sleep -Seconds 1 }
    }
    Write-Host "STOPPED: the $name did not start. Read the error in its window."
    exit 1
}

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

Start-Process $python -ArgumentList "-m uvicorn api.main:app" -WorkingDirectory $PSScriptRoot
Wait-ForPage "API" "http://127.0.0.1:8000/health"

Start-Process $python -ArgumentList "-m streamlit run frontend/app.py" -WorkingDirectory $PSScriptRoot
Wait-ForPage "dashboard" "http://127.0.0.1:8501"

Start-Process "http://localhost:8501"
Write-Host "MetricMind is running at http://localhost:8501"
