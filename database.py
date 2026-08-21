import json
import sqlite3
from datetime import datetime, timezone

from config import DB_PATH

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proposal_key TEXT NOT NULL UNIQUE,
            action TEXT NOT NULL,
            target_account_id TEXT,
            facility_name TEXT NOT NULL,
            title TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            execution_json TEXT,
            created_at TEXT NOT NULL,
            reviewed_at TEXT
        )
        """)

def add_proposal(
    proposal_key: str,
    action: str,
    target_account_id,
    facility_name: str,
    title: str,
    evidence: dict,
    payload: dict,
) -> bool:
    init_db()
    try:
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO proposals (
                    proposal_key, action, target_account_id, facility_name,
                    title, evidence_json, payload_json, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    proposal_key,
                    action,
                    None if target_account_id is None else str(target_account_id),
                    facility_name,
                    title,
                    json.dumps(evidence, sort_keys=True, default=str),
                    json.dumps(payload, sort_keys=True, default=str),
                    now_iso(),
                ),
            )
        return True
    except sqlite3.IntegrityError:
        # The exact proposal was already created/decided in a previous run.
        return False

def get_proposal(proposal_id: int):
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM proposals WHERE id = ?", (proposal_id,)
        ).fetchone()
        return dict(row) if row else None

def list_proposals(status: str | None = None):
    init_db()
    with connect() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM proposals WHERE status = ? ORDER BY id", (status,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM proposals ORDER BY id DESC"
            ).fetchall()

    output = []
    for row in rows:
        item = dict(row)
        item["evidence"] = json.loads(item["evidence_json"])
        item["payload"] = json.loads(item["payload_json"])
        item["execution"] = (
            json.loads(item["execution_json"]) if item["execution_json"] else {}
        )
        output.append(item)
    return output

def mark_decision(proposal_id: int, status: str, execution: dict | None = None):
    with connect() as conn:
        conn.execute(
            """
            UPDATE proposals
            SET status = ?, execution_json = ?, reviewed_at = ?
            WHERE id = ?
            """,
            (
                status,
                json.dumps(execution or {}, sort_keys=True, default=str),
                now_iso(),
                proposal_id,
            ),
        )

def save_execution(proposal_id: int, execution: dict):
    with connect() as conn:
        conn.execute(
            "UPDATE proposals SET execution_json = ? WHERE id = ?",
            (json.dumps(execution, sort_keys=True, default=str), proposal_id),
        )
