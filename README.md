# MailPilot Local ✉️

Local-first Gmail management assistant. The dashboard, database, and application logic run locally; Gmail API requests require internet. The AI layer is **provider-agnostic**: use an Ollama model already running on your PC, optionally run Ollama in Docker, or configure any supported model URL and API key in `.env`. MailPilot never downloads a model automatically. Email content is only sent to the AI provider you explicitly configure.

> Full design: [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) · Plan status/gaps: [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md) · Docker guide: [`docs/DOCKER_SETUP.md`](docs/DOCKER_SETUP.md) · OAuth guide: [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md) · Safety rules: [`docs/SECURITY.md`](docs/SECURITY.md)

## Features

- Multiple Gmail accounts with separate credentials and account-scoped data.
- Read-only Gmail scope by default; bounded inbox sync and message metadata.
- Provider-agnostic AI: host Ollama, optional Docker-bundled Ollama, or any OpenAI-compatible, Anthropic, Gemini, or Azure model configured in `.env` (`AI_PROVIDER`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`).
- A conversational **Ask MailPilot** assistant that interprets plain-language requests, runs the right read-only capability, and explains the result.
- A Gmail-style two-pane inbox, in-app setup manual, illustrated workflow examples, and account-scoped local reply drafts.
- Cleanup recommendations with exclusions, estimates, and per-item review. Scheduled scans are not enabled.
- Writes are behind approval records, dry-run defaults, a kill-switch, idempotency checks, and audit logging. Permanent deletion and automatic sending are not implemented.
- SQLite, run history, CSV/JSON exports, and optional notifications.

## Configure any AI model

Copy `.env.example` to `.env`, then configure **one** model source. No code changes are needed to switch.

**Ollama already running on this PC (native MailPilot):**

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://127.0.0.1:11434
AI_MODEL=qwen3:0.6b
```

**The same host Ollama when MailPilot runs in Docker:**

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://host.docker.internal:11434
AI_MODEL=qwen3:0.6b
```

If your current Docker `.env` still uses `http://localhost:11434`, MailPilot
routes that loopback address to `host.docker.internal` automatically. Docker
Ollama is an optional profile; see [Docker setup](docs/DOCKER_SETUP.md) if you
want to download the model into a Docker volume instead.

**Any OpenAI-compatible endpoint (local or hosted):**

```dotenv
AI_PROVIDER=openai_compatible
AI_BASE_URL=https://api.deepseek.com/v1
AI_API_KEY=your-key
AI_MODEL=deepseek-chat
```

For OpenAI itself, use `AI_PROVIDER=openai`, `AI_BASE_URL=https://api.openai.com/v1`, an OpenAI `AI_API_KEY`, and a model such as `gpt-4o-mini`.

Anthropic (`anthropic`), Gemini (`gemini`), and Azure (`azure`) are also supported. See [`docs/AI_PROVIDERS.md`](docs/AI_PROVIDERS.md) for the full endpoint table and [`docs/FUTURE_ROADMAP.md`](docs/FUTURE_ROADMAP.md) for the improvement plan.

> **Privacy:** any AI service that is not running on this device receives the email text you ask about. Keep inference on-device with a local Ollama or local OpenAI-compatible server.

## Choose how to run

- **Docker:** see [Docker setup](docs/DOCKER_SETUP.md). Dashboard: `http://127.0.0.1:8501`; Ollama can run on your host, be an external URL, or be enabled as an optional Compose service.
- **Native Windows:** see the steps below; uses an installed Python and native Ollama.

## Initial setup — Docker on Windows

Prerequisites: Docker Desktop installed and running, and this project folder available locally. The default Docker setup uses an AI model already running on your PC (no Docker model download) or another endpoint configured in `.env`.

1. From PowerShell, change directory to the folder containing `docker-compose.yml`.
2. For Ollama already running on the host, set `AI_PROVIDER=ollama`, `AI_BASE_URL=http://host.docker.internal:11434`, and `AI_MODEL=qwen3:0.6b` in `.env`. For a compatible API, set `AI_PROVIDER=openai_compatible` plus its `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.
3. Start MailPilot (the bundled Ollama service is not started by default):
   ```powershell
   New-Item -ItemType Directory -Force .\secrets | Out-Null
   docker compose up -d --build
   ```
   If your current `.env` says `http://localhost:11434`, MailPilot maps it to the host from inside Docker. If your host Ollama cannot be reached, check that it is running and listening on an interface reachable from Docker.
4. Browse to **http://127.0.0.1:8501**. Your supplied `docker ps` ports (`5173`, `8000`, `8002`, `8001`, `8080`, `5432`, `5434`) are not used. Only host port `8501` is published.
5. To use Ollama inside Docker instead, set `AI_BASE_URL=http://ollama:11434` in `.env`, run `docker compose --profile bundled-ai up -d --build`, then explicitly download a model with `docker compose --profile bundled-ai exec ollama ollama pull qwen3:0.6b`.
6. To connect Gmail, create a Google Cloud **Desktop app** OAuth client (guide: [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md)), enable the Gmail API, and place its JSON file at `secrets\google_oauth_client.json` in the project folder. Restart with `docker compose restart mailpilot`.
7. In **Accounts**, generate the sign-in URL, open it in your Windows browser, approve, then paste the full redirect URL from the browser address bar back into MailPilot. The localhost redirect error page is expected in this manual Docker flow.
8. Start daily sessions with `docker compose up -d`; stop with `docker compose stop`. Data persists in named Docker volumes. Do **not** use `docker compose down -v` unless you intend to delete the database, fallback credentials, and (if enabled) the bundled model volume.

For details/troubleshooting, see [`docs/DOCKER_SETUP.md`](docs/DOCKER_SETUP.md).

## Initial setup — native Windows

### Prerequisites
- Python 3.11 x64
- Optional local AI: Ollama running at `127.0.0.1:11434` with a model such as `qwen3:0.6b` installed. You can instead configure any supported provider or API endpoint in `.env`.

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
- Email is untrusted input to the configured AI provider; the model cannot access Gmail action tools.
- Remote AI is opt-in: if you configure a hosted or other off-device endpoint, the email text you ask about is sent to that service under its privacy terms.
- Writes are human-approved and kill-switch gated; dry-run is the default.
- Docker dashboard is bound to host loopback (`127.0.0.1`); do not change it to `0.0.0.0` unless you intend network exposure.

## Project layout

`app.py`, `pages/`, and `mailpilot/ui.py` contain the Streamlit workspace and shared theme; `assets/` holds the app icon and in-app illustrations; other `mailpilot/` packages separate core, Gmail, AI (including `ai/providers/` for Ollama, OpenAI-compatible, Anthropic, Gemini, and Azure), the conversational `agent/`, policy, workflows, storage, notifications, and reporting; `config/` contains non-secret defaults; `docs/` contains setup, safety, provider, roadmap, plan, and Docker guides.

## Verification

The test suite passes (`pytest -q`: 20 tests), and Python syntax plus Streamlit smoke renders for Home, Settings, and Getting Started passed. Docker Compose YAML parses, but Docker/Compose and live AI/Gmail services were not available in the coding sandbox, so validate the startup commands and **Settings → Test AI connection** on your machine before enabling Gmail writes.
