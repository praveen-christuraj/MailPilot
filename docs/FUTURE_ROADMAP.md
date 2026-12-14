# MailPilot — improvement study and futuristic roadmap

**Prepared:** 14 December 2026
**Scope:** code review of the current MailPilot Local application plus a phased plan for next-generation capabilities.
**Status:** The provider-agnostic AI layer and conversational agent described in the first section are already implemented on this branch.

---

## 1. What the current code does well

| Area | Observation |
|---|---|
| Separation of concerns | UI (`app.py`, `pages/`), Gmail, AI, policy, workflows, storage, notifications, and reporting are in separate packages. |
| Deterministic safety | `policy/safety.py`, `policy/permissions.py`, and `policy/rules.py` decide what is allowed in code, not in prompts. |
| Approval workflow | Per-account, per-target, per-action approvals with idempotency keys, dry-run default, daily cap, and audit logging. |
| Account isolation | Every repository query is account-scoped; OAuth credentials are per account. |
| Data minimisation | Full bodies are fetched on demand and not persisted; only metadata and analysis are stored. |
| Bounded operations | Sync and triage are capped; batches are small and user-started. |
| Untrusted-input stance | Prompts treat email content as data; the model has no Gmail tools. |
| Deployment options | Native Windows scripts plus Docker Compose with a private Ollama network. |

---

## 2. Issues found during this review (and fixed on this branch)

| Issue | Impact | Fix |
|---|---|---|
| AI was hard-wired to Ollama (`ollama_client.py` imported everywhere, localhost-only enforcement). | Could not use any cloud model without code changes. | New provider layer (`mailpilot/ai/providers/`) + `llm.py` facade; all callers use the facade. |
| `triage_workflow.triage_messages()` referenced `progress_callback` without declaring it, and the page passed it as a keyword. | Batch triage raised `TypeError` before analysing anything. | Added the parameter with a safe default and guarded callback invocation. |
| `label_service.add_label()` called `execute_with_retry` without importing it. | Any label write would raise `NameError`. | Import added. |
| `AnalysisRepository.save()` calls stored the literal model name `"local"` in the inbox page. | Model provenance was wrong in reports. | Uses `current_model_name()`. |
| Cloud fallback was described as forbidden by policy. | Contradicted the goal of supporting any provider. | Cloud providers are now first-class and user-configured; docs state the privacy trade-off. |
| No way to describe a multi-part request (“summarise this and draft a reply”). | Users had to click through pages manually. | Agent planner supports up to 3 ordered steps. |
| No in-app way to test the AI connection. | Misconfigured keys/base URLs surfaced only when a workflow failed. | Settings → **Test AI connection**. |

---

## 3. Architecture after this change

```text
pages/  →  mailpilot/agent/  →  mailpilot/workflows/  →  mailpilot/gmail/
                             ↘ mailpilot/ai/llm.py → mailpilot/ai/providers/* → any model
```

- `mailpilot/ai/llm.py` is the only model facade. Providers: `ollama`, `openai`,
  `openai_compatible`, `anthropic`, `gemini`, `azure`.
- `mailpilot/agent/` interprets a request, executes deterministic capabilities,
  and asks the model to explain the results.
- Gmail writes remain behind the existing approval + scope + kill-switch path.

---

## 4. Futuristic functionality plan

### Phase A — Agent hardening (near term, low risk)

| Feature | Description | Value |
|---|---|---|
| Multi-turn memory | Keep a bounded, account-scoped conversation context so follow-ups (“now draft a reply to that one”) resolve without repeating IDs. | Feels like a real assistant. |
| Streaming responses | Stream the interpreter’s answer token-by-token into the chat UI. | Perceived speed; long answers appear immediately. |
| Model routing | Use a cheap/fast model for triage and classification, a stronger model for drafts and explanations. Configure `AI_TRIAGE_MODEL` and `AI_DRAFT_MODEL`. | Cost and latency optimisation. |
| Retry + circuit breaker | Exponential backoff on 429/5xx, cooldown after repeated failures, and a clear degraded mode. | Reliability with flaky cloud APIs. |
| Response cache | Hash `(provider, model, prompt)` and cache structured results for read-only analyses. | Fewer duplicate calls; faster repeat questions. |
| Token/cost telemetry | Record tokens and estimated cost per analysis in `runs`/`app_settings`; show a monthly estimate. | Visibility into cloud spend. |
| Startup config validation | Validate provider, base URL, model, timeout, and key presence at boot with actionable messages. | Faster onboarding, fewer silent failures. |
| Prompt registry + versioning | Store prompt templates in versioned files/DB and record the prompt version with each analysis. | Reproducibility and rollback. |
| Evaluation harness | A small offline dataset of synthetic emails with expected categories; run after prompt changes. | Guard against regressions (not pytest — a dedicated eval command). |

### Phase B — Deeper email intelligence

| Feature | Description |
|---|---|
| Semantic search / RAG | Local embeddings over cached metadata + optionally fetched bodies, with a vector index (SQLite + `sqlite-vec` or a lightweight on-disk index). Ask “find the email where we discussed the Q3 budget”. |
| Attachment awareness | Parse attachment names/types/sizes; summarise PDFs/text attachments on demand; rank cleanup by attachment weight. |
| Meeting & task extraction | Extract proposed meeting times, deadlines, owners, and follow-up dates into structured fields; optional calendar draft. |
| Sender intelligence | Build sender/ domain profiles from cached history (frequency, newsletters, receipts) to improve classification and cleanup ranking. |
| Follow-up prediction | Flag threads where you replied last and the other party has not, or where a promised action is aging. |
| Thread timeline | Visual timeline of a conversation with participants, gaps, and extracted decisions. |
| Explainable suggestions | “Why was this suggested?” panel showing evidence quotes, confidence, and rule hits — already partly present; extend to every recommendation. |
| Auto-filing rules | User-defined rules (“newsletters older than 30 days → label Newsletters”) executed only after approval. |

### Phase C — Proactive, opt-in automation

| Feature | Description |
|---|---|
| Scheduler | Opt-in background sync/triage/digest on a schedule, with a hard opt-in and visible status. |
| Smart notifications | Notify for urgent mail, aging follow-ups, or completed digest — with quiet hours and per-account routing. |
| Safe auto-labeling | Apply labels automatically only for high-confidence, user-whitelisted categories; always logged. |
| Cleanup rehearsals | Scheduled dry-run reports (“this week MailPilot would have trashed 12 promotions”) with no writes. |
| Bounded auto-draft | Prepare drafts for approved senders/templates; never send without a human click. |

### Phase D — Multi-agent and platform

| Feature | Description |
|---|---|
| Multi-agent roles | Triage agent, drafting agent, research agent, and a policy-guardian agent that validates every proposed action. |
| MCP / tool server | Expose MailPilot capabilities over the Model Context Protocol so external agents can use them safely. |
| REST API | FastAPI wrapper around the existing service layer for remote/PWA clients. |
| Progressive web app | Installable dashboard, responsive mobile layout, offline shell. |
| Encryption at rest | Encrypt SQLite (SQLCipher) and the token store for hosted or shared machines. |
| Backup & export | One-click encrypted backup of settings, drafts, approvals, and audit logs. |
| Multi-user / tenancy | If ever hosted, per-user vaults with strict isolation and audit boundaries. |
| Voice input | Speech-to-text for composing requests and replies (on-device where possible). |
| Accessibility audit | WCAG-minded contrast, keyboard navigation, screen-reader labels, reduced-motion support (partly present in the theme). |

---

## 5. Suggested sequencing

1. **Now:** provider-agnostic AI + agent assistant (implemented), plus the reliability quick wins: startup validation, retry/backoff, model routing, and token telemetry.
2. **Next:** multi-turn memory, streaming, response cache, and explainable suggestions.
3. **Then:** semantic search/RAG and attachment intelligence — the biggest leap in “understanding”.
4. **Later:** opt-in scheduler and smart notifications, always keeping writes approval-gated.
5. **Future:** multi-agent roles, MCP/API, PWA, encryption, and tenancy.

### Guiding constraints for every phase

- Email content is untrusted data; the model never receives Gmail credentials or write tools.
- Every Gmail write stays behind approval, scope checks, idempotency, and the kill switch.
- Cloud inference is a conscious user choice; local Ollama remains the default.
- Keep dependencies modest; prefer SQLite and the standard library until a measured need appears.
- New capabilities must degrade gracefully when the model is unavailable.

---

## 6. Quick-win checklist (small, high-value)

- [ ] Startup validation of `.env` AI settings with a clear banner.
- [ ] Retry/backoff + cooldown in every provider.
- [ ] Token/cost accounting per analysis.
- [ ] `AI_TRIAGE_MODEL` / `AI_DRAFT_MODEL` routing.
- [ ] Multi-turn follow-up memory in the assistant.
- [ ] Streaming interpreter output.
- [ ] “Explain this suggestion” panel on classification/cleanup cards.
- [ ] Attachment metadata in cleanup candidates.
- [ ] Configurable retention policy for cached metadata and analysis.
- [ ] Export approvals + audit log as CSV/JSON (beyond the summary export).
