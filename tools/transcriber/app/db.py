"""SQLite による保存。1プロセス運用前提で、接続はスレッドごとに作る。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

_local = threading.local()
_db_path: Path | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS recordings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    duration REAL DEFAULT 0,
    status TEXT NOT NULL,            -- recording / queued / processing / done / error
    progress REAL DEFAULT 0,
    stage TEXT DEFAULT '',
    error TEXT DEFAULT '',
    source TEXT DEFAULT 'upload',    -- upload / record / live
    original_name TEXT DEFAULT '',
    audio_file TEXT DEFAULT '',      -- 再生用ファイル名 (audio_dir 配下)
    language TEXT DEFAULT 'ja',
    num_speakers INTEGER DEFAULT 0,  -- 0 = 自動
    engine TEXT DEFAULT '',
    speakers TEXT DEFAULT '{}',      -- {"S1": "竹村"}
    summary TEXT DEFAULT '',
    summary_template TEXT DEFAULT '',
    memo TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recording_id TEXT NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    start REAL NOT NULL,
    end REAL NOT NULL,
    speaker TEXT DEFAULT '',
    text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_segments_rec ON segments(recording_id, idx);
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recording_id TEXT NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def init(path: Path) -> None:
    global _db_path
    _db_path = path
    path.parent.mkdir(parents=True, exist_ok=True)
    _local.__dict__.clear()
    with conn() as c:
        c.executescript(SCHEMA)


def _connect() -> sqlite3.Connection:
    assert _db_path is not None, "db.init() が呼ばれていません"
    c = sqlite3.connect(_db_path, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    return c


@contextmanager
def conn() -> Iterator[sqlite3.Connection]:
    c = getattr(_local, "conn", None)
    if c is None or getattr(_local, "path", None) != _db_path:
        c = _connect()
        _local.conn = c
        _local.path = _db_path
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise


# ---------- recordings ----------

def _rec_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    d = dict(row)
    d["speakers"] = json.loads(d.get("speakers") or "{}")
    return d


def create_recording(**fields: Any) -> dict[str, Any]:
    now = time.time()
    rec = {
        "id": uuid.uuid4().hex[:12],
        "title": fields.pop("title", "") or time.strftime("録音 %Y-%m-%d %H:%M"),
        "created_at": now,
        "updated_at": now,
        "status": fields.pop("status", "queued"),
        **fields,
    }
    cols = ", ".join(rec)
    marks = ", ".join("?" for _ in rec)
    with conn() as c:
        c.execute(f"INSERT INTO recordings ({cols}) VALUES ({marks})", list(rec.values()))
    return get_recording(rec["id"])  # type: ignore[return-value]


def get_recording(rec_id: str) -> dict[str, Any] | None:
    with conn() as c:
        row = c.execute("SELECT * FROM recordings WHERE id = ?", (rec_id,)).fetchone()
    return _rec_dict(row)


_UPDATABLE = {
    "title", "duration", "status", "progress", "stage", "error", "audio_file",
    "language", "num_speakers", "engine", "speakers", "summary", "summary_template", "memo",
}


def update_recording(rec_id: str, **fields: Any) -> None:
    fields = {k: v for k, v in fields.items() if k in _UPDATABLE}
    if not fields:
        return
    if "speakers" in fields and not isinstance(fields["speakers"], str):
        fields["speakers"] = json.dumps(fields["speakers"], ensure_ascii=False)
    fields["updated_at"] = time.time()
    sets = ", ".join(f"{k} = ?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE recordings SET {sets} WHERE id = ?", [*fields.values(), rec_id])


def delete_recording(rec_id: str) -> None:
    with conn() as c:
        c.execute("DELETE FROM recordings WHERE id = ?", (rec_id,))


def list_recordings(query: str = "") -> list[dict[str, Any]]:
    """タイトル・本文・要約・メモを横断検索。ヒットした本文の抜粋も返す。"""
    with conn() as c:
        if not query:
            rows = c.execute(
                "SELECT * FROM recordings ORDER BY created_at DESC"
            ).fetchall()
            return [_rec_dict(r) for r in rows]  # type: ignore[misc]
        like = f"%{query}%"
        rows = c.execute(
            """
            SELECT r.*, (
                SELECT s.text FROM segments s
                WHERE s.recording_id = r.id AND s.text LIKE ?
                ORDER BY s.idx LIMIT 1
            ) AS hit
            FROM recordings r
            WHERE r.title LIKE ? OR r.summary LIKE ? OR r.memo LIKE ?
               OR EXISTS (SELECT 1 FROM segments s WHERE s.recording_id = r.id AND s.text LIKE ?)
            ORDER BY r.created_at DESC
            """,
            (like, like, like, like, like),
        ).fetchall()
        return [_rec_dict(r) for r in rows]  # type: ignore[misc]


def recover_interrupted() -> list[str]:
    """サーバー停止で処理途中になったものを再キューする。"""
    with conn() as c:
        rows = c.execute(
            "SELECT id FROM recordings WHERE status IN ('queued', 'processing')"
        ).fetchall()
        c.execute(
            "UPDATE recordings SET status = 'error', error = '録音中にサーバーが停止しました'"
            " WHERE status = 'recording' AND (audio_file = '' OR audio_file IS NULL)"
        )
    return [r["id"] for r in rows]


# ---------- segments ----------

def replace_segments(rec_id: str, segments: list[dict[str, Any]]) -> None:
    with conn() as c:
        c.execute("DELETE FROM segments WHERE recording_id = ?", (rec_id,))
        c.executemany(
            "INSERT INTO segments (recording_id, idx, start, end, speaker, text) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (rec_id, i, float(s["start"]), float(s["end"]), s.get("speaker", ""), s["text"])
                for i, s in enumerate(segments)
            ],
        )


def append_segment(rec_id: str, seg: dict[str, Any]) -> int:
    with conn() as c:
        row = c.execute(
            "SELECT COALESCE(MAX(idx), -1) + 1 AS n FROM segments WHERE recording_id = ?", (rec_id,)
        ).fetchone()
        cur = c.execute(
            "INSERT INTO segments (recording_id, idx, start, end, speaker, text) VALUES (?, ?, ?, ?, ?, ?)",
            (rec_id, row["n"], seg["start"], seg["end"], seg.get("speaker", ""), seg["text"]),
        )
        return int(cur.lastrowid)


def get_segments(rec_id: str) -> list[dict[str, Any]]:
    with conn() as c:
        rows = c.execute(
            "SELECT id, idx, start, end, speaker, text FROM segments WHERE recording_id = ? ORDER BY idx",
            (rec_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_segment(rec_id: str, seg_id: int, **fields: Any) -> bool:
    fields = {k: v for k, v in fields.items() if k in ("text", "speaker")}
    if not fields:
        return False
    sets = ", ".join(f"{k} = ?" for k in fields)
    with conn() as c:
        cur = c.execute(
            f"UPDATE segments SET {sets} WHERE id = ? AND recording_id = ?",
            [*fields.values(), seg_id, rec_id],
        )
        c.execute("UPDATE recordings SET updated_at = ? WHERE id = ?", (time.time(), rec_id))
    return cur.rowcount > 0


# ---------- chats ----------

def add_chat(rec_id: str, role: str, content: str) -> None:
    with conn() as c:
        c.execute(
            "INSERT INTO chats (recording_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (rec_id, role, content, time.time()),
        )


def get_chats(rec_id: str) -> list[dict[str, Any]]:
    with conn() as c:
        rows = c.execute(
            "SELECT role, content, created_at FROM chats WHERE recording_id = ? ORDER BY id",
            (rec_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def clear_chats(rec_id: str) -> None:
    with conn() as c:
        c.execute("DELETE FROM chats WHERE recording_id = ?", (rec_id,))


# ---------- settings ----------

def get_setting(key: str, default: str = "") -> str:
    with conn() as c:
        row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with conn() as c:
        c.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
