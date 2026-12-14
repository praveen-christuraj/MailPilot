# MailPilot Local — PowerShell start script (local-only, 127.0.0.1)
Set-Location $PSScriptRoot
Write-Host "[MailPilot] Checking Python..."
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Python not found. Install Python 3.11 x64."; pause; exit 1 }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  Write-Host "[MailPilot] Creating venv + installing deps..."
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
$provider = $env:AI_PROVIDER
$baseUrl = $env:AI_BASE_URL
if (Test-Path ".env") {
  foreach ($line in Get-Content ".env") {
    if (-not $env:AI_PROVIDER -and $line -match '^\s*AI_PROVIDER\s*=\s*([^#\s]+)') { $provider = $Matches[1].Trim().Trim([char]34).Trim([char]39) }
    if (-not $env:AI_BASE_URL -and $line -match '^\s*AI_BASE_URL\s*=\s*(.*?)\s*(?:#.*)?$') { $baseUrl = $Matches[1].Trim().Trim([char]34).Trim([char]39) }
  }
}
if (-not $provider) { $provider = "ollama" }
if ($provider -eq "ollama") {
  if (-not $baseUrl) { $baseUrl = "http://127.0.0.1:11434" }
  $tagsUrl = "$($baseUrl.TrimEnd('/'))/api/tags"
  Write-Host "[MailPilot] Checking Ollama at $baseUrl..."
  try { Invoke-RestMethod -Uri $tagsUrl -TimeoutSec 5 | Out-Null; Write-Host "[MailPilot] Ollama running." } catch { Write-Host "[MailPilot] WARNING: Ollama is not reachable at $baseUrl. Check AI_BASE_URL and the configured Ollama server." }
} else {
  Write-Host "[MailPilot] AI provider: $provider (configured in .env). Skipping the Ollama check."
}
Write-Host "[MailPilot] Starting on http://127.0.0.1:8501 (local only)..."
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
