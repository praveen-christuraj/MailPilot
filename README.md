# MailPilot Local ✉️

Local-first Gmail management assistant. The dashboard, database, application logic, and AI inference run locally; Gmail API requests require internet. Email content is **never** sent to a hosted AI service.

> Full design: [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) · Plan status/gaps: [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md) · Docker guide: [`docs/DOCKER_SETUP.md`](docs/DOCKER_SETUP.md) · OAuth guide: [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md) · Safety rules: [`docs/SECURITY.md`](docs/SECURITY.md)

## Features

- Multiple Gmail accounts with separate credentials and account-scoped data.
- Read-only Gmail scope by default; bounded inbox sync and message metadata.
- Local Ollama + Qwen3 1.7B for classification, summaries, and reply suggestions; no cloud fallback.
- A Gmail-style two-pane inbox, in-app setup manual, illustrated workflow examples, and account-scoped local reply drafts.
- Cleanup recommendations with exclusions, estimates, and per-item review. Scheduled scans are not enabled.
- Writes are behind approval records, dry-run defaults, a kill-switch, idempotency checks, and audit logging. Permanent deletion and automatic sending are not implemented.
- SQLite, run history, CSV/JSON exports, and optional notifications.

## Choose how to run

- **Docker (recommended if you asked to run it in Docker):** see [Docker setup](docs/DOCKER_SETUP.md). Dashboard: `http://127.0.0.1:8501`; Ollama is private to the Compose network.
- **Native Windows:** see the steps below; uses an installed Python and native Ollama.

## Initial setup — Docker on Windows

Prerequisites: Docker Desktop installed and running, and this project folder available locally.

1. From PowerShell, change directory to the folder containing `docker-compose.yml`.
2. Start the app and local model service, then pull the model once:
   ```powershell
   New-Item -ItemType Directory -Force .\secrets | Out-Null
   docker compose up -d --build
   docker compose exec ollama ollama pull qwen3:1.7b
   ```
3. Browse to **http://127.0.0.1:8501**. Your supplied `docker ps` ports (`5173`, `8000`, `8002`, `8001`, `8080`, `5432`, `5434`) are not used. Only host port `8501` is published; Ollama's `11434` is internal-only.
4. To connect Gmail, create a Google Cloud **Desktop app** OAuth client (guide: [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md)), enable the Gmail API, and place its JSON file at `secrets\google_oauth_client.json` in the project folder. Restart with `docker compose restart mailpilot`.
5. In **Accounts**, generate the sign-in URL, open it in your Windows browser, approve, then paste the full redirect URL from the browser address bar back into MailPilot. The localhost redirect error page is expected in this manual Docker flow.
6. Start daily sessions with `docker compose up -d`; stop with `docker compose stop`. Data persists in named Docker volumes. Do **not** use `docker compose down -v` unless you intend to delete the database, fallback credentials, and model.

For details/troubleshooting, see [`docs/DOCKER_SETUP.md`](docs/DOCKER_SETUP.md).

## Initial setup — native Windows

### Prerequisites
- Python 3.11 x64
- Ollama installed and running at `127.0.0.1:11434`
- Run `ollama pull qwen3:1.7b` once

### Start
```powershell
git clone <your-repo-url> MailPilotLocal
cd MailPilotLocal
.\Start-MailPilot.ps1
```
Or double-click `Start-MailPilot.bat`. The script creates `.venv`, installs dependencies, and starts the dashboard at **http://127.0.0.1:8501**.

For Gmail, follow [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md) and put the OAuth client JSON at `%LOCALAPPDATA%\MailPilotLocal\secrets\google_oauth_client.json`; native mode opens the browser automatically.

## First tasks

1. Select **Accounts → Connect Gmail account** and verify the account.
2. **Inbox Overview → Fetch recent messages** (bounded; default 25).
3. **Email Review** to open, summarize, classify, or review a thread.
4. **Cleanup Review** to generate and review recommendations. No message is changed without approval and an enabled write configuration.
5. **Reports** for digest, run history, audit log, and exports.

## In-app guide and workspace

When MailPilot opens, the **Getting started** page walks through local setup, Gmail OAuth, first inbox sync, review, drafts, and cleanup. **Automations** shows what is currently manual and which background features are not active. The dashboard includes a custom MailPilot app mark and tab icon; frosted/liquid-glass styling is reserved for navigation and controls so email content stays opaque and legible.

## Safety and scope

- Gmail uses `readonly` scope by default. Scope upgrades require explicit configuration and reconnecting OAuth.
- Full-mail scope is forbidden; permanent delete, empty Trash, and delete-all are unavailable.
- Original Gmail bodies are fetched on demand and not persisted; local reply drafts are stored on-device until the user deletes them.
- Email is untrusted input to local AI; the model cannot access Gmail action tools.
- Writes are human-approved and kill-switch gated; dry-run is the default.
- Docker dashboard is bound to host loopback (`127.0.0.1`); do not change it to `0.0.0.0` unless you intend network exposure.

## Project layout

`app.py`, `pages/`, and `mailpilot/ui.py` contain the Streamlit workspace and shared theme; `assets/` holds the app icon and in-app illustrations; other `mailpilot/` packages separate core, Gmail, AI, policy, workflows, storage, notifications, and reporting; `config/` contains non-secret defaults; `docs/` contains setup, safety, plan, and Docker guides.

## Verification

No pytest suite or GitHub checks were run for this task, as requested. Python syntax and a local Streamlit page-render smoke check were used; Docker engine/Compose is unavailable in the coding sandbox, so image build and `docker compose config` could not be run here. Validate the first-run commands on your Windows machine before enabling Gmail writes.
