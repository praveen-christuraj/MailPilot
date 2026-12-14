@echo off
REM MailPilot Local — Windows start script (local-only, 127.0.0.1)
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

echo [MailPilot] Checking Python...
where python >nul 2>nul || (echo Python not found. Install Python 3.11 x64 from python.org & pause & exit /b 1)

if not exist ".venv\Scripts\python.exe" (
  echo [MailPilot] Creating virtual environment...
  python -m venv .venv
  echo [MailPilot] Installing dependencies (first run only)...
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)

REM Read just the provider settings needed for this optional startup check.
if exist ".env" (
  for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /i "%%~A"=="AI_PROVIDER" if not defined AI_PROVIDER set "AI_PROVIDER=%%~B"
    if /i "%%~A"=="AI_BASE_URL" if not defined AI_BASE_URL set "AI_BASE_URL=%%~B"
  )
)
if not defined AI_PROVIDER set "AI_PROVIDER=ollama"
if /i "!AI_PROVIDER!"=="ollama" (
  if not defined AI_BASE_URL set "AI_BASE_URL=http://127.0.0.1:11434"
  if "!AI_BASE_URL:~-1!"=="/" set "AI_BASE_URL=!AI_BASE_URL:~0,-1!"
  echo [MailPilot] Checking Ollama at !AI_BASE_URL!...
  curl -fsS "!AI_BASE_URL!/api/tags" >nul 2>nul && echo [MailPilot] Ollama is running. || echo [MailPilot] WARNING: Ollama is not reachable. Check AI_BASE_URL and the configured Ollama server.
) else (
  echo [MailPilot] AI provider: !AI_PROVIDER! (configured in .env). Skipping the Ollama check.
)

echo [MailPilot] Starting dashboard on http://127.0.0.1:8501 (local only)...
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
pause
