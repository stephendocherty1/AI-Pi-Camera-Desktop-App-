"""SQLite storage for detection events.

Kept deliberately small: one table, plain SQL, no ORM. Every function takes an
open connection so the detector and the dashboard can share the same code.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS detections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL    NOT NULL,
    label       TEXT    NOT NULL,
    confidence  REAL    NOT NULL,
    x           INTEGER,
    y           INTEGER,
    w           INTEGER,
    h           INTEGER,
    snapshot    TEXT
);
CREATE INDEX IF NOT EXISTS idx_detections_ts ON detections (ts);
CREATE INDEX IF NOT EXISTS idx_detections_label ON detections (label);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (and create if needed) the detections database."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # lets the dashboard read while the detector writes
    conn.executescript(SCHEMA)
    return conn


def insert_detection(
    conn: sqlite3.Connection,
    label: str,
    confidence: float,
    box: tuple[int, int, int, int] | None = None,
    snapshot: str | None = None,
    ts: float | None = None,
) -> int:
    """Record one detection event and return its id."""
    x, y, w, h = box if box else (None, None, None, None)
    cur = conn.execute(
        "INSERT INTO detections (ts, label, confidence, x, y, w, h, snapshot) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (ts if ts is not None else time.time(), label, float(confidence), x, y, w, h, snapshot),
    )
    conn.commit()
    return int(cur.lastrowid)


def counts_since(conn: sqlite3.Connection, since_ts: float) -> list[dict]:
    """Number of events per label since a timestamp, busiest first."""
    rows = conn.execute(
        "SELECT label, COUNT(*) AS n, MAX(confidence) AS best "
        "FROM detections WHERE ts >= ? GROUP BY label ORDER BY n DESC, label",
        (since_ts,),
    ).fetchall()
    return [dict(r) for r in rows]


def hourly_counts(conn: sqlite3.Connection, since_ts: float) -> list[dict]:
    """Events per local hour since a timestamp, oldest first."""
    rows = conn.execute(
        "SELECT strftime('%Y-%m-%d %H:00', ts, 'unixepoch', 'localtime') AS hour, COUNT(*) AS n "
        "FROM detections WHERE ts >= ? GROUP BY hour ORDER BY hour",
        (since_ts,),
    ).fetchall()
    return [dict(r) for r in rows]


def recent(conn: sqlite3.Connection, limit: int = 24) -> list[dict]:
    """Most recent events, newest first."""
    rows = conn.execute(
        "SELECT * FROM detections ORDER BY ts DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def delete_older_than(conn: sqlite3.Connection, cutoff_ts: float) -> list[str]:
    """Remove old events and return the snapshot filenames that went with them."""
    snaps = [
        r["snapshot"]
        for r in conn.execute(
            "SELECT DISTINCT snapshot FROM detections WHERE ts < ? AND snapshot IS NOT NULL",
            (cutoff_ts,),
        )
    ]
    conn.execute("DELETE FROM detections WHERE ts < ?", (cutoff_ts,))
    conn.commit()
    return snaps
