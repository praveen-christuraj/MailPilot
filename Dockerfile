# MailPilot Local — Docker image (Streamlit dashboard, local-only via compose port binding)
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MAILPILOT_IN_DOCKER=1 \
    MAILPILOT_DATA_DIR=/data \
    OLLAMA_BASE_URL=http://ollama:11434 \
    MAILPILOT_HOST=0.0.0.0 \
    MAILPILOT_PORT=8501 \
    HOME=/home/mailpilot

WORKDIR /app

# System deps for keyring/plyer fallbacks (best-effort; app works without them)
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Runtime data lives in a named volume mounted at /data (DB, secrets, logs, exports)
RUN mkdir -p /data /home/mailpilot && chown -R 1000:1000 /data /app /home/mailpilot
USER 1000:1000

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -sf http://127.0.0.1:8501/_stcore/health || exit 1

# Inside the container we bind 0.0.0.0; localhost-only is enforced by compose (127.0.0.1:8501:8501).
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "8501", "--server.headless", "true"]
