# Security & Safety

## Non-negotiable rules (enforced in code, not just prompts)

1. **Human approval** — Label/archive/Trash/draft/send all require an approval record matching account + target + action. AI output alone can never trigger a write.
2. **No permanent deletion** — `messages.delete` is not implemented anywhere. Only Trash (reversible) is supported; empty Trash manually in Gmail.
3. **No full-mail scope** — `https://mail.google.com/` is forbidden in `mailpilot/policy/permissions.py` (asserted at runtime).
4. **Dry-run default** — Write services default to preview-only. Real execution needs a separate explicit confirmation and the global kill-switch (`actions.enabled=false` by default) must be enabled.
5. **Idempotency** — Repeated execution of a succeeded action is blocked.
6. **Account isolation** — Every DB query and Gmail service is scoped to one `account_id`. Approvals for Account A cannot authorise Account B.
7. **Untrusted email content** — Bodies are delimited in prompts; model instructions inside emails are ignored. Model has no Gmail tools.
8. **Provider-agnostic AI, explicit consent for remote services** — Ollama is restricted to the configured local/Compose endpoints, with `host.docker.internal` allowed for Docker-to-host connections. Other hosted or self-hosted URLs are used only when explicitly configured through a supported provider in `.env`; the user is told that email text is sent to that endpoint. API keys are masked in the UI and never written to logs.
9. **Localhost only** — Dashboard binds `127.0.0.1` (start scripts enforce this). No telemetry.
10. **Secrets outside repo** — OAuth client + refresh tokens live in `%LOCALAPPDATA%\MailPilotLocal\secrets\` / Windows Credential Manager. AI API keys live in the git-ignored `.env`. Never in SQLite, logs, or Git history.

## Data handling

- Original Gmail message bodies are fetched on demand and stay in session memory; metadata and analysis are cached. Reply drafts are stored on-device only when the user chooses Save locally and can be deleted from Drafts. Attachments are never auto-downloaded.
- Sizes shown are Gmail `sizeEstimate` sums — **estimates only**. Trash does not immediately free quota; empty Trash manually in Gmail to permanently remove.
- Logs record event/account/message-ID/status only — never bodies, tokens, attachment contents, or AI API keys.
- Model prompts treat email content as untrusted data; the model never receives Gmail credentials, OAuth tokens, or write tools.

## Before committing

- Run: `git status` — no `*.db`, `token*.json`, `google_oauth_client.json`, `.env` should appear.
- `.gitignore` blocks all of the above. If one is staged, unstage it: `git reset HEAD <file>`.
