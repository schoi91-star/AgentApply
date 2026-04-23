"""SQLite data layer.

A single-user local tool — one shared connection with `check_same_thread=False`
and an RLock is enough. Schema is created on first access so there's no
separate migration step to run.

JSON columns (`resumes.json`, `jds.structured`, `matches.dimensions`) are stored
as TEXT. Helpers parse them on the way out so route handlers see plain dicts.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from fastapi import HTTPException

from app.config import get_settings

log = logging.getLogger(__name__)

_lock = threading.RLock()
_conn: Optional[sqlite3.Connection] = None

# Columns that hold a JSON document encoded as TEXT. Decoded on read.
_JSON_COLUMNS = {
    "resumes": {"json"},
    "jds": {"structured"},
    "matches": {"dimensions"},
    "rewrites": set(),
}

_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY,
    owner TEXT,
    json TEXT NOT NULL,
    source_file TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS resumes_owner_idx ON resumes(owner);
CREATE INDEX IF NOT EXISTS resumes_created_at_idx ON resumes(created_at DESC);

CREATE TABLE IF NOT EXISTS jds (
    id TEXT PRIMARY KEY,
    raw_text TEXT NOT NULL,
    structured TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS jds_created_at_idx ON jds(created_at DESC);

CREATE TABLE IF NOT EXISTS matches (
    id TEXT PRIMARY KEY,
    resume_id TEXT NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    jd_id TEXT NOT NULL REFERENCES jds(id) ON DELETE CASCADE,
    score REAL NOT NULL,
    dimensions TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS matches_resume_idx ON matches(resume_id);
CREATE INDEX IF NOT EXISTS matches_jd_idx ON matches(jd_id);
CREATE INDEX IF NOT EXISTS matches_created_at_idx ON matches(created_at DESC);

CREATE TABLE IF NOT EXISTS rewrites (
    id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    bullet_id TEXT NOT NULL,
    original_text TEXT NOT NULL,
    suggested_text TEXT NOT NULL,
    rationale TEXT,
    impact TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','accepted','rejected','edited')),
    final_text TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS rewrites_match_idx ON rewrites(match_id);
CREATE INDEX IF NOT EXISTS rewrites_status_idx ON rewrites(status);
"""


def _now_iso() -> str:
    # ISO-8601 with millisecond precision and explicit Z, matching what the
    # old Postgres timestamptz default produced via json.
    now = datetime.now(tz=timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def _new_id() -> str:
    return uuid.uuid4().hex


def _row_to_dict(row: sqlite3.Row, table: str) -> dict[str, Any]:
    """Convert a Row to a plain dict, JSON-decoding known json columns."""
    out = dict(row)
    for col in _JSON_COLUMNS.get(table, set()):
        raw = out.get(col)
        if isinstance(raw, str):
            try:
                out[col] = json.loads(raw)
            except json.JSONDecodeError:
                log.exception("Malformed JSON in %s.%s", table, col)
                out[col] = None
    return out


def _ensure_parent_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _open_connection() -> sqlite3.Connection:
    settings = get_settings()
    db_path = Path(settings.sqlite_path)
    _ensure_parent_dir(db_path)
    conn = sqlite3.connect(
        str(db_path),
        check_same_thread=False,
        isolation_level=None,  # autocommit — we manage transactions explicitly
    )
    conn.row_factory = sqlite3.Row
    # Enforce referential integrity and improve concurrency for a
    # local multi-reader/single-writer workload.
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.executescript(_SCHEMA_DDL)
    log.info("SQLite connected and schema ensured at %s", db_path)
    return conn


def get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            _conn = _open_connection()
        return _conn


def require_db() -> sqlite3.Connection:
    """Kept for parity with the old API. SQLite is always available; this
    returns a ready connection or raises 503 on a filesystem failure."""
    try:
        return get_conn()
    except sqlite3.Error as e:
        log.exception("Failed to open SQLite database")
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}") from e


def close_db() -> None:
    global _conn
    with _lock:
        if _conn is not None:
            try:
                _conn.close()
            finally:
                _conn = None


# ---------------------------------------------------------------------------
# resumes
# ---------------------------------------------------------------------------

def insert_resume(*, json_data: dict, source_file: str | None) -> dict[str, Any]:
    row_id = _new_id()
    now = _now_iso()
    with _lock:
        conn = get_conn()
        conn.execute(
            "INSERT INTO resumes (id, owner, json, source_file, created_at, updated_at)"
            " VALUES (?, NULL, ?, ?, ?, ?)",
            (row_id, json.dumps(json_data, ensure_ascii=False), source_file, now, now),
        )
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ?", (row_id,)
        ).fetchone()
    return _row_to_dict(row, "resumes")


def get_resume_row(resume_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT * FROM resumes WHERE id = ?", (resume_id,)
        ).fetchone()
    return _row_to_dict(row, "resumes") if row else None


def get_resume_json(resume_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT json FROM resumes WHERE id = ?", (resume_id,)
        ).fetchone()
    if not row:
        return None
    try:
        return json.loads(row["json"])
    except json.JSONDecodeError:
        log.exception("Malformed resume.json for %s", resume_id)
        return None


def update_resume_json(resume_id: str, json_data: dict) -> dict[str, Any] | None:
    now = _now_iso()
    with _lock:
        conn = get_conn()
        cur = conn.execute(
            "UPDATE resumes SET json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(json_data, ensure_ascii=False), now, resume_id),
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ?", (resume_id,)
        ).fetchone()
    return _row_to_dict(row, "resumes") if row else None


def list_resume_summaries(limit: int = 50) -> list[dict[str, Any]]:
    """Project just the columns the picker needs plus contact.name pulled out
    of the JSON document via SQLite's json_extract — avoids loading the whole
    resume payload for the list view.
    """
    with _lock:
        rows = get_conn().execute(
            "SELECT id, source_file, created_at, updated_at,"
            "       json_extract(json, '$.contact.name') AS name"
            "  FROM resumes"
            " ORDER BY created_at DESC"
            " LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# jds
# ---------------------------------------------------------------------------

def insert_jd(*, raw_text: str, structured: dict) -> dict[str, Any]:
    row_id = _new_id()
    now = _now_iso()
    with _lock:
        conn = get_conn()
        conn.execute(
            "INSERT INTO jds (id, raw_text, structured, created_at)"
            " VALUES (?, ?, ?, ?)",
            (row_id, raw_text, json.dumps(structured, ensure_ascii=False), now),
        )
        row = conn.execute("SELECT * FROM jds WHERE id = ?", (row_id,)).fetchone()
    return _row_to_dict(row, "jds")


def get_jd_row(jd_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT * FROM jds WHERE id = ?", (jd_id,)
        ).fetchone()
    return _row_to_dict(row, "jds") if row else None


def get_jd_structured(jd_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT structured FROM jds WHERE id = ?", (jd_id,)
        ).fetchone()
    if not row:
        return None
    try:
        return json.loads(row["structured"])
    except json.JSONDecodeError:
        log.exception("Malformed jds.structured for %s", jd_id)
        return None


def list_jd_rows(limit: int = 50) -> list[dict[str, Any]]:
    with _lock:
        rows = get_conn().execute(
            "SELECT id, structured, created_at"
            "  FROM jds"
            " ORDER BY created_at DESC"
            " LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_dict(r, "jds") for r in rows]


# ---------------------------------------------------------------------------
# matches
# ---------------------------------------------------------------------------

def insert_match(
    *, resume_id: str, jd_id: str, score: float, dimensions: list[dict]
) -> dict[str, Any]:
    row_id = _new_id()
    now = _now_iso()
    with _lock:
        conn = get_conn()
        conn.execute(
            "INSERT INTO matches (id, resume_id, jd_id, score, dimensions, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                row_id,
                resume_id,
                jd_id,
                float(score),
                json.dumps(dimensions, ensure_ascii=False),
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM matches WHERE id = ?", (row_id,)
        ).fetchone()
    return _row_to_dict(row, "matches")


def get_match_row(match_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT * FROM matches WHERE id = ?", (match_id,)
        ).fetchone()
    return _row_to_dict(row, "matches") if row else None


# ---------------------------------------------------------------------------
# rewrites
# ---------------------------------------------------------------------------

def delete_pending_rewrites(match_id: str) -> int:
    with _lock:
        cur = get_conn().execute(
            "DELETE FROM rewrites WHERE match_id = ? AND status = 'pending'",
            (match_id,),
        )
        return cur.rowcount


def insert_rewrites(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    payload = list(rows)
    if not payload:
        return []
    now = _now_iso()
    ids: list[str] = []
    with _lock:
        conn = get_conn()
        try:
            conn.execute("BEGIN")
            for r in payload:
                row_id = _new_id()
                ids.append(row_id)
                conn.execute(
                    "INSERT INTO rewrites"
                    " (id, match_id, bullet_id, original_text, suggested_text,"
                    "  rationale, impact, status, final_text, created_at, decided_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, NULL)",
                    (
                        row_id,
                        r["match_id"],
                        r["bullet_id"],
                        r["original_text"],
                        r["suggested_text"],
                        r.get("rationale"),
                        r.get("impact"),
                        r.get("status", "pending"),
                        now,
                    ),
                )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        placeholders = ",".join("?" * len(ids))
        fetched = conn.execute(
            f"SELECT * FROM rewrites WHERE id IN ({placeholders})"
            " ORDER BY created_at ASC, rowid ASC",
            ids,
        ).fetchall()
    return [_row_to_dict(r, "rewrites") for r in fetched]


def get_rewrite_row(rewrite_id: str) -> dict[str, Any] | None:
    with _lock:
        row = get_conn().execute(
            "SELECT * FROM rewrites WHERE id = ?", (rewrite_id,)
        ).fetchone()
    return _row_to_dict(row, "rewrites") if row else None


def list_rewrites_by_match(match_id: str) -> list[dict[str, Any]]:
    with _lock:
        rows = get_conn().execute(
            "SELECT * FROM rewrites WHERE match_id = ?"
            " ORDER BY created_at ASC, rowid ASC",
            (match_id,),
        ).fetchall()
    return [_row_to_dict(r, "rewrites") for r in rows]


def list_final_rewrites(match_id: str) -> list[dict[str, Any]]:
    """Accepted or edited — what the export pipeline merges into the resume."""
    with _lock:
        rows = get_conn().execute(
            "SELECT * FROM rewrites"
            " WHERE match_id = ? AND status IN ('accepted','edited')"
            " ORDER BY created_at ASC, rowid ASC",
            (match_id,),
        ).fetchall()
    return [_row_to_dict(r, "rewrites") for r in rows]


def update_rewrite(rewrite_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    if not updates:
        return get_rewrite_row(rewrite_id)
    allowed = {"status", "final_text", "decided_at"}
    cols = [c for c in updates if c in allowed]
    if not cols:
        return get_rewrite_row(rewrite_id)
    assignments = ", ".join(f"{c} = ?" for c in cols)
    values = [updates[c] for c in cols]
    values.append(rewrite_id)
    with _lock:
        conn = get_conn()
        cur = conn.execute(
            f"UPDATE rewrites SET {assignments} WHERE id = ?", values
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM rewrites WHERE id = ?", (rewrite_id,)
        ).fetchone()
    return _row_to_dict(row, "rewrites") if row else None
