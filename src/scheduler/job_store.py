"""APScheduler 3.x SQLite job store factory."""

from __future__ import annotations

from pathlib import Path
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from src.config import SCHEDULER_DB_PATH


def create_job_store(db_path: Path = SCHEDULER_DB_PATH) -> SQLAlchemyJobStore:
    """Create a persistent SQLite-backed APScheduler job store."""
    resolved = Path(db_path).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return SQLAlchemyJobStore(url=f"sqlite:///{resolved}")
