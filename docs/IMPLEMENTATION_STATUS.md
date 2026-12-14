# Implementation status against the plan

This is a status audit, not a claim that every planned feature is production-complete. Core local-first flows and Docker packaging are implemented. The remaining items below are intentionally explicit so that “implemented” is not confused with “fully validated against real Gmail.”

## Delivered

- **Foundation:** modular Streamlit/Python service layout; settings; local SQLite; Windows start/stop scripts; runtime data outside the source tree; Docker image and Compose stack.
- **Gmail foundation:** separate per-account credentials; OAuth Desktop flow; profile identity verification; label listing; bounded metadata sync; Gmail history cursor with bounded-rescan fallback; account-scoped repositories; OAuth starts in `readonly` scope.
- **Local AI:** Ollama client restricted to local/Docker hosts; Qwen3 1.7B default; no hosted-AI fallback; structured classification and summaries; low-confidence/error fallbacks; manual bounded triage; thread summaries; generated reply suggestions.
- **Cleanup/safety:** read-only candidate search; configured exclusions; sender grouping; estimates labelled as estimates; explicit approval record; dry-run default; global write kill-switch; OAuth action-scope guard; per-account UTC daily action ceiling; idempotency protection; immediate target existence check before Trash/archive; write audit log; permanent-delete methods absent.
- **Reporting/usability:** account-scoped overview; summary/classification display; on-demand digest; run history; CSV/JSON summary export; opt-in notifications; per-account cache clearing.
- **Docker:** `mailpilot` and `ollama` services; persistent named volumes; manual OAuth UI for browser authorization from the host; OAuth client mounted read-only; dashboard published only on host loopback.

## Explicitly not implemented or only partial

1. **Sending email:** not implemented. The send scope is defined for a possible future phase, but no Gmail send executor or UI exists. Do not enable a send scope expecting a send feature.
2. **Real Gmail draft save in the UI:** the approved draft service exists with compose-scope and kill-switch checks, but the current Drafts page only previews its dry-run path. A deliberate real-save control/flow remains to be completed and manually validated.
3. **Apply/remove Gmail labels:** label listing and Gmail adapter methods exist, but approval workflow dispatch and UI for label writes are not wired. Trash/archive are the only live action executor operations.
4. **Run cancellation/Stop:** operations are manual and bounded, but there is no cooperative stop button for a running Gmail sync or AI batch. A currently executing network/model request must finish or time out.
5. **Full report detail:** exports currently provide a compact per-account summary. A richer export covering all planned scanned/analysed/skipped/pending/approved/failed/completed event counts is still needed.
6. **Settings depth:** cache clearing is available, but configurable retention policies, batch-size editing in Settings, and a full troubleshooting page are not implemented. Batch size remains conservatively bounded in configuration; notifications can be switched on/off.
7. **Docker validation:** Docker/Compose are not installed in the coding sandbox. The files were reviewed and ports checked against the supplied list, but an actual image build, `docker compose config`, and Windows OAuth round-trip remain to be validated on the user's Docker Desktop machine.
8. **Real Gmail acceptance/integration:** test files exist, but no pytest, GitHub check, or real Gmail OAuth/API test was run in this task. Two-account isolation, token refresh, and write safeguards still need user-authorized manual acceptance testing.
9. **Cloud deployment:** FastAPI, PostgreSQL, job queue, hosted secret management/encryption, backups/monitoring, OAuth verification/publishing, and multi-tenant controls remain future work as the plan specifies; Docker here is for local execution, not a hosted/cloud mode.

## Verification performed

- Python source syntax parsed successfully (AST parse of all 50 Python files).
- Docker files manually reviewed; port binding checked from Compose source. Docker engine unavailable here, so no container build or live Compose validation was possible.
- Per user instruction, pytest and GitHub checks were not run.
