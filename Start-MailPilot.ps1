# MailPilot Local — PowerShell start script (local-only, 127.0.0.1)
Set-Location $PSScriptRoot
Write-Host "[MailPilot] Checking Python..."
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Python not found. Install Python 3.11 x64."; pause; exit 1 }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  Write-Host "[MailPilot] Creating venv + installing deps..."
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
$provider = if ($env:AI_PROVIDER) { $env:AI_PROVIDER } else { "ollama" }
if ($provider -eq "ollama") {
  Write-Host "[MailPilot] Checking local Ollama..."
  try { Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 5 | Out-Null; Write-Host "[MailPilot] Ollama running." } catch { Write-Host "[MailPilot] WARNING: Ollama not reachable. Run: ollama pull qwen3:1.7b" }
} else {
  Write-Host "[MailPilot] AI provider: $provider (configured in .env). Skipping local Ollama check."
}
Write-Host "[MailPilot] Starting on http://127.0.0.1:8501 (local only)..."
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
