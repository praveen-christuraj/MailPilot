# Implementation status against the plan

This is a status audit, not a claim that every feature is production-complete. The local-first Gmail foundation remains review-oriented, and Gmail write paths still need user-authorized acceptance testing.

## Update — provider-agnostic AI + agent (current branch)

- **Any model, cloud or local:** `mailpilot/ai/providers/` implements Ollama (native API), OpenAI-compatible chat completions (OpenAI, DeepSeek, Groq, Mistral, Together, OpenRouter, LM Studio, vLLM, Ollama `/v1`), Anthropic Messages, Gemini generateContent, and Azure OpenAI. `mailpilot/ai/llm.py` is the single facade used everywhere.
- **Configuration:** `AI_PROVIDER`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_TEMPERATURE`, `AI_MAX_TOKENS`, `AI_JSON_MODE`, `AI_API_STYLE`, `AI_API_VERSION`, `AI_ORG_ID`, `AI_EXTRA_HEADERS`. Legacy Ollama variables still work. In Docker, host-loopback model URLs resolve to `host.docker.internal`.
- **Docker model choice:** host/external AI is the default and does not start an Ollama container or download a model. An optional `bundled-ai` Compose profile enables the Ollama service; a model pull is always explicit.
- **Agent assistant:** `mailpilot/agent/` interprets plain-language requests into a validated, ordered capability plan, runs deterministic read-only capabilities, and asks the model to explain the results. An offline keyword router and a deterministic interpreter keep it working when the model is unavailable.
- **UI:** new **Ask MailPilot** page; Settings shows provider status and a **Test AI connection** button; Home/Review/Automations/Getting started are provider-neutral.
- **Fixes:** batch-triage progress callback bug, missing retry import in label writes, and model-name provenance in analysis records.

## Delivered

- **Foundation:** modular Streamlit/Python service layout; settings; local SQLite; Windows start/stop scripts; runtime data outside the source tree; Docker image and Compose stack.
- **Gmail foundation:** separate per-account credentials; OAuth Desktop flow; profile identity verification; label listing; bounded metadata sync; Gmail history cursor with bounded-rescan fallback; account-scoped repositories; OAuth starts in `readonly` scope.
- **AI:** provider-agnostic model layer (Ollama by default; local, self-hosted, and hosted endpoints supported); structured classification and summaries; low-confidence/error fallbacks; manual bounded triage; thread summaries; generated reply suggestions; request-interpreting assistant.
- **UI/UX:** custom MailPilot application/tab icon; grouped navigation; account picker in the sidebar; polished, responsive light theme with liquid-glass treatment reserved for controls; two-pane Gmail-style inbox; quick links into review, cleanup, drafts, and setup.
- **In-app manual:** readiness checks and illustrated setup flow for native/Docker startup, OAuth client placement, account connection, first inbox sync, safe review, and troubleshooting.
- **Drafts:** account-scoped local reply drafts can be saved, edited, and removed. Saving a copy to Gmail Drafts is available only with explicit review, `compose` scope, approval, and the global actions switch; MailPilot does not send it.
- **Cleanup/safety:** read-only candidate search; configured exclusions; sender grouping; estimates labelled as estimates; explicit approval record; dry-run default; global write kill-switch; OAuth action-scope guard; per-account UTC daily action ceiling; idempotency protection; immediate target existence check before Trash/archive; write audit log; permanent-delete methods absent.
- **Reporting:** account-scoped overview; summary/classification display; on-demand digest; run history; CSV/JSON summary export; opt-in notifications; per-account cache clearing.
- **Docker:** MailPilot with persistent named data, manual OAuth UI for browser authorization from the host, read-only OAuth client mount, and dashboard published only on host loopback. Ollama is an optional Compose profile, not a required service.

## Explicitly not implemented or only partial

1. **Sending email / automatic replies:** not implemented. Reply drafts are suggestions; a person must review and send in Gmail.
2. **Scheduled cleanup or background work:** not implemented. Sync, triage, and cleanup are user-started while the app is open; no background worker or recurring scheduler runs jobs while the user is away.
3. **Apply/remove Gmail labels:** label listing and Gmail adapter methods exist, but approval workflow dispatch and UI for label writes are not wired. Trash/archive are the only live message action executor operations.
4. **Run cancellation/Stop:** operations are manual and bounded, but there is no cooperative stop button for a running Gmail sync or AI batch. A currently executing network/model request must finish or time out.
5. **Full report detail:** exports currently provide a compact per-account summary. A richer export covering all planned scanned/analysed/skipped/pending/approved/failed/completed event counts is still needed.
6. **Settings depth:** configurable retention policies and editing the AI batch size in Settings are not implemented. Batch size remains bounded in configuration; notifications can be switched on/off.
7. **Docker validation:** Docker/Compose are not installed in the coding sandbox, so an actual image build, Compose validation, and Windows OAuth round-trip remain to be validated on the user's Docker Desktop machine.
8. **Real Gmail acceptance/integration:** write paths and OAuth need user-authorized manual acceptance testing. Two-account isolation, token refresh, Gmail Draft creation, and gated Trash/archive still require a connected test account.
9. **Cloud deployment:** FastAPI, PostgreSQL, job queue, hosted secret management/encryption, backups/monitoring, OAuth verification/publishing, and multi-tenant controls remain future work as the plan specifies; Docker here is for local execution, not a hosted/cloud mode.

## Verification performed

- `pytest -q`: 20 tests passed, including Docker loopback URL resolution and host Ollama allowlist tests. Python compile checks and Streamlit renders for Home, Settings, and Getting Started passed.
- The configured `.env` case (`AI_PROVIDER=ollama`, `AI_BASE_URL=http://localhost:11434`) resolves to `http://host.docker.internal:11434` when running in Docker.
- Compose YAML parses; Docker/Compose are not installed in the coding sandbox, so `docker compose config`, image build, and Windows OAuth round-trip could not be exercised here.
- AI provider calls were not exercised against a live model; validate `AI_PROVIDER`/`AI_BASE_URL`/`AI_API_KEY`/`AI_MODEL` with **Settings → Test AI connection**. No real Gmail account or write action was exercised.
