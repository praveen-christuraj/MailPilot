"""Run history + CSV/JSON export. Estimates are labelled as estimates."""
from __future__ import annotations
import csv, json
from pathlib import Path
from mailpilot.storage.database import get_connection
from mailpilot.core.paths import exports_dir

def record_run(account_id, run_type: str, scanned=0, analysed=0, skipped=0, pending_review=0, approved=0, failed=0, completed=0, notes="") -> int:
    conn = get_connection()
    cur = conn.execute("""INSERT INTO runs(account_id,run_type,scanned,analysed,skipped,pending_review,approved,failed,completed,notes,finished_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,datetime('now'))""", (account_id, run_type, scanned, analysed, skipped, pending_review, approved, failed, completed, notes))
    conn.commit(); rid = cur.lastrowid; conn.close(); return rid

def list_runs(account_id: str | None = None, limit: int = 50):
    conn = get_connection()
    if account_id:
        rows = conn.execute("SELECT * FROM runs WHERE account_id=? ORDER BY started_at DESC LIMIT ?", (account_id, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]

def export_summary(account_id: str, fmt: str = "csv") -> Path:
    conn = get_connection()
    msgs = conn.execute("SELECT COUNT(*) c FROM messages WHERE account_id=?", (account_id,)).fetchone()["c"]
    cand = conn.execute("SELECT COUNT(*) c, COALESCE(SUM(estimated_size),0) s FROM cleanup_candidates WHERE account_id=? AND status='pending'", (account_id,)).fetchone()
    logs = conn.execute("SELECT COUNT(*) c FROM action_log WHERE account_id=?", (account_id,)).fetchone()["c"]
    conn.close()
    data = {"account_id": account_id, "cached_messages": msgs, "pending_cleanup_candidates": cand["c"],
            "estimated_recoverable_bytes_estimate_only": cand["s"], "action_log_entries": logs,
            "note": "Size figures are Gmail sizeEstimate sums — estimates only, not exact storage accounting."}
    out = exports_dir() / f"mailpilot_summary_{account_id[:8]}.{fmt}"
    if fmt == "json":
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    else:
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["metric", "value"])
            for k, v in data.items(): w.writerow([k, v])
    return out
