# Docker setup (Windows / Docker Desktop)

MailPilot runs as two Compose services: the Streamlit dashboard (`mailpilot`) and local Ollama inference (`ollama`). SQLite and refresh-token fallback files persist in the `mailpilot-data` named volume; Ollama model files persist in `mailpilot-ollama-models`.

The AI provider is configurable. Compose reads `.env` for `AI_PROVIDER`, `AI_BASE_URL`, `AI_MODEL`, `AI_API_KEY`, and `AI_TIMEOUT_SECONDS`, defaulting to the private Ollama service. To use a cloud model instead, set those values in `.env` before `docker compose up`; the `ollama` service can then be stopped to save resources. See [`AI_PROVIDERS.md`](AI_PROVIDERS.md).

## Port confirmation

Your `docker ps` output shows host ports `5173`, `8000`, `8002`, `8001`, `8080`, `5432`, and `5434` occupied. Compose publishes the dashboard only at **127.0.0.1:8501**, which is not in that list. Ollama listens on **11434 inside the Compose network only** and has no host port mapping. This also avoids conflict with a native Windows Ollama installation that may use port 11434, and keeps its API off your LAN.

If something later occupies 8501, edit the host side of `127.0.0.1:8501:8501`, e.g. `127.0.0.1:8502:8501`, and browse to that host port.

## First run

Run in PowerShell from the project directory (the folder containing `docker-compose.yml`):

```powershell
# Docker Desktop must be running.
New-Item -ItemType Directory -Force .\secrets | Out-Null

docker compose up -d --build

# First time only: fetch Qwen3 1.7B into the persistent Ollama volume.
docker compose exec ollama ollama pull qwen3:1.7b

docker compose ps
docker compose logs -f mailpilot
```

Open **http://127.0.0.1:8501**. The first model download may take several minutes. Until it finishes, the dashboard may report Ollama/model unavailable; refresh after the pull completes. Docker Desktop's CPU/memory allocation must be sufficient for Ollama and the 1.7B model.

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

**Do not run `docker compose down -v`** unless you intentionally want to permanently delete MailPilot's local database, credentials fallback files, and Ollama model download. The Ollama API is internal to Compose; only the browser dashboard is published, on host loopback.

## Troubleshooting

- `bind: address already in use` on 8501: change the host port as described above.
- `Ollama unavailable`: run `docker compose ps` and `docker compose logs ollama`; wait for model pull to finish.
- OAuth client missing: verify the exact path `secrets\google_oauth_client.json`, then restart `mailpilot`.
- Docker OAuth redirects to a browser error page: expected for the manual Desktop flow; paste the full localhost redirect URL.
- Storage: `docker compose down` preserves named volumes. Docker Desktop volume management is used for backup/restore; removing the volumes loses local state.
