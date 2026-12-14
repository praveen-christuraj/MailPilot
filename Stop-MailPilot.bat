@echo off
REM Stop MailPilot dashboard (Streamlit on port 8501). Note: this only stops the dashboard process.
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8501 ^| findstr LISTENING') do taskkill /PID %%a /F
echo MailPilot dashboard stopped.
pause
