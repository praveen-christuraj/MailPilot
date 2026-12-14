# Docker setup (Windows / Docker Desktop)

MailPilot runs as the Streamlit dashboard (`mailpilot`) plus an **optional** Ollama service (`ollama`). SQLite and refresh-token fallback files persist in the `mailpilot-data` named volume. If you opt into bundled Ollama, its model files persist in `mailpilot-ollama-models`.

By default, Compose starts only MailPilot and connects to an AI endpoint configured in `.env` (or the host's Ollama at `http://host.docker.internal:11434`). It does not start an Ollama container, download a model, or require a cloud API key. You can instead opt in to the bundled Ollama service with the `bundled-ai` profile. Any OpenAI-compatible, Anthropic, Gemini, or Azure endpoint can also be configured using `AI_PROVIDER`, `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`. See [`AI_PROVIDERS.md`](AI_PROVIDERS.md).

## Port confirmation

Your `docker ps` output shows host ports `5173`, `8000`, `8002`, `8001`, `8080`, `5432`, and `5434` occupied. Compose publishes the dashboard only at **127.0.0.1:8501**, which is not in that list. The optional bundled Ollama listens on **11434 inside the Compose network only** and has no host port mapping. The default setup uses a host or remote AI endpoint without binding another host port.

If something later occupies 8501, edit the host side of `127.0.0.1:8501:8501`, e.g. `127.0.0.1:8502:8501`, and browse to that host port.

## First run

Run in PowerShell from the project directory (the folder containing `docker-compose.yml`):

```powershell
# Docker Desktop must be running.
New-Item -ItemType Directory -Force .\secrets | Out-Null
docker compose up -d --build
docker compose ps
docker compose logs -f mailpilot
```

Open **http://127.0.0.1:8501**. MailPilot does not automatically download or
start an AI model. Choose one of the following options in `.env` before
starting or restarting the `mailpilot` service:

### A. Connect to Ollama already running on this PC (no Docker model download)

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://host.docker.internal:11434
AI_MODEL=qwen3:0.6b
AI_API_KEY=
```

Then run `docker compose up -d --build mailpilot`. If `.env` contains
`http://localhost:11434` or `http://127.0.0.1:11434`, MailPilot automatically
maps it to `host.docker.internal` inside Docker. The model must already be
installed in the host Ollama service. On Windows, check that Ollama is running;
if the host service only listens on loopback and Docker cannot reach it, set
`OLLAMA_HOST=0.0.0.0:11434`, restart Ollama, and restrict access with Windows
Firewall. A `0.0.0.0` bind may expose the API to other devices on your network.

### B. Use the optional Ollama service inside Docker

Set the Compose service URL in `.env` and explicitly enable its profile:

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://ollama:11434
AI_MODEL=qwen3:0.6b
```

```powershell
docker compose --profile bundled-ai up -d --build
docker compose --profile bundled-ai exec ollama ollama pull qwen3:0.6b
```

This one-time `ollama pull` downloads the model into the persistent
`mailpilot-ollama-models` volume. It is never run automatically. The Ollama API
is private to the Compose network, with no host port published.

### C. Connect to a model URL that uses an API key

For OpenAI-compatible APIs, set `AI_PROVIDER=openai_compatible`,
`AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` in `.env`. For example, a local
LM Studio endpoint reachable from Docker might be:

```dotenv
AI_PROVIDER=openai_compatible
AI_BASE_URL=http://host.docker.internal:1234/v1
AI_API_KEY=
AI_MODEL=your-loaded-model-name
```

For hosted endpoints, use the provider's URL and API key. See
[`AI_PROVIDERS.md`](AI_PROVIDERS.md) for supported protocols and provider
examples. Restart MailPilot after changing `.env` with `docker compose up -d
--build mailpilot`.

## Connect Gmail (Docker manual OAuth)

1. Complete the Google Cloud steps in [`OAUTH_SETUP.md`](OAUTH_SETUP.md), enable the Gmail API, and create a **Desktop app** OAuth client.
2. Copy the downloaded JSON to `<project-folder>\secrets\google_oauth_client.json`. This file is read-only-mounted into the app and excluded from Git/image build context. Do not place tokens in it or commit it.
3. Restart the app container so it sees the file:
   ```powershell
   docker compose restart mailpilot
   ```
4. In MailPilot open **Accounts**. Docker mode uses a manual flow because the container cannot launch the host browser:
   - Click **Generate Google sign-in URL**, open the displayed URL in your Windows browser, and approve access.
   - Google redirects to `http://localhost:8765/` and the page may fail to load. This is expected; copy the full URL from the address bar.
   - Paste that URL into MailPilot and click **Complete connection**.
5. The app checks the account identity with Gmail `getProfile` before registering it. Repeat for each account.

The default OAuth scope stays `readonly`. The app database and fallback refresh tokens live in the Docker named volume, not the project folder. Back up carefully before removing volumes.

## Daily use and stop/start

```powershell
docker compose up -d                 # start

docker compose logs -f mailpilot    # follow dashboard logs; Ctrl+C exits log view only

docker compose stop                # stop, preserve containers and volumes

docker compose start               # start again

docker compose down                # remove containers/network, preserve named volumes
```

**Do not run `docker compose down -v`** unless you intentionally want to permanently delete MailPilot's local database, credential fallback files, and (if enabled) the bundled Ollama model volume. The optional Ollama API is internal to Compose; only the browser dashboard is published, on host loopback.

## Troubleshooting

- `bind: address already in use` on 8501: change the host port as described above.
- `Ollama unavailable` with a host endpoint: confirm Ollama is running on the host, that `AI_BASE_URL` resolves to `host.docker.internal:11434`, and that the host firewall/listener permits Docker access. `localhost` inside Docker refers to MailPilot's container; MailPilot remaps it for AI URLs, but explicit `host.docker.internal` is clearer.
- `Ollama unavailable` with the bundled service: confirm `.env` has `AI_BASE_URL=http://ollama:11434`, start with `docker compose --profile bundled-ai up -d`, and inspect `docker compose logs ollama`.
- Model missing: pull it on the same server selected by `AI_BASE_URL` (`ollama pull <model>` on the host, or `docker compose --profile bundled-ai exec ollama ollama pull <model>` for bundled Ollama).
- OAuth client missing: verify the exact path `secrets\google_oauth_client.json`, then restart `mailpilot`.
- Docker OAuth redirects to a browser error page: expected for the manual Desktop flow; paste the full localhost redirect URL.
- Storage: `docker compose down` preserves named volumes. Docker Desktop volume management is used for backup/restore; removing the volumes loses local state.
