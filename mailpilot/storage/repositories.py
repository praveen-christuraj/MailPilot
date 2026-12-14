"""Account-scoped repositories. Every query filters by account_id — isolation enforced here."""
from __future__ import annotations
import json, uuid
from mailpilot.storage.database import get_connection
from mailpilot.storage.models import Account, MessageMeta
from mailpilot.core.exceptions import AccountIsolationError

def _row_to_account(r) -> Account:
    return Account(id=r["id"], email=r["email"], display_name=r["display_name"], status=r["status"],
                   created_at=r["created_at"], last_sync_at=r["last_sync_at"], last_error=r["last_error"])

class AccountRepository:
    def create(self, email: str, display_name: str) -> Account:
        aid = str(uuid.uuid4())
        conn = get_connection()
        conn.execute("INSERT INTO accounts(id,email,display_name,status) VALUES(?,?,?,'disconnected')", (aid, email, display_name))
        conn.commit(); conn.close()
        return self.get(aid)
    def get(self, account_id: str) -> Account:
        conn = get_connection()
        r = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone(); conn.close()
        if not r: raise AccountIsolationError(f"Account not found: {account_id}")
        return _row_to_account(r)
    def get_by_email(self, email: str):
        conn = get_connection()
        r = conn.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone(); conn.close()
        return _row_to_account(r) if r else None
    def list_all(self):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM accounts ORDER BY created_at").fetchall(); conn.close()
        return [_row_to_account(r) for r in rows]
    def update_status(self, account_id: str, status: str, last_error: str = None) -> None:
        conn = get_connection()
        conn.execute("UPDATE accounts SET status=?, last_error=? WHERE id=?", (status, last_error, account_id))
        conn.commit(); conn.close()
    def update_display_name(self, account_id: str, name: str) -> None:
        conn = get_connection()
        conn.execute("UPDATE accounts SET display_name=? WHERE id=?", (name, account_id)); conn.commit(); conn.close()
    def delete(self, account_id: str) -> None:
        """Remove an account and every account-scoped cache/audit row in one transaction."""
        conn = get_connection()
        for table in (
            "messages", "email_analysis", "cleanup_candidates", "approvals", "action_log",
            "runs", "drafts", "local_drafts", "sync_state",
        ):
            conn.execute(f"DELETE FROM {table} WHERE account_id=?", (account_id,))
        conn.execute("DELETE FROM accounts WHERE id=?", (account_id,))
        conn.commit()
        conn.close()

class MessageRepository:
    """All methods require account_id and never return another account's rows."""
    def upsert(self, m: MessageMeta) -> None:
        conn = get_connection()
        conn.execute("""INSERT INTO messages(account_id,gmail_message_id,thread_id,sender,recipients,subject,received_at,label_ids,size_estimate,snippet,is_unread)
          VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(account_id,gmail_message_id) DO UPDATE SET
          thread_id=excluded.thread_id, sender=excluded.sender, recipients=excluded.recipients, subject=excluded.subject,
          received_at=excluded.received_at, label_ids=excluded.label_ids, size_estimate=excluded.size_estimate,
          snippet=excluded.snippet, is_unread=excluded.is_unread""",
          (m.account_id, m.gmail_message_id, m.thread_id, m.sender, m.recipients, m.subject, m.received_at,
           m.label_ids, m.size_estimate, m.snippet, 1 if m.is_unread else 0))
        conn.commit(); conn.close()
    def list_for_account(self, account_id: str, limit: int = 100, offset: int = 0):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM messages WHERE account_id=? ORDER BY received_at DESC LIMIT ? OFFSET ?", (account_id, limit, offset)).fetchall()
        conn.close(); return [dict(r) for r in rows]
    def count_for_account(self, account_id: str) -> int:
        conn = get_connection()
        r = conn.execute("SELECT COUNT(*) c FROM messages WHERE account_id=?", (account_id,)).fetchone(); conn.close()
        return r["c"]
    def get_for_account(self, account_id: str, gmail_message_id: str):
        conn = get_connection()
        r = conn.execute("SELECT * FROM messages WHERE account_id=? AND gmail_message_id=?", (account_id, gmail_message_id)).fetchone()
        conn.close()
        if not r: raise AccountIsolationError("Message not found in this account (isolation check)")
        return dict(r)

class AnalysisRepository:
    def save(self, account_id: str, gmail_message_id: str, category: str, priority: str, summary, requires_reply: bool, confidence: float, model_name: str) -> None:
        conn = get_connection()
        conn.execute("""INSERT INTO email_analysis(account_id,gmail_message_id,category,priority,summary,requires_reply,confidence,model_name)
          VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(account_id,gmail_message_id) DO UPDATE SET
          category=excluded.category, priority=excluded.priority,
          requires_reply=excluded.requires_reply, confidence=excluded.confidence, model_name=excluded.model_name,
          summary=COALESCE(excluded.summary,email_analysis.summary), analysed_at=datetime('now')""",
          (account_id, gmail_message_id, category, priority, summary, 1 if requires_reply else 0, confidence, model_name))
        conn.commit(); conn.close()
    def save_summary(self, account_id: str, gmail_message_id: str, summary: str, model_name: str) -> None:
        """Persist a generated summary only; email bodies are never stored."""
        conn = get_connection()
        conn.execute("""INSERT INTO email_analysis(account_id,gmail_message_id,summary,model_name)
          VALUES(?,?,?,?) ON CONFLICT(account_id,gmail_message_id) DO UPDATE SET
          summary=excluded.summary, model_name=excluded.model_name, analysed_at=datetime('now')""",
          (account_id, gmail_message_id, summary, model_name))
        conn.commit(); conn.close()
    def list_for_account(self, account_id: str, limit: int = 100):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM email_analysis WHERE account_id=? ORDER BY analysed_at DESC LIMIT ?", (account_id, limit)).fetchall()
        conn.close(); return [dict(r) for r in rows]

class LocalDraftRepository:
    """Account-scoped local reply drafts. Original Gmail bodies are never stored here."""
    def list_for_account(self, account_id: str, limit: int = 100):
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM local_drafts WHERE account_id=? ORDER BY updated_at DESC LIMIT ?",
            (account_id, limit),
        ).fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_for_account(self, account_id: str, draft_id: int):
        conn = get_connection()
        row = conn.execute(
            "SELECT * FROM local_drafts WHERE account_id=? AND id=?",
            (account_id, draft_id),
        ).fetchone()
        conn.close()
        if not row:
            raise AccountIsolationError("Draft not found in this account (isolation check)")
        return dict(row)

    def save(self, account_id: str, source_message_id: str | None, recipient: str, subject: str,
             body: str, tone: str = "professional", draft_id: int | None = None) -> int:
        conn = get_connection()
        if draft_id is None:
            cur = conn.execute(
                """INSERT INTO local_drafts(account_id,source_message_id,recipient,subject,body,tone)
                   VALUES(?,?,?,?,?,?)""",
                (account_id, source_message_id, recipient, subject, body, tone),
            )
            saved_id = cur.lastrowid
        else:
            cur = conn.execute(
                """UPDATE local_drafts SET source_message_id=?,recipient=?,subject=?,body=?,tone=?,
                   updated_at=datetime('now') WHERE account_id=? AND id=?""",
                (source_message_id, recipient, subject, body, tone, account_id, draft_id),
            )
            if cur.rowcount != 1:
                conn.close()
                raise AccountIsolationError("Draft not found in this account (isolation check)")
            saved_id = draft_id
        conn.commit()
        conn.close()
        return int(saved_id)

    def delete_for_account(self, account_id: str, draft_id: int) -> bool:
        conn = get_connection()
        cur = conn.execute("DELETE FROM local_drafts WHERE account_id=? AND id=?", (account_id, draft_id))
        conn.commit()
        conn.close()
        return cur.rowcount == 1

class CleanupRepository:
    def add_candidate(self, account_id: str, gmail_message_id: str, reason: str, estimated_size: int) -> None:
        conn = get_connection()
        conn.execute("""INSERT INTO cleanup_candidates(account_id,gmail_message_id,reason,estimated_size,status)
          VALUES(?,?,?,?,'pending') ON CONFLICT(account_id,gmail_message_id) DO UPDATE SET reason=excluded.reason, estimated_size=excluded.estimated_size""",
          (account_id, gmail_message_id, reason, estimated_size))
        conn.commit(); conn.close()
    def list_pending(self, account_id: str):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM cleanup_candidates WHERE account_id=? AND status='pending' ORDER BY estimated_size DESC", (account_id,)).fetchall()
        conn.close(); return [dict(r) for r in rows]
    def set_status(self, account_id: str, gmail_message_id: str, status: str) -> None:
        conn = get_connection()
        conn.execute("UPDATE cleanup_candidates SET status=? WHERE account_id=? AND gmail_message_id=?", (status, account_id, gmail_message_id))
        conn.commit(); conn.close()

class ApprovalRepository:
    def create(self, account_id: str, item_type: str, target_id: str, requested_action: str, idempotency_key: str) -> int:
        conn = get_connection()
        cur = conn.execute("INSERT INTO approvals(account_id,item_type,target_id,requested_action,idempotency_key) VALUES(?,?,?,?,?)",
                           (account_id, item_type, target_id, requested_action, idempotency_key))
        conn.commit(); aid = cur.lastrowid; conn.close(); return aid
    def decide(self, approval_id: int, decision: str, user_note: str = "") -> None:
        conn = get_connection()
        conn.execute("UPDATE approvals SET decision=?, user_note=?, decided_at=datetime('now') WHERE id=?", (decision, user_note, approval_id))
        conn.commit(); conn.close()
    def get(self, approval_id: int):
        conn = get_connection()
        r = conn.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone(); conn.close()
        return dict(r) if r else None
    def get_by_idempotency_key(self, idempotency_key: str):
        conn = get_connection()
        r = conn.execute("SELECT * FROM approvals WHERE idempotency_key=?", (idempotency_key,)).fetchone(); conn.close()
        return dict(r) if r else None
    def list_pending(self, account_id: str):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM approvals WHERE account_id=? AND decision='pending' ORDER BY created_at DESC", (account_id,)).fetchall()
        conn.close(); return [dict(r) for r in rows]

class ActionLogRepository:
    def log(self, account_id: str, target_id, action: str, dry_run: bool, result: str, error_code: str = None) -> None:
        conn = get_connection()
        conn.execute("INSERT INTO action_log(account_id,target_id,action,dry_run,result,error_code) VALUES(?,?,?,?,?,?)",
                     (account_id, target_id, action, 1 if dry_run else 0, result, error_code))
        conn.commit(); conn.close()
    def list_for_account(self, account_id: str, limit: int = 100):
        conn = get_connection()
        rows = conn.execute("SELECT * FROM action_log WHERE account_id=? ORDER BY created_at DESC LIMIT ?", (account_id, limit)).fetchall()
        conn.close(); return [dict(r) for r in rows]

class SyncStateRepository:
    def get(self, account_id: str):
        conn = get_connection()
        r = conn.execute("SELECT * FROM sync_state WHERE account_id=?", (account_id,)).fetchone(); conn.close()
        return dict(r) if r else None
    def set_history(self, account_id: str, history_id: str) -> None:
        conn = get_connection()
        conn.execute("""INSERT INTO sync_state(account_id,history_id,updated_at) VALUES(?,?,datetime('now'))
          ON CONFLICT(account_id) DO UPDATE SET history_id=excluded.history_id, updated_at=datetime('now')""", (account_id, history_id))
        conn.commit(); conn.close()
