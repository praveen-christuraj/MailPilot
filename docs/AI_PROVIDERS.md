# MailPilot AI providers

MailPilot is **provider-agnostic**. The same prompts, schemas, workflows, and
safety policy work with a local model, a self-hosted endpoint, or a cloud model.
You choose the provider in `.env`; no code changes are needed to switch.

```text
mailpilot/ai/
├── llm.py                     # facade used by the whole app
├── prompts.py                 # model prompts (provider-neutral)
├── schemas.py                 # Pydantic output contracts
├── extractor.py               # action-item extraction
└── providers/
    ├── base.py                # AIProvider contract + JSON parsing
    ├── ollama.py              # native Ollama API (local)
    ├── openai_compatible.py   # OpenAI chat-completions + Azure
    ├── anthropic.py           # Claude Messages API
    ├── gemini.py              # Gemini generateContent API
    └── factory.py             # AI_PROVIDER → provider instance
```

## Quick start

1. Copy `.env.example` to `.env`.
2. Choose the protocol and endpoint with `AI_PROVIDER`, `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.
3. Restart MailPilot. Open **Settings → AI provider** and press **Test AI connection**.

MailPilot never downloads a model automatically. For Ollama, select the server
that already has the model installed. When using Docker, `localhost` inside the
MailPilot container is not your PC: loopback URLs are mapped to
`host.docker.internal`. The bundled Docker Ollama is optional; enable it only
when you want its model files stored in a Docker volume.

## Provider table

| Provider | `AI_PROVIDER` | `AI_BASE_URL` | `AI_MODEL` example | Notes |
|---|---|---|---|---|
| Ollama on host (native app or Docker app) | `ollama` | Native: `http://127.0.0.1:11434`; Docker: `http://host.docker.internal:11434` | `qwen3:0.6b` | No key. In Docker, `localhost` is automatically mapped to the host alias. |
| Ollama bundled in Docker Compose | `ollama` | `http://ollama:11434` | `qwen3:0.6b` | Optional `bundled-ai` profile; model is pulled only when you explicitly run `ollama pull`. |
| OpenAI | `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `AI_API_KEY` required. |
| DeepSeek | `openai_compatible` | `https://api.deepseek.com/v1` | `deepseek-chat` | Key required. |
| Groq | `openai_compatible` | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` | Fast inference, key required. |
| Mistral | `openai_compatible` | `https://api.mistral.ai/v1` | `mistral-large-latest` | Key required. |
| Together | `openai_compatible` | `https://api.together.xyz/v1` | `meta-llama/Llama-3.3-70B-Instruct-Turbo` | Key required. |
| OpenRouter | `openai_compatible` | `https://openrouter.ai/api/v1` | any router model id | Key required; supports `AI_EXTRA_HEADERS`. |
| Fireworks | `openai_compatible` | `https://api.fireworks.ai/inference/v1` | accounts/fireworks/models/… | Key required. |
| LM Studio | `openai_compatible` | `http://127.0.0.1:1234/v1` | loaded model name | Local, no key. |
| vLLM | `openai_compatible` | `http://localhost:8000/v1` | served model name | Local or self-hosted. |
| llama.cpp server | `openai_compatible` | `http://127.0.0.1:8080/v1` | served model name | Local. |
| Ollama `/v1` | `openai_compatible` | `http://127.0.0.1:11434/v1` | `qwen3:1.7b` | Ollama's OpenAI-compatible endpoint. |
| Anthropic | `anthropic` | `https://api.anthropic.com` | `claude-sonnet-4-20250514` | `AI_API_KEY` required. |
| Gemini | `gemini` | `https://generativelanguage.googleapis.com` | `gemini-2.0-flash` | `AI_API_KEY` required. |
| Azure OpenAI | `azure` | `https://<resource>.openai.azure.com` | your deployment name | `AI_API_KEY` + `AI_API_VERSION`. |

## Choose the model location when using Docker

The default Compose run starts MailPilot only and connects it to the AI endpoint
in `.env`; it does **not** start an Ollama container or download a model.

### Use Ollama already running on your PC

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://host.docker.internal:11434
AI_MODEL=qwen3:0.6b
AI_API_KEY=
```

Then run `docker compose up -d --build`. If your existing `.env` still says
`AI_BASE_URL=http://localhost:11434`, MailPilot rewrites that loopback address
to `host.docker.internal` only when running in Docker. The host Ollama server
must be running and reachable from Docker. If the connection still fails,
configure Ollama to listen on an interface reachable from Docker and limit that
access with your host firewall; exposing `0.0.0.0:11434` can make the API
reachable from other devices on the network.

### Use the optional Ollama container

Set the Compose service URL in `.env`, then explicitly enable the profile:

```dotenv
AI_PROVIDER=ollama
AI_BASE_URL=http://ollama:11434
AI_MODEL=qwen3:0.6b
```

```powershell
docker compose --profile bundled-ai up -d --build
docker compose --profile bundled-ai exec ollama ollama pull qwen3:0.6b
```

The second command downloads the model into the persistent Docker volume. It is
never run automatically. For a cloud or other OpenAI-compatible endpoint, set
`AI_PROVIDER=openai_compatible` (or its provider id), `AI_BASE_URL`,
`AI_API_KEY`, and `AI_MODEL`; Compose will not start the Ollama service.

### Minimal examples

```bash
# Local Ollama
AI_PROVIDER=ollama
AI_BASE_URL=http://127.0.0.1:11434
AI_MODEL=qwen3:1.7b

# OpenAI
AI_PROVIDER=openai
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=sk-...
AI_MODEL=gpt-4o-mini

# DeepSeek
AI_PROVIDER=openai_compatible
AI_BASE_URL=https://api.deepseek.com/v1
AI_API_KEY=sk-...
AI_MODEL=deepseek-chat

# Anthropic
AI_PROVIDER=anthropic
AI_BASE_URL=https://api.anthropic.com
AI_API_KEY=sk-ant-...
AI_MODEL=claude-sonnet-4-20250514

# Gemini
AI_PROVIDER=gemini
AI_BASE_URL=https://generativelanguage.googleapis.com
AI_API_KEY=...
AI_MODEL=gemini-2.0-flash

# Azure OpenAI
AI_PROVIDER=azure
AI_API_STYLE=azure
AI_BASE_URL=https://<resource>.openai.azure.com
AI_API_KEY=...
AI_API_VERSION=2024-06-01
AI_MODEL=my-gpt-4o-deployment
```

## Settings reference

| Variable | Default | Meaning |
|---|---|---|
| `AI_PROVIDER` | `ollama` | Provider id from the table. |
| `AI_BASE_URL` | provider default | Endpoint root. |
| `AI_API_KEY` | — | API key for endpoints that require one. Never logged or shown in full. |
| `AI_MODEL` | provider default | Model or Azure deployment name. |
| `AI_TIMEOUT_SECONDS` | `300` | Per-request timeout. |
| `AI_TEMPERATURE` | `0.1` | Low temperature for deterministic extraction. |
| `AI_MAX_TOKENS` | `1200` | Output cap. |
| `AI_JSON_MODE` | `true` | Ask providers for JSON output where supported. |
| `AI_API_STYLE` | `openai` | `openai` or `azure`. |
| `AI_API_VERSION` | `2024-06-01` | Azure `api-version`. |
| `AI_ORG_ID` | — | OpenAI organization header. |
| `AI_EXTRA_HEADERS` | — | Extra headers, one `Name: Value` per line. |

Legacy `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`, and
`OLLAMA_CONCURRENCY` still work when `AI_PROVIDER=ollama`.

## The agent layer

`mailpilot/agent/` lets the user type a plain-language request. The model only
interprets the request; Python executes a deterministic capability.

```text
user text → planner (model or offline keyword router) → validated plan
          → runner (deterministic capabilities) → interpreter (model) → answer
```

Capabilities: `help`, `sync_inbox`, `find_messages`, `digest`,
`summarize_message`, `classify_message`, `summarize_thread`,
`extract_action_items`, `draft_reply`, `explain_analysis`, `cleanup_scan`,
`propose_cleanup_action`, `unknown`.

- Every capability is read-only except `propose_cleanup_action`, which only
  creates a **pending local approval** — Gmail changes still require the normal
  approval + kill-switch workflow.
- The model never receives Gmail credentials and never calls Gmail directly.
- If the model is offline or returns invalid output, a keyword router keeps
  basic requests working and the interpreter falls back to a deterministic
  summary.

## Privacy note

If you configure a **remote** provider or endpoint, the email text you ask about
is sent there so it can interpret and answer. If you want inference to stay on
your device, use host Ollama or another local OpenAI-compatible server.
MailPilot never sends email content to a provider you did not configure.
