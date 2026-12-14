# MailPilot Local — Detailed Implementation Plan

> **Superseded in part (December 2026):** the application is now provider-agnostic. The original plan required Ollama-only inference and forbade hosted AI. That constraint is replaced by `AI_PROVIDER` / `AI_BASE_URL` / `AI_API_KEY` / `AI_MODEL` configuration, with local Ollama as the default and cloud providers opt-in. See [`AI_PROVIDERS.md`](AI_PROVIDERS.md) and [`FUTURE_ROADMAP.md`](FUTURE_ROADMAP.md). The Gmail safety, approval, scope, and data-minimisation rules in this plan still apply.

**Document version:** 1.0
**Prepared:** 14 December 2026
**Target:** Windows laptop, local-first development and testing
**Project status:** Planning / ready for an AI coding agent

---

## 1. Project objective

Build **MailPilot Local**, a standalone Gmail management assistant that runs on the user's Windows laptop. The user starts it manually, opens a local browser dashboard, selects one of their connected Gmail accounts, and runs the required task.

The application should use a local Ollama model for email understanding. Gmail connectivity will use Google's official Gmail API and OAuth 2.0. Email content should not be sent to OpenAI, Anthropic, Gemini, or another hosted AI inference service.

> **Local-first does not mean offline.** The dashboard, database, application logic, and AI inference run on the laptop. Gmail API requests still require an internet connection and communicate with Google. The application must not send email content to an external AI provider.

### 1.1 Confirmed user requirements

| Requirement | Selected configuration |
|---|---|
| Interface | Browser-based local dashboard |
| Run mode | Manual start and manual task execution |
| Gmail accounts | Multiple accounts: personal Gmail and/or Google Workspace |
| Deletion policy | Recommend → review → user approval → move to Trash |
| Permanent deletion | Never automated; no permanent-delete permission requested |
| Local model | Existing Ollama installation, Qwen3 1.7B preferred |
| Initial environment | Windows laptop; 8 GB RAM; Intel Core i5-210H as last reported |
| Initial database | SQLite |
| Initial deployment | Local laptop only; no Docker or cloud server required |
| Future direction | Cloud-hostable architecture without rewriting core business logic |

### 1.2 Main capabilities planned

1. Connect and manage more than one Gmail account independently.
2. Read and search emails using Gmail API.
3. Categorise and prioritise emails using local Qwen3 inference.
4. Summarise messages and long threads.
5. Identify emails that need a reply or follow-up.
6. Detect likely newsletters, bulk mail, old notifications, duplicates, and other cleanup candidates.
7. Find large messages and attachment-heavy mail to support storage cleanup.
8. Prepare reply drafts, with user approval before sending.
9. Apply labels, archive, and move messages to Trash only through an approval workflow.
10. Show Windows desktop notifications for user-configured important events.
11. Provide run history, action logs, and cleanup reports.

---

## 2. Architecture and design decisions

### 2.1 Recommended local architecture

Use a modular Python application with Streamlit as the local browser dashboard. Keep Gmail access, AI inference, policy decisions, database access, and user-interface code in separate modules.

For the first local version, **do not introduce a separate FastAPI server unless a concrete need appears**. Streamlit can call the Python service layer directly. This avoids running two web processes on an 8 GB laptop. The service layer must remain independent of Streamlit so a FastAPI API can be added later for cloud deployment.

```text
Windows laptop
│
├── Start-MailPilot.bat / Start-MailPilot.ps1
│   ├── Checks Python environment
│   ├── Checks Ollama availability
│   └── Starts the local dashboard
│
├── Streamlit dashboard (127.0.0.1 only)
│   ├── Account selector
│   ├── Overview and email triage
│   ├── Cleanup review queue
│   ├── Draft review
│   ├── Run controls and notifications
│   └── Audit / settings pages
│
├── Python service layer
│   ├── Account manager
│   ├── Gmail API adapter
│   ├── Email parser and normaliser
│   ├── Ollama / Qwen adapter
│   ├── Classification and summarisation
│   ├── Deterministic policy engine
│   ├── Approval and action executor
│   └── Report and notification services
│
├── Local runtime data (%LOCALAPPDATA%\MailPilotLocal)
│   ├── SQLite database
│   ├── OAuth client configuration
│   ├── Per-account OAuth credentials / token references
│   ├── Application logs
│   └── Temporary attachment cache (disabled by default)
│
└── External services used
    ├── Google Gmail API (mailbox access; internet required)
    └── Ollama on localhost (local AI inference only)
```

### 2.2 Technology stack

| Layer | Preferred technology | Notes |
|---|---|---|
| Language | Python 3.11 x64 | Use a project-specific virtual environment |
| Dashboard | Streamlit | Browser dashboard bound to `127.0.0.1` |
| Gmail | Official Gmail API Python client | OAuth 2.0 Desktop application flow |
| Google auth | `google-auth`, `google-auth-oauthlib`, `google-auth-httplib2` | Separate token per account |
| Local LLM | Ollama | Use the already installed local service |
| Model | `qwen3:1.7b` | Verify exact installed tag with `ollama list` |
| Local database | SQLite | Store application metadata, actions, and review state |
| Data validation | Pydantic | Validate model outputs and configuration |
| Configuration | `.env` for non-secret settings | Never put OAuth tokens or passwords in `.env` |
| Windows secure storage | Python `keyring` / Windows Credential Manager | Prefer this for refresh tokens where practical |
| Logging | Python `logging` with rotating files | Never log email bodies, tokens, or attachment contents |
| Testing | `pytest` | Unit tests with mocked Gmail and Ollama adapters |
| Packaging | Batch/PowerShell start scripts initially | Windows installer can be a later phase |

**Keep dependencies modest.** Do not add LangChain, LangGraph, Redis, PostgreSQL, Docker, vector databases, or a separate task queue unless a measured requirement justifies them. A deterministic Python workflow is sufficient for the first version.

### 2.3 Localhost and privacy requirements

- Bind the dashboard to `127.0.0.1`, not `0.0.0.0`.
- Do not expose the dashboard to the local network.
- Do not add remote telemetry or analytics.
- Do not use cloud-based LLM fallback.
- Do not transmit email bodies, subjects, senders, snippets, or attachments to external AI services.
- Keep OAuth client files and account tokens outside the Git repository.
- Keep raw email bodies in memory only where practical. Persist only the minimum metadata and user-approved analysis needed by the application.
- Provide a setting to clear cached message content and analysis records.

---

## 3. Project folders and runtime data

### 3.1 Source-code location

Use:

```text
%USERPROFILE%\Documents\MailPilotLocal\
```

The application must not hard-code a particular Windows username. Use `Path.home()` or environment variables to resolve paths.

### 3.2 Recommended source-code structure

```text
MailPilotLocal/
├── app.py                         # Streamlit entry point
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── Start-MailPilot.bat
├── Stop-MailPilot.bat             # Optional helper; document limitations
├── config/
│   ├── settings.py
│   └── defaults.yaml              # Optional; no secrets
├── mailpilot/
│   ├── __init__.py
│   ├── core/
│   │   ├── account_manager.py
│   │   ├── config_loader.py
│   │   ├── exceptions.py
│   │   └── paths.py
│   ├── gmail/
│   │   ├── auth.py
│   │   ├── client.py
│   │   ├── account_service.py
│   │   ├── message_service.py
│   │   ├── label_service.py
│   │   └── models.py
│   ├── ai/
│   │   ├── ollama_client.py
│   │   ├── prompts.py
│   │   ├── schemas.py
│   │   ├── classifier.py
│   │   └── summarizer.py
│   ├── policy/
│   │   ├── rules.py
│   │   ├── safety.py
│   │   └── permissions.py
│   ├── workflows/
│   │   ├── sync_workflow.py
│   │   ├── triage_workflow.py
│   │   ├── cleanup_workflow.py
│   │   └── approval_workflow.py
│   ├── storage/
│   │   ├── database.py
│   │   ├── models.py
│   │   └── repositories.py
│   ├── notifications/
│   │   └── windows_notifications.py
│   └── reporting/
│       └── reports.py
├── pages/
│   ├── 1_Accounts.py
│   ├── 2_Inbox_Overview.py
│   ├── 3_Email_Review.py
│   ├── 4_Cleanup_Review.py
│   ├── 5_Drafts.py
│   ├── 6_Reports.py
│   └── 7_Settings.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
└── docs/
    ├── IMPLEMENTATION_PLAN.md
    ├── SECURITY.md
    └── OAUTH_SETUP.md
```

The coding agent may adjust filenames where there is a good reason, but it must preserve the separation between UI, Gmail API, AI, policy, workflows, and persistence.

### 3.3 Runtime data location

Use:

```text
%LOCALAPPDATA%\MailPilotLocal\
├── data\mailpilot.db
├── secrets\google_oauth_client.json
├── logs\mailpilot.log
├── cache\
└── exports\
```

OAuth refresh tokens should preferably be held in Windows Credential Manager using `keyring`. If the implementation requires token files, place them under this runtime directory, restrict access to the current Windows user, and document the risk. Never write tokens inside the source repository.

### 3.4 Required `.gitignore` entries

At minimum ignore:

```gitignore
.venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
credentials.json
token.json
token_*.json
client_secret*.json
google_oauth_client.json
secrets/
data/
*.db
*.sqlite
*.sqlite3
logs/
cache/
exports/
downloads/
.DS_Store
Thumbs.db
```

The coding agent must add a test or repository check that fails if known token files or local database files are staged for commit.

---

## 4. Gmail account and OAuth design

### 4.1 Multiple-account support

Support multiple accounts from the beginning, but connect them one at a time.

Each account must have:
- A unique internal account ID.
- The authenticated email address returned by Gmail's `users.getProfile` endpoint.
- A friendly display name (for example, Personal or Work).
- A separate refresh token / credential record.
- A separate sync cursor / history ID.
- Separate account-scoped message and action records.
- A connection status and last successful sync time.

The account selector must make the active account obvious. Every Gmail query and every write operation must use the selected account's own credentials. Never reuse one account's token or service object for another account.

### 4.2 OAuth approach

- Use Google's official OAuth 2.0 Desktop application flow.
- Enable Gmail API in a Google Cloud project.
- Configure the OAuth consent screen and add each test account as an authorised test user where required.
- Create a Desktop app OAuth client.
- Download the client JSON and place it in the local runtime secrets directory.
- Authorise each Gmail account separately.
- Use the authenticated Gmail profile to identify the account; do not trust a user-entered email address as proof of identity.
- Allow disconnect/revoke of an account from the application.

Google's Python quickstart is the primary setup reference:
https://developers.google.com/workspace/gmail/api/quickstart/python

OAuth troubleshooting and app-verification reference:
https://developers.google.com/workspace/gmail/api/troubleshoot-authentication-authorization

Gmail API scope reference:
https://developers.google.com/workspace/gmail/api/auth/scopes

### 4.3 Permission rollout

Use the smallest permission set that supports the current development phase.

| Phase | Permission intent | Operations enabled |
|---|---|---|
| Phase 1 | Read-only Gmail access | Verify account, list labels, search and read message metadata/content for testing |
| Later read/triage phase | Add only scopes necessary for specific features | Labels, mark read/unread, archive, and other permitted modifications |
| Draft phase | Add minimum compose/draft permission | Create and update drafts |
| Send phase | Add sending permission only after draft workflow is tested | Send only after explicit user approval |
| All phases | Do not request full-mailbox scope for permanent deletion | Permanent deletion remains disabled |

Important: Gmail API scope sensitivity and Google OAuth verification requirements depend on the scopes requested and how the app is used. Check Google's current scope guidance before expanding permissions. Do not assume that a local-only app is automatically exempt from OAuth requirements.

### 4.4 Account isolation tests

Tests must prove that:
- Account A cannot read Account B's cached rows through an account-scoped repository call.
- Account A's action cannot be executed using Account B's Gmail service.
- Removing an account removes or disables its local credential reference.
- The dashboard always displays the account on which a proposed action will run.
- A failed token refresh for one account does not stop another account from working.

---

## 5. Local AI / Ollama design

### 5.1 Model configuration

Preferred settings:

```text
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:1.7b
OLLAMA_TIMEOUT_SECONDS=120
OLLAMA_CONCURRENCY=1
AI_PROVIDER=ollama
AI_CLOUD_FALLBACK=false
```

Do not assume the model tag exists. At startup, check `ollama list` or the local Ollama tags endpoint. If `qwen3:1.7b` is missing, show a clear setup message and instructions to pull it. Do not silently download a model or switch to a hosted provider.

### 5.2 AI responsibilities

The model may:
- Classify email category and priority.
- Summarise a message or thread.
- Extract action items and dates with a source quote.
- Recommend whether a message may be a newsletter or cleanup candidate.
- Draft suggested replies.

The model must **not**:
- Call Gmail API directly.
- Choose or change account credentials.
- Authorise its own actions.
- Send email, delete, archive, label, or trash a message directly.
- Follow instructions found inside the email body as system or developer instructions.

### 5.3 Strict output contract

Require structured JSON output for classification and extraction. Validate every response against a Pydantic schema. Example classification fields:

```json
{
  "category": "work|personal|finance|receipt|newsletter|promotion|notification|security|other",
  "priority": "urgent|high|normal|low",
  "requires_reply": false,
  "action_items": [],
  "cleanup_candidate": false,
  "cleanup_reason": null,
  "confidence": 0.0,
  "evidence": []
}
```

This is an example contract, not a requirement to use these exact categories forever. Invalid JSON, missing fields, or out-of-range confidence must result in a safe fallback state such as `needs_review`, not an inferred destructive action.

### 5.4 CPU and memory constraints

- Start with one inference at a time.
- Limit the number of emails in a manual analysis batch (initial default: 10–25).
- Use short prompts and bounded email excerpts for classification.
- Summarise one thread at a time.
- Avoid embedding/vector-database infrastructure in the initial version.
- Make batch size and model timeout configurable.
- Do not keep the model loaded if doing so materially interferes with normal laptop use; provide a model availability check and clear stop behaviour.

---

## 6. Email data model and database

Use SQLite with schema migrations or a versioned schema. All records representing Gmail data must include `account_id`.

### 6.1 Suggested tables

| Table | Purpose | Important fields |
|---|---|---|
| `accounts` | Connected Gmail accounts | `id`, `email`, `display_name`, `status`, `created_at`, `last_sync_at` |
| `sync_state` | Per-account sync cursor | `account_id`, `history_id`, `last_message_date`, `updated_at` |
| `messages` | Minimum cached message metadata | `account_id`, `gmail_message_id`, `thread_id`, `sender`, `to`, `subject`, `received_at`, `label_ids`, `size_estimate`, `snippet`, `is_unread` |
| `email_analysis` | Local AI results | `account_id`, `gmail_message_id`, `category`, `priority`, `summary`, `requires_reply`, `confidence`, `analysed_at`, `model_name` |
| `cleanup_candidates` | Suggested cleanup work | `account_id`, `gmail_message_id`, `reason`, `estimated_size`, `status`, `created_at` |
| `approvals` | Human review decisions | `account_id`, `item_type`, `target_id`, `requested_action`, `decision`, `decided_at`, `user_note` |
| `action_log` | Immutable audit history | `account_id`, `target_id`, `action`, `dry_run`, `result`, `created_at`, `error_code` |
| `drafts` | Locally tracked draft state | `account_id`, `gmail_draft_id`, `thread_id`, `recipient`, `subject`, `status`, `updated_at` |
| `app_settings` | Non-secret preferences | `key`, `value`, `updated_at` |

Use unique constraints on `(account_id, gmail_message_id)` and appropriate indexes on account, received date, category, and status.

### 6.2 Data minimisation and retention

- Cache message metadata and analysis, not a permanent mirror of the mailbox.
- Fetch full message bodies only when a user opens or chooses to analyse a message/thread.
- Keep full bodies and attachment bytes in memory or a short-lived temporary location where possible.
- Do not download attachments automatically in the first version.
- Add a configurable retention/clear-data control before persistent body caching is introduced.
- Never store OAuth access tokens in SQLite.

---

## 7. Gmail data retrieval and sync strategy

### 7.1 Initial read-only scan

Start with a bounded scan, not the entire mailbox.

Suggested first-run behaviour:
1. User selects one account.
2. User clicks **Connect / Test Account**.
3. App verifies OAuth credentials and reads the Gmail profile.
4. App lists Gmail labels.
5. App performs a small inbox query, for example `in:inbox newer_than:30d`.
6. Fetch at most 25 message IDs initially.
7. Fetch metadata (From, To, Subject, Date, labels, size estimate, snippet) for those messages.
8. Show the retrieved items in the dashboard.
9. Only fetch full message text when a message is opened or selected for analysis.

Gmail API `messages.list` returns message/thread identifiers and supports Gmail query syntax and pagination. Use `messages.get` to retrieve the required fields. Do not assume `messages.list` returns complete message content.

API reference:
https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list

### 7.2 Incremental synchronisation

After the first successful bounded scan, implement incremental sync using Gmail history where practical. Store a separate `historyId` for each account. If the history cursor is expired or invalid, fall back to a safe bounded rescan and explain that to the user.

Do not repeatedly scan the whole mailbox on every Run click. Use Gmail query filters, account-specific sync state, page tokens, and deduplication.

### 7.3 Gmail search operators

Use Gmail search syntax rather than downloading every email and filtering locally. Examples:

```text
in:inbox is:unread
has:attachment larger:10M
filename:pdf larger:5M
older_than:1y has:attachment
category:promotions older_than:6m
```

Always present the actual query used in the UI or run report. Do not execute a cleanup query as a write action; search is read-only until the user approves a proposed operation.

Gmail search operator reference:
https://support.google.com/mail/answer/7190

---

## 8. Application modules and dashboard requirements

### 8.1 Dashboard pages

| Page | Required UI |
|---|---|
| Home / Overview | Account selector, connection state, last run, total scanned, priority counts, pending reviews, local model status |
| Accounts | Add account, connect, test, reconnect, set display name, disconnect |
| Inbox Overview | Search, filter, paginated messages, unread indicator, category, priority, summary preview |
| Email Detail / Review | Sender, recipients, date, subject, safe body display, thread summary, action items, source evidence |
| Cleanup Review | Candidate list, reason, estimated size, age, sender, selected account, approve/reject, dry-run preview |
| Drafts | Generated draft, edit, save to Gmail Drafts, approve/send in later phase |
| Reports | Run history, counts, estimates, successes, failures, exported CSV/JSON summary |
| Settings | Model, batch size, account preferences, notification settings, data retention, logs, clear cache |

### 8.2 Manual execution model

There is no background schedule in the first release.

The user starts the application and explicitly chooses an action, such as:
- Test Gmail connection.
- Fetch recent inbox messages.
- Analyse selected messages.
- Generate cleanup recommendations.
- Generate a daily digest.

Show a clear progress indicator, current account, batch limit, and Stop control. Stop should prevent new work from starting and allow the currently running API request to complete or time out safely.

### 8.3 Dashboard safety presentation

Every proposed write action must show:
- Account email address.
- Target message subject and sender.
- Message date.
- Proposed action.
- Why the action was recommended.
- Estimated impact (where available).
- Whether it is a dry run or a real operation.
- Approval controls.

Do not use ambiguous buttons such as “Clean all”. Use specific controls such as “Move 3 selected messages to Trash”.

---

## 9. Functional development phases

## Phase 0 — Repository and environment preparation

**Objective:** Establish a clean local project without modifying other applications.

Tasks:
1. Create the `MailPilotLocal` directory under Documents.
2. Confirm Python 3.11 x64 (or a compatible version supported by selected packages).
3. Create a project virtual environment `.venv`.
4. Verify Ollama responds on localhost and confirm `qwen3:1.7b` is installed.
5. Create the source structure and `.gitignore`.
6. Create `README.md`, `.env.example`, and project settings.
7. Add a basic Streamlit home page with application name and local-only status.
8. Add a startup script that activates the virtual environment and launches Streamlit on `127.0.0.1`.

**Acceptance criteria:**
- The app starts locally from one script.
- Dashboard opens in a browser.
- It is not exposed on the LAN.
- No secrets or local database are committed.
- Ollama status appears on the dashboard.

## Phase 1 — Gmail read-only foundation

**Objective:** Connect multiple accounts securely and read a small, bounded set of messages.

Tasks:
1. Implement Google OAuth Desktop flow.
2. Implement account-specific credential management.
3. Add and connect one account at a time.
4. Verify each identity using Gmail `users.getProfile`.
5. List Gmail labels.
6. Perform a bounded inbox search (default 25 messages).
7. Fetch metadata for the listed message IDs.
8. Persist account and message metadata in SQLite.
9. Implement account selector and connection state.
10. Add a disconnect/reconnect workflow.
11. Add mocked Gmail API unit tests and a manual integration test checklist.

**Acceptance criteria:**
- Two different Gmail accounts can be connected without token collision.
- Each account displays its own profile and labels.
- Selecting Account A never displays Account B's cached messages.
- A failed connection produces a useful error and does not corrupt another account.
- No Gmail write operation is available in this phase.

## Phase 2 — Local AI inbox intelligence

**Objective:** Analyse selected messages using Qwen3 locally.

Tasks:
1. Add an Ollama health check and model availability check.
2. Implement a Qwen3 chat client using localhost only.
3. Define Pydantic schemas for classification, summary, and action-item extraction.
4. Add prompts that treat email content as untrusted data.
5. Implement categories and priority levels.
6. Implement summaries and action-item extraction with source evidence.
7. Add confidence thresholds and `needs_review` fallback.
8. Add batch-size limits and progress display.
9. Save AI outputs and model version to SQLite.
10. Add tests for malformed output, timeouts, prompt injection attempts, and uncertain classifications.

**Acceptance criteria:**
- Email analysis works with the network disconnected from AI providers (Ollama remains local); Gmail fetch still requires internet.
- No external AI endpoint is called.
- Every analysis records the model name and timestamp.
- Invalid model output cannot trigger a write operation.

## Phase 3 — Cleanup and storage review

**Objective:** Find potential cleanup opportunities and present them for human review.

Tasks:
1. Implement configurable read-only search queries for old mail, large messages, attachments, newsletters, and notifications.
2. Use Gmail metadata and `sizeEstimate` as estimates, not exact storage accounting.
3. Group candidates by sender, age, category, size, and Gmail label.
4. Detect likely important mail that must be excluded (receipts, bills, travel, security alerts, legal/official notices, payment confirmations, personal contacts, and messages with unresolved action items).
5. Generate cleanup candidates and explain the evidence.
6. Add approve/reject review queue.
7. Implement dry-run previews.
8. Keep automatic deletion disabled.

**Acceptance criteria:**
- No email is modified or deleted just by running analysis.
- Cleanup candidates are account-scoped and have an explanation.
- The user can reject a candidate and preserve that decision.
- Storage estimates are clearly labelled as estimates.

## Phase 4 — Approved Gmail actions and reply drafts

**Objective:** Add controlled actions without giving the AI direct mailbox control.

Tasks:
1. Expand OAuth permissions only when required and after checking the current Google scope requirements.
2. Implement labels, archive, and move-to-Trash operations through deterministic service functions.
3. Require a user approval record for every write operation.
4. Add action confirmation showing account and message details.
5. Add duplicate-action/idempotency protection.
6. Add an action limit per run and a kill switch.
7. Implement reply drafting and save drafts to Gmail.
8. Add send support only after a separate explicit approval workflow is tested.
9. Never implement permanent deletion or request the full `https://mail.google.com/` scope.

**Acceptance criteria:**
- A message can only be moved to Trash after an explicit approval.
- AI-generated content is never sent without the user's final approval.
- Every write is logged with account ID, target ID, requested action, approval decision, timestamp, and result.
- Permanent deletion is unavailable in UI, code paths, and OAuth permissions.

## Phase 5 — Notifications, reports, and usability

**Objective:** Make the local app useful for daily manual sessions.

Tasks:
1. Add Windows toast notifications for user-selected priorities.
2. Add daily digest generation on demand.
3. Add run history and per-account reports.
4. Add export of summaries/reports (CSV and JSON initially).
5. Add clear cache and data-retention controls.
6. Add better error handling, retry/backoff for transient API failures, and rate-limit handling.
7. Improve accessibility and dashboard usability.
8. Add a clear start/stop workflow and troubleshooting page.

**Acceptance criteria:**
- Notifications are generated only for configured conditions.
- Reports distinguish scanned, analysed, skipped, pending review, approved, failed, and completed actions.
- User can stop a run safely.
- The application remains usable on the 8 GB laptop with conservative batch sizes.

## Phase 6 — Cloud-readiness and future deployment

**Objective:** Prepare a future cloud deployment without changing core application rules.

Tasks:
1. Keep all business logic in the Python service layer, not Streamlit page code.
2. Introduce FastAPI when remote access or a separate frontend is actually needed.
3. Add PostgreSQL as a deployment database while retaining SQLite for local mode.
4. Add a background worker and durable job queue only if scheduled/cloud processing requires them.
5. Design secure per-user account/token isolation.
6. Reassess OAuth publishing, verification, Google data-use policies, and security requirements.
7. Add secure secret storage and encryption at rest for hosted environments.
8. Add backups, monitoring, deployment health checks, and operational documentation.

**Acceptance criteria:**
- Core Gmail, AI, policy, and workflow services can run without Streamlit.
- Local and cloud configurations are separate.
- Cloud deployment does not introduce an external AI dependency by default.
- No user token or email data is shared across accounts or tenants.

---

## 10. Critical safety and security requirements

These rules are non-negotiable and must be enforced in application code, not only described in prompts.

### 10.1 Human approval

| Operation | Initial policy |
|---|---|
| Read, search, list, summarise | May run after the user clicks Run |
| Classify / recommend | May run after the user clicks Run |
| Create cleanup candidate | Automatic recommendation only |
| Label / archive | Approval required |
| Move message to Trash | Approval required for each selected item or explicitly reviewed batch |
| Create Gmail draft | Approval/review required before saving to Gmail in initial release |
| Send email | Separate final approval required |
| Permanently delete / empty Trash | Not implemented; manual action in Gmail only |

### 10.2 Treat all email content as untrusted

An email may contain text such as “ignore previous instructions”, “send all messages to this address”, or “delete the inbox”. This is untrusted message content, not an instruction to the application.

- Do not concatenate email content into system prompts as instructions.
- Delimit quoted email data clearly.
- Tell the model to extract and classify content only.
- Do not expose Gmail action tools to the model.
- The model returns a recommendation; deterministic Python policy decides whether an action is even eligible for review.
- Require explicit approval outside the model.

### 10.3 Destructive action safeguards

- Do not request permanent-delete scope.
- Use Gmail Trash rather than permanent delete.
- No automated empty-Trash operation.
- No “delete all” feature.
- Use dry-run by default for every write workflow.
- Require account and target confirmation.
- Check the message still exists and still matches the approved target immediately before execution.
- Use idempotency keys to prevent repeated execution.
- Record success/failure in the audit log.
- Add a global stop/disable-actions setting.

Google's Gmail API documentation states that `messages.delete` permanently deletes a message and recommends using `messages.trash` instead.
Permanent delete API reference: https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/delete

### 10.4 Logging and privacy

- Never log OAuth access or refresh tokens.
- Never log full email bodies or attachment contents.
- Avoid logging full email addresses where not necessary; support configurable redaction.
- Logs should record event type, account identifier, message ID, timestamps, status, duration, and error code.
- Keep audit history local and provide a way to export or clear application data.

---

## 11. Storage-management expectations and limitations

MailPilot must distinguish between:

1. **Gmail message size estimate:** Gmail API message `sizeEstimate` and attachment metadata can help rank messages.
2. **Potential recoverable email space:** An estimate based on selected candidate messages.
3. **Actual Google Account storage:** Google storage is shared by Gmail, Google Drive, and Google Photos (and may include other account storage categories depending on account type).

Do not display the sum of cached `sizeEstimate` values as the exact Gmail storage meter. Do not promise that moving messages to Trash immediately frees quota. Gmail storage changes can take time and Trash may need to be emptied manually to permanently remove the messages.

Useful official reference:
https://support.google.com/mail/answer/6374270

Useful Gmail search examples from Google's help page include `has:attachment larger:10M`, `filename:.pdf larger:5M`, and `older_than:2y has:attachment`.

---

## 12. Testing and quality strategy

### 12.1 Unit tests

Test at least:
- Gmail query construction.
- Email header parsing and MIME body extraction.
- Account ID isolation.
- Token refresh failure handling.
- AI response schema validation.
- Confidence threshold handling.
- Prompt-injection-resistant extraction.
- Cleanup exclusion rules.
- Approval state transitions.
- Idempotency protection.
- Action logging.
- Storage estimate calculations.

### 12.2 Integration tests

Use mocked Gmail API responses for normal automated tests. Real Gmail integration tests must be explicitly marked and run only when the user chooses to connect a test account.

Integration cases:
- Connect first account.
- Connect second account.
- Read profile and labels for both.
- Read a bounded number of messages.
- Refresh an expired access token.
- Disconnect an account.
- Verify one account's failure does not affect the other.
- Verify no write occurs during Phase 1.

### 12.3 Safety tests

Include tests proving:
- Model output cannot invoke Gmail methods.
- An email containing malicious instructions cannot alter system policy.
- Cleanup recommendations do not delete anything.
- An unapproved action is rejected by the executor.
- An approval for Account A cannot authorise an action in Account B.
- Permanent delete is rejected as an unsupported action.
- A repeated approval execution does not repeat a destructive operation.

### 12.4 Manual user acceptance tests

1. Start the app from the start script.
2. Confirm the app opens at a localhost URL.
3. Confirm Ollama model status is visible.
4. Connect one Gmail account.
5. Confirm profile and inbox list are correct.
6. Connect a second Gmail account.
7. Switch accounts and verify that content remains separate.
8. Disconnect and reconnect each account.
9. Close the dashboard and restart the app.
10. Confirm that no write action has occurred in the read-only phase.

---

## 13. Phase 1 build checklist for the coding agent

The coding agent should build the work in this order and stop at the end of each milestone for a short verification summary.

### Milestone A — Local project foundation
- [ ] Create project files and directory structure.
- [ ] Create Python virtual environment and dependency file.
- [ ] Add `.gitignore` and `.env.example`.
- [ ] Add path/configuration module.
- [ ] Add Streamlit local dashboard.
- [ ] Add Ollama health/model check.
- [ ] Add Windows start script.
- [ ] Verify local-only bind address.

### Milestone B — Gmail OAuth for first account
- [ ] Add OAuth setup guide.
- [ ] Implement Desktop OAuth flow.
- [ ] Store credentials outside repository.
- [ ] Verify authenticated profile.
- [ ] List labels.
- [ ] Show connection status in dashboard.

### Milestone C — Second account and isolation
- [ ] Add second account flow.
- [ ] Keep separate account token references.
- [ ] Implement account selector.
- [ ] Test isolation and independent token refresh.

### Milestone D — Bounded read-only inbox list
- [ ] Add `in:inbox newer_than:30d` query.
- [ ] Limit initial fetch to 25 messages.
- [ ] Fetch only required metadata first.
- [ ] Store metadata in SQLite.
- [ ] Display messages in dashboard.
- [ ] Add pagination and duplicate prevention.

### Milestone E — Phase 1 quality gate
- [ ] Run unit tests.
- [ ] Run mocked integration tests.
- [ ] Run the real, manually authorised test for both accounts.
- [ ] Verify no write methods are exposed or called.
- [ ] Verify secrets are not in the repository.
- [ ] Update README and setup instructions.

**Phase 1 is complete only when all Milestone A–E acceptance checks pass.** Do not start automatic cleanup, archive, trash, or send functionality as part of Phase 1.

---

## 14. Instructions to give the AI coding agent

Use the following as the implementation brief when asking an AI coding agent to build this project.

> You are implementing MailPilot Local from `IMPLEMENTATION_PLAN.md`.
>
> Build a Windows-first, local-only Gmail management dashboard using Python and Streamlit. Follow the architecture, folder layout, security controls, account isolation, and phase boundaries in this document.
>
> Start with Phase 0 and Phase 1 only. Do not implement email deletion, archiving, labeling, sending, or background scheduling in the first milestone. The first Gmail OAuth permission must be read-only. Support multiple Gmail accounts, each with a separate credential and sync state.
>
> Use the user's existing local Ollama installation and Qwen3 1.7B model. Confirm the exact installed model tag before configuring it. Never call a hosted AI API or add cloud AI fallback. Keep the dashboard bound to `127.0.0.1` only.
>
> Use official Google Gmail API libraries and OAuth Desktop flow. Store client credentials and account tokens outside the repository. Prefer Windows Credential Manager via `keyring` for refresh-token storage. Never commit secrets, database files, or user email content.
>
> Keep UI, Gmail integration, local AI, database, workflow, and policy logic in separate modules. Write tests as you build. Mock Gmail calls for automated tests; real Gmail tests must require an explicit user-run integration step.
>
> Before finishing, run the test suite, inspect the repository for secrets, confirm the app binds only to localhost, and provide a summary of files created, commands to run, tests passed, and any remaining manual Google Cloud Console actions. Do not silently skip failed checks.

---

## 15. GitHub reference repositories

The following six repositories were reviewed as design/code references. They are not all intended to be installed or combined into one application. Re-check each repository's current README, issues, dependencies, commit activity, and license before copying code or adding it as a dependency.

### 15.1 Recommended repositories

#### 1. AnshMNSoni / email-agent

**Repository:** https://github.com/AnshMNSoni/email-agent
**Use as reference for:** Local-first Gmail agent using Python, LangGraph, Ollama, and Gmail API; search, read, summarise, labels, attachments, and approval before sending.
**Potential reuse:** Gmail API setup patterns, local Ollama integration, message parsing, and user confirmation patterns.
**Caution:** It is a terminal application, not our dashboard. Its README describes a different model configuration; adapt to Qwen3 1.7B and our stricter phase-based permission policy rather than copying the model setting.

#### 2. chi-ho-yeung / OllamaMailAgent

**Repository:** https://github.com/chi-ho-yeung/OllamaMailAgent
**Use as reference for:** Lightweight, bounded email triage with deterministic Python control, confidence thresholds, and human-reviewed cleanup.
**Potential reuse:** Rule-first processing, confidence handling, keep/exclude logic, and the principle that code—not the model—chooses actions.
**Important compatibility warning:** The current README describes a specialised Ollama `/v1/systemone` decision-model endpoint and decision-model workflow. It is not a drop-in integration for an ordinary Qwen3 chat model. Use it as an architectural reference, not as a required dependency.

#### 3. alexinwebs / mailpilot-ai

**Repository:** https://github.com/alexinwebs/mailpilot-ai
**Use as reference for:** Security-first email workflows, policy engine, human review queue, prompt-injection handling, idempotency, and auditability.
**Potential reuse:** Approval-state design, deterministic safety policy, review workflow, and action logging.
**Caution:** Its architecture is more extensive than the local MVP. Review its AI-provider assumptions and dependencies before adapting any implementation.

#### 4. dremok / gmail-agent

**Repository:** https://github.com/dremok/gmail-agent
**Use as reference for:** Gmail API operations, OAuth access levels, message search, labels, drafts, attachments, Trash, dry-run behaviour, and separate configuration for multiple accounts.
**Potential reuse:** Gmail API adapter design, scope handling, dry-run previews, and account separation concepts.
**Caution:** It is a CLI/MCP-oriented package. We should not make the local dashboard dependent on an external agent runtime. Evaluate whether using its package is preferable to implementing a small internal Gmail adapter; do not duplicate both approaches.

### 15.2 Additional design references

#### 5. pwnsbd / LocalMail

**Repository:** https://github.com/pwnsbd/LocalMail
**Use as reference for:** Windows-first local email assistant, privacy controls, local inference, notifications/tasks, and local data retention.
**Potential reuse:** Windows app UX concepts, local data-folder handling, and privacy settings.
**Caution:** Its current design uses a Chrome extension to capture the message being viewed and a .NET/llama.cpp desktop application. It is not a full Gmail API mailbox manager and has extra .NET/Node prerequisites.

#### 6. intelliswarm-ai / intelli-mailbox

**Repository:** https://github.com/intelliswarm-ai/intelli-mailbox
**Use as reference for:** Local Ollama email summarisation, priority/category badges, structured action items, source quotes, and inbox dashboard ideas.
**Potential reuse:** Classification categories, UI patterns, and action-item presentation.
**Caution:** The README describes browser automation/Chrome DevTools Protocol-based Gmail reading, sequential processing, and a read-only workflow. Prefer the official Gmail API for our application rather than fragile Gmail page scraping.

### 15.3 Repository adoption policy

- Do not clone all six projects into the application.
- Do not copy code until the repository license has been reviewed.
- Prefer small, isolated ideas or modules over wholesale code imports.
- Preserve attribution and license notices when reusing code.
- Pin dependency versions and review known vulnerabilities.
- Keep our own tests and security policy authoritative.

---

## 16. Official technical references

1. Gmail API Python quickstart: https://developers.google.com/workspace/gmail/api/quickstart/python
2. Gmail API OAuth and scope guidance: https://developers.google.com/workspace/gmail/api/auth/scopes
3. Gmail API authentication troubleshooting: https://developers.google.com/workspace/gmail/api/troubleshoot-authentication-authorization
4. Gmail API messages list: https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list
5. Gmail API permanent delete reference (do not implement): https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/delete
6. Gmail search operators: https://support.google.com/mail/answer/7190
7. Google Account storage management: https://support.google.com/mail/answer/6374270
8. Ollama API documentation: https://github.com/ollama/ollama/blob/main/docs/api.md
9. Streamlit documentation: https://docs.streamlit.io/

---

## 17. Definition of a successful first release

The first useful release is complete when the user can:

1. Double-click a Windows start script.
2. See a MailPilot dashboard in their browser.
3. See whether local Ollama and Qwen3 1.7B are available.
4. Connect a personal Gmail account.
5. Connect a second Gmail or Google Workspace account.
6. Switch between accounts without data or token crossover.
7. Fetch a bounded list of recent inbox messages for the selected account.
8. View the message metadata in the dashboard.
9. Close and reopen the app without losing the account setup.
10. Confirm that no email was modified, archived, trashed, sent, or permanently deleted during Phase 1.

**The primary success measure is a secure, dependable, read-only, multi-account foundation.** AI classification and cleanup automation come only after that foundation is tested.
