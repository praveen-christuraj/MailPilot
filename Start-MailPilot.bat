@echo off
REM MailPilot Local — Windows start script (local-only, 127.0.0.1)
setlocal
cd /d "%~dp0"

echo [MailPilot] Checking Python...
where python >nul 2>nul || (echo Python not found. Install Python 3.11 x64 from python.org & pause & exit /b 1)

if not exist ".venv\Scripts\python.exe" (
  echo [MailPilot] Creating virtual environment...
  python -m venv .venv
  echo [MailPilot] Installing dependencies (first run only)...
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)

echo [MailPilot] Checking Ollama on localhost...
curl -s http://127.0.0.1:11434/api/tags >nul 2>nul && echo [MailPilot] Ollama is running. || echo [MailPilot] WARNING: Ollama not reachable. Start Ollama, then run: ollama pull qwen3:1.7b

echo [MailPilot] Starting dashboard on http://127.0.0.1:8501 (local only)...
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
pause
