"""SQLite database manager for locations, email configs, jobs, history, and errors."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from src.config import DB_PATH
from src.utils.security import redact_secrets


class DatabaseManager:
    """Manages SQLite persistence for the Weather Email Agent."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS app_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS locations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    country TEXT,
                    admin1 TEXT,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    timezone TEXT NOT NULL,
                    source TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS email_configs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_email TEXT NOT NULL,
                    receiver_email TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scheduled_jobs (
                    job_id TEXT PRIMARY KEY,
                    location_id INTEGER NOT NULL,
                    recipient TEXT NOT NULL,
                    sender_email TEXT NOT NULL,
                    schedule_type TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,
                    timezone TEXT NOT NULL,
                    activity_type TEXT NOT NULL DEFAULT 'general',
                    status TEXT NOT NULL DEFAULT 'scheduled',
                    last_execution TEXT,
                    next_execution TEXT,
                    last_delivery_status TEXT,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (location_id) REFERENCES locations(id)
                );

                CREATE TABLE IF NOT EXISTS delivery_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    recipient TEXT NOT NULL,
                    location_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    subject TEXT,
                    error_message TEXT,
                    delivered_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS error_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component TEXT NOT NULL,
                    job_id TEXT,
                    error_message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    # --- App Config ---
    def set_config(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_config (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, self._now_iso()),
            )

    def get_config(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM app_config WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    # --- Locations ---
    def save_location(
        self,
        name: str,
        latitude: float,
        longitude: float,
        timezone_name: str,
        country: str = "",
        admin1: str = "",
        source: str = "geocoding",
        set_active: bool = True,
    ) -> int:
        with self._connect() as conn:
            if set_active:
                conn.execute("UPDATE locations SET is_active = 0")
            cur = conn.execute(
                """
                INSERT INTO locations (name, country, admin1, latitude, longitude, timezone, source, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    country,
                    admin1,
                    float(latitude),
                    float(longitude),
                    timezone_name,
                    source,
                    1 if set_active else 0,
                    self._now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def get_active_location(self) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM locations WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def get_location_by_id(self, location_id: int) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM locations WHERE id = ?", (location_id,)
            ).fetchone()
            return dict(row) if row else None

    # --- Email Configs ---
    def save_email_config(self, sender_email: str, receiver_email: str) -> int:
        with self._connect() as conn:
            conn.execute("UPDATE email_configs SET is_active = 0")
            cur = conn.execute(
                """
                INSERT INTO email_configs (sender_email, receiver_email, is_active, updated_at)
                VALUES (?, ?, 1, ?)
                """,
                (sender_email.strip(), receiver_email.strip(), self._now_iso()),
            )
            return int(cur.lastrowid)

    def get_active_email_config(self) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM email_configs WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    # --- Scheduled Jobs ---
    def save_scheduled_job(
        self,
        job_id: str,
        location_id: int,
        recipient: str,
        sender_email: str,
        schedule_type: str,
        scheduled_time: str,
        timezone_name: str,
        next_execution: Optional[str],
        activity_type: str = "general",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scheduled_jobs (
                    job_id, location_id, recipient, sender_email, schedule_type,
                    scheduled_time, timezone, activity_type, status, next_execution, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status = 'scheduled',
                    next_execution = excluded.next_execution
                """,
                (
                    job_id,
                    location_id,
                    recipient,
                    sender_email,
                    schedule_type,
                    scheduled_time,
                    timezone_name,
                    activity_type,
                    next_execution,
                    self._now_iso(),
                ),
            )

    def get_scheduled_job(self, job_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM scheduled_jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_scheduled_jobs(self, include_cancelled: bool = False) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if include_cancelled:
                rows = conn.execute(
                    "SELECT * FROM scheduled_jobs ORDER BY created_at DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM scheduled_jobs WHERE status = 'scheduled' ORDER BY created_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def update_job_execution(
        self,
        job_id: str,
        last_execution: str,
        next_execution: Optional[str],
        delivery_status: str,
        error_message: Optional[str] = None,
        status: Optional[str] = None,
    ) -> None:
        safe_error = redact_secrets(error_message) if error_message else None
        with self._connect() as conn:
            if status:
                conn.execute(
                    """
                    UPDATE scheduled_jobs
                    SET last_execution = ?, next_execution = ?, last_delivery_status = ?,
                        last_error = ?, status = ?
                    WHERE job_id = ?
                    """,
                    (
                        last_execution,
                        next_execution,
                        delivery_status,
                        safe_error,
                        status,
                        job_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE scheduled_jobs
                    SET last_execution = ?, next_execution = ?, last_delivery_status = ?,
                        last_error = ?
                    WHERE job_id = ?
                    """,
                    (last_execution, next_execution, delivery_status, safe_error, job_id),
                )

    def cancel_scheduled_job(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE scheduled_jobs SET status = 'cancelled', next_execution = NULL WHERE job_id = ?",
                (job_id,),
            )

    # --- Delivery History ---
    def record_delivery(
        self,
        recipient: str,
        location_name: str,
        status: str,
        subject: str = "",
        job_id: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> int:
        safe_error = redact_secrets(error_message) if error_message else None
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO delivery_history (job_id, recipient, location_name, status, subject, error_message, delivered_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    recipient,
                    location_name,
                    status,
                    subject,
                    safe_error,
                    self._now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def get_delivery_history(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM delivery_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Error Records ---
    def record_error(
        self, component: str, error_message: str, job_id: Optional[str] = None
    ) -> int:
        safe_error = redact_secrets(error_message)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO error_records (component, job_id, error_message, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (component, job_id, safe_error, self._now_iso()),
            )
            return int(cur.lastrowid)
