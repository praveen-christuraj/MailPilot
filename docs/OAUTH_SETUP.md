# Google OAuth Setup (Desktop flow)

> Reference: https://developers.google.com/workspace/gmail/api/quickstart/python
> Scopes: https://developers.google.com/workspace/gmail/api/auth/scopes
> Troubleshooting: https://developers.google.com/workspace/gmail/api/troubleshoot-authentication-authorization

## One-time Google Cloud Console setup (5–10 min)

1. Go to https://console.cloud.google.com → create a project (e.g. `MailPilotLocal`).
2. **APIs & Services → Library** → search **Gmail API** → **Enable**.
3. **APIs & Services → OAuth consent screen**:
   - User type: **External** (for personal Gmail) — or Internal for Workspace.
   - App name: `MailPilot Local`. Support email: your email.
   - Scopes: add `https://www.googleapis.com/auth/gmail.readonly` (Phase 1).
   - Test users: add each Gmail account you will connect (required while app is in Testing).
4. **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Desktop app**. Name: `MailPilot Local Desktop`.
5. Download the JSON. Place it at:
   - Windows: `%LOCALAPPDATA%\MailPilotLocal\secrets\google_oauth_client.json`
   - (The app shows this exact path on the Accounts page.)
   - **Never** put this file in the repo. `.gitignore` blocks it.
6. In MailPilot: **Accounts → Connect Gmail account** → browser opens → sign in → Allow.
   - Repeat for the second account (connect one at a time).
   - Identity is verified via Gmail `getProfile` — the email shown comes from Google, not your typing.

## Scope upgrades (later phases only)

- Default is **readonly**. To enable Trash/archive you must set `GMAIL_SCOPE_PHASE=modify` in `.env`, then **reconnect** each account (new consent). Check Google's current scope/verification guidance before upgrading — local-only does not automatically exempt you.
- **Never** request `https://mail.google.com/` (full-mail / permanent delete). The app forbids it in code.

## Troubleshooting

- `OAuth client not found` → file missing/wrong path (see step 5).
- `No refresh token` → you must approve offline access; remove the app at https://myaccount.google.com/permissions and reconnect.
- `Token refresh failed` for one account → reconnect that account only; other accounts are unaffected (separate credentials).
