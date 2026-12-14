"""SQLite storage — versioned schema, WAL, account-scoped tables. Never stores OAuth tokens."""
from __future__ import annotations
import sqlite3, logging
from mailpilot.core.paths import db_path

log = logging.getLogger(__name__)
SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS accounts(
  id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'disconnected', created_at TEXT DEFAULT (datetime('now')),
  last_sync_at TEXT, last_error TEXT);
CREATE TABLE IF NOT EXISTS sync_state(
  account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
  history_id TEXT, last_message_date TEXT, updated_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  gmail_message_id TEXT NOT NULL, thread_id TEXT, sender TEXT, recipients TEXT, subject TEXT,
  received_at TEXT, label_ids TEXT, size_estimate INTEGER, snippet TEXT, is_unread INTEGER DEFAULT 0,
  UNIQUE(account_id, gmail_message_id));
CREATE INDEX IF NOT EXISTS idx_messages_account_date ON messages(account_id, received_at);
CREATE TABLE IF NOT EXISTS email_analysis(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL, gmail_message_id TEXT NOT NULL,
  category TEXT, priority TEXT, summary TEXT, requires_reply INTEGER DEFAULT 0,
  confidence REAL, analysed_at TEXT DEFAULT (datetime('now')), model_name TEXT,
  UNIQUE(account_id, gmail_message_id));
CREATE TABLE IF NOT EXISTS cleanup_candidates(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL, gmail_message_id TEXT NOT NULL,
  reason TEXT, estimated_size INTEGER, status TEXT DEFAULT 'pending',
  created_at TEXT DEFAULT (datetime('now')), UNIQUE(account_id, gmail_message_id));
CREATE TABLE IF NOT EXISTS approvals(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL, item_type TEXT NOT NULL,
  target_id TEXT NOT NULL, requested_action TEXT NOT NULL, decision TEXT NOT NULL DEFAULT 'pending',
  decided_at TEXT, user_note TEXT, idempotency_key TEXT UNIQUE,
  created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS action_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL, target_id TEXT,
  action TEXT NOT NULL, dry_run INTEGER DEFAULT 1, result TEXT, error_code TEXT,
  created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS drafts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT NOT NULL, gmail_draft_id TEXT,
  thread_id TEXT, recipient TEXT, subject TEXT, status TEXT DEFAULT 'local',
  updated_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS local_drafts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  source_message_id TEXT,
  recipient TEXT,
  subject TEXT,
  body TEXT NOT NULL,
  tone TEXT NOT NULL DEFAULT 'professional',
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS idx_local_drafts_account_updated ON local_drafts(account_id, updated_at);
CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT, run_type TEXT NOT NULL,
  scanned INTEGER DEFAULT 0, analysed INTEGER DEFAULT 0, skipped INTEGER DEFAULT 0,
  pending_review INTEGER DEFAULT 0, approved INTEGER DEFAULT 0, failed INTEGER DEFAULT 0,
  completed INTEGER DEFAULT 0, started_at TEXT DEFAULT (datetime('now')), finished_at TEXT, notes TEXT);
"""

def get_connection() -> sqlite3.Connection:
    p = db_path()
    conn = sqlite3.connect(str(p), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_db() -> None:
    conn = get_connection()
    conn.executescript(SCHEMA)
    row = conn.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
    if row is None:
        conn.execute("INSERT INTO schema_version(version) VALUES(?)", (SCHEMA_VERSION,))
    elif row["version"] < SCHEMA_VERSION:
        # Schema additions are applied by the idempotent CREATE statements above.
        conn.execute("UPDATE schema_version SET version=?", (SCHEMA_VERSION,))
        log.info("Database schema upgraded from %s to %s", row["version"], SCHEMA_VERSION)
    elif row["version"] > SCHEMA_VERSION:
        log.warning("DB schema version %s is newer than supported version %s", row["version"], SCHEMA_VERSION)
    conn.commit(); conn.close()
    log.info("Database initialised at %s", db_path())
