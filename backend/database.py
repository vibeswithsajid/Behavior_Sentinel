"""
database.py
SQLite schema + CRUD helpers for BehaviorSentinel.

Tables:
  users        — user registry
  logs         — raw daily activity logs
  risk_scores  — per-user risk score history
  alerts       — active / dismissed analyst alerts
"""

import os
import sqlite3
import pandas as pd
from datetime import datetime
from typing import Optional, List, Dict, Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "data", "behaviorsentinel.db")

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS users (
    user_id    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    department TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS logs (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id               TEXT NOT NULL,
    day                   INTEGER NOT NULL,
    login_hour            REAL,
    files_accessed        REAL,
    data_transfer_mb      REAL,
    failed_logins         REAL,
    after_hours_access    INTEGER,
    usb_events            REAL,
    email_recipients_count REAL,
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    UNIQUE(user_id, day)
);

CREATE TABLE IF NOT EXISTS risk_scores (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    score       REAL NOT NULL,
    computed_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    risk_score  REAL NOT NULL,
    severity    TEXT NOT NULL,
    explanation TEXT,
    dismissed   INTEGER DEFAULT 0,
    created_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS auth_users (
    user_id       TEXT PRIMARY KEY,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL,
    created_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS activity_events (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           TEXT NOT NULL,
    event_date        TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    endpoint          TEXT,
    bytes_transferred INTEGER DEFAULT 0,
    hour              INTEGER DEFAULT 0,
    created_at        TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS login_contexts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      TEXT NOT NULL,
    ts           TEXT NOT NULL,
    ip           TEXT,
    device       TEXT,
    category     TEXT,
    country      TEXT,
    city         TEXT,
    lat          REAL,
    lon          REAL,
    network_risk REAL DEFAULT 0,
    signals      TEXT
);
CREATE INDEX IF NOT EXISTS idx_login_ctx_user ON login_contexts(user_id, ts);
"""


# ── Connection helpers ────────────────────────────────────────────────────────

def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = _get_conn()
    conn.executescript(SCHEMA)
    # Migrations for DBs created by older versions
    for table, col, ddl in [
        ("alerts",      "source", "TEXT DEFAULT 'batch'"),
        ("risk_scores", "source", "TEXT DEFAULT 'batch'"),
    ]:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    conn.commit()
    conn.close()


# ── Ingestion helpers ─────────────────────────────────────────────────────────

def load_users_from_csv(meta_csv: str):
    """Populate users table from users_meta.csv."""
    if not os.path.exists(meta_csv):
        return
    df = pd.read_csv(meta_csv)
    conn = _get_conn()
    cur = conn.cursor()
    for _, row in df.iterrows():
        cur.execute(
            "INSERT OR IGNORE INTO users (user_id, name, department) VALUES (?, ?, ?)",
            (row["user_id"], row["name"], row["department"]),
        )
    conn.commit()
    conn.close()


LOG_COLUMNS = [
    "user_id", "day", "login_hour", "files_accessed", "data_transfer_mb",
    "failed_logins", "after_hours_access", "usb_events", "email_recipients_count",
]


def load_logs_from_csv(logs_csv: str):
    """
    Sync logs.csv → logs table. Idempotent: rows already present
    (same user_id + day) are skipped, new rows are inserted.
    Previously this bailed out whenever the table was non-empty, so rows
    appended later (seeded history, aggregate_day) never reached the DB.
    """
    if not os.path.exists(logs_csv):
        return
    df = pd.read_csv(logs_csv)
    if df.empty:
        return
    df = df[LOG_COLUMNS]
    conn = _get_conn()
    cur = conn.cursor()
    before = conn.total_changes
    cur.executemany(
        f"INSERT OR IGNORE INTO logs ({', '.join(LOG_COLUMNS)}) "
        f"VALUES ({', '.join('?' for _ in LOG_COLUMNS)})",
        [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row)
         for row in df.itertuples(index=False, name=None)],
    )
    conn.commit()
    inserted = conn.total_changes - before
    conn.close()
    if inserted:
        print(f"  Loaded {inserted:,} new log records into DB")


# ── CRUD: Users ───────────────────────────────────────────────────────────────

# A user's current score = max(latest batch-model score, highest real-time
# telemetry score in the last 24h). Previously the latest row of either kind
# won, so re-running batch detection silently erased a live attack.
REALTIME_WINDOW_SQL = "strftime('%Y-%m-%dT%H:%M:%S', 'now', '-1 day')"

_CURRENT_SCORES_SQL = f"""
    SELECT user_id,
           MAX(score)       AS score,
           MAX(computed_at) AS computed_at
    FROM (
        SELECT user_id, score, computed_at FROM (
            SELECT user_id, score, computed_at,
                   ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY computed_at DESC) AS rn
            FROM risk_scores WHERE COALESCE(source, 'batch') = 'batch'
        ) WHERE rn = 1
        UNION ALL
        SELECT user_id, score, computed_at FROM risk_scores
        WHERE source = 'realtime' AND computed_at >= {REALTIME_WINDOW_SQL}
    )
    GROUP BY user_id
"""


def get_all_users() -> List[Dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(f"""
        SELECT u.user_id, u.name, u.department,
               COALESCE(rs.score, 0) AS risk_score,
               rs.computed_at
        FROM users u
        LEFT JOIN ({_CURRENT_SCORES_SQL}) rs ON u.user_id = rs.user_id
        ORDER BY risk_score DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_user(user_id: str) -> Optional[Dict[str, Any]]:
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_logs(user_id: str) -> List[Dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM logs WHERE user_id = ? ORDER BY day",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── CRUD: Risk Scores ─────────────────────────────────────────────────────────

def upsert_risk_scores(scores: List[Dict[str, Any]], source: str = "batch"):
    """
    Insert a fresh batch of risk scores (one row per user per detection run).
    source: 'batch' (ML pipeline) or 'realtime' (telemetry event).
    """
    conn = _get_conn()
    now = datetime.utcnow().isoformat()
    cur = conn.cursor()
    for s in scores:
        cur.execute(
            "INSERT INTO risk_scores (user_id, score, computed_at, source) VALUES (?, ?, ?, ?)",
            (s["user_id"], s["risk_score"], now, source),
        )
    conn.commit()
    conn.close()


def get_latest_risk_score(user_id: str) -> Optional[float]:
    conn = _get_conn()
    row = conn.execute(
        f"SELECT score FROM ({_CURRENT_SCORES_SQL}) WHERE user_id = ?",
        (user_id,)
    ).fetchone()
    conn.close()
    return float(row["score"]) if row else None


def get_last_scan_time() -> Optional[str]:
    conn = _get_conn()
    row = conn.execute(
        "SELECT computed_at FROM risk_scores ORDER BY computed_at DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return row["computed_at"] if row else None


# ── CRUD: Alerts ──────────────────────────────────────────────────────────────

def _severity(score: float) -> str:
    if score >= 80:
        return "critical"
    elif score >= 65:
        return "high"
    return "medium"


def rebuild_alerts(scores: List[Dict[str, Any]], explanations: Dict[str, str]):
    """
    Clear non-dismissed *batch* alerts and rebuild from current scores > 65.
    Preserves dismissed rows and real-time telemetry alerts.
    """
    conn = _get_conn()
    conn.execute("DELETE FROM alerts WHERE dismissed = 0 AND COALESCE(source, 'batch') = 'batch'")
    now = datetime.utcnow().isoformat()
    cur = conn.cursor()
    for s in scores:
        score = s["risk_score"]
        if score > 65:
            uid = s["user_id"]
            cur.execute(
                """INSERT INTO alerts (user_id, risk_score, severity, explanation, dismissed, created_at, source)
                   VALUES (?, ?, ?, ?, 0, ?, 'batch')""",
                (uid, score, _severity(score), explanations.get(uid, ""), now),
            )
    conn.commit()
    conn.close()


def get_alerts(dismissed: bool = False) -> List[Dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        """SELECT a.*, u.name, u.department
           FROM alerts a
           JOIN users u ON a.user_id = u.user_id
           WHERE a.dismissed = ?
           ORDER BY a.risk_score DESC""",
        (1 if dismissed else 0,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def dismiss_alert(alert_id: int) -> bool:
    conn = _get_conn()
    cur = conn.execute(
        "UPDATE alerts SET dismissed = 1 WHERE id = ?", (alert_id,)
    )
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def scores_exist() -> bool:
    conn = _get_conn()
    count = conn.execute("SELECT COUNT(*) FROM risk_scores").fetchone()[0]
    conn.close()
    return count > 0


# ── Auth Users ────────────────────────────────────────────────────────────────

def seed_auth_users(fixed_users: list):
    """
    Insert fixed login accounts into auth_users + users tables.
    Idempotent — skips rows that already exist.
    """
    from auth import hash_password
    conn = _get_conn()
    cur  = conn.cursor()
    for u in fixed_users:
        cur.execute(
            "INSERT OR IGNORE INTO auth_users (user_id, username, password_hash, role) VALUES (?, ?, ?, ?)",
            (u["user_id"], u["username"], hash_password(u["password"]), u["role"]),
        )
        cur.execute(
            "INSERT OR IGNORE INTO users (user_id, name, department) VALUES (?, ?, ?)",
            (u["user_id"], u["name"], u["department"]),
        )
    conn.commit()
    conn.close()


def get_auth_user(username: str) -> Optional[Dict[str, Any]]:
    conn = _get_conn()
    row  = conn.execute(
        "SELECT * FROM auth_users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ── Activity Events ───────────────────────────────────────────────────────────

def record_activity_event(
    user_id: str,
    event_date: str,
    event_type: str,
    endpoint: str,
    bytes_transferred: int,
    hour: int,
):
    conn = _get_conn()
    conn.execute(
        """INSERT INTO activity_events
           (user_id, event_date, event_type, endpoint, bytes_transferred, hour)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, event_date, event_type, endpoint, bytes_transferred, hour),
    )
    conn.commit()
    conn.close()


def get_activity_events_for_date(event_date: str) -> List[Dict[str, Any]]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM activity_events WHERE event_date = ? ORDER BY created_at",
        (event_date,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_activity_summary(user_id: str, days: int = 7) -> List[Dict[str, Any]]:
    """Return per-day activity counts for a user (last N days)."""
    conn = _get_conn()
    rows = conn.execute(
        """
        SELECT event_date,
               SUM(CASE WHEN event_type='page_view'     THEN 1 ELSE 0 END) AS page_views,
               SUM(CASE WHEN event_type='download'      THEN 1 ELSE 0 END) AS downloads,
               SUM(CASE WHEN event_type='login_fail'    THEN 1 ELSE 0 END) AS login_fails,
               SUM(bytes_transferred) AS total_bytes
        FROM activity_events
        WHERE user_id = ?
        GROUP BY event_date
        ORDER BY event_date DESC
        LIMIT ?
        """,
        (user_id, days),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Login / network context ───────────────────────────────────────────────────

def record_login_context(user_id, ts, ip, device, category, country, city,
                         lat, lon, network_risk, signals):
    conn = _get_conn()
    conn.execute(
        """INSERT INTO login_contexts
           (user_id, ts, ip, device, category, country, city, lat, lon, network_risk, signals)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, ts, ip, device, category, country, city, lat, lon, network_risk, signals),
    )
    conn.commit()
    conn.close()


def get_login_contexts(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Most recent first."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM login_contexts WHERE user_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_events() -> Dict[str, int]:
    conn = _get_conn()
    out = {
        "log_days":       conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0],
        "activity":       conn.execute("SELECT COUNT(*) FROM activity_events").fetchone()[0],
        "login_contexts": conn.execute("SELECT COUNT(*) FROM login_contexts").fetchone()[0],
    }
    conn.close()
    return out
