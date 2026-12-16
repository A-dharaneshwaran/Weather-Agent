"""Tests for JobManager (one-time, daily, persistence, cancellation, duplicates)."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest

from src.database.db_manager import DatabaseManager
from src.scheduler.job_manager import JobManager


def test_scheduler_one_time_daily_persistence_and_cancel(tmp_path):
    db_path = tmp_path / "test_agent.db"
    sched_path = tmp_path / "test_sched.db"
    db = DatabaseManager(db_path)
    loc_id = db.save_location("Coimbatore", 11.0018, 76.9947, "Asia/Kolkata")

    jm = JobManager(db=db, scheduler_db_path=sched_path)
    jm.start()
    try:
        future_dt = datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(days=1)
        date_str = future_dt.strftime("%Y-%m-%d")
        time_str = future_dt.strftime("%H:%M")

        job1 = jm.schedule_one_time(
            loc_id, "sender@gmail.com", "recv@example.com", date_str, time_str, "Asia/Kolkata"
        )
        assert job1.startswith("once_")

        # Duplicate prevention
        with pytest.raises(ValueError):
            jm.schedule_one_time(
                loc_id, "sender@gmail.com", "recv@example.com", date_str, time_str, "Asia/Kolkata"
            )

        job2 = jm.schedule_daily(
            loc_id, "sender@gmail.com", "recv@example.com", "07:30", "Asia/Kolkata"
        )
        assert job2.startswith("daily_")

        jobs = jm.list_jobs()
        assert len(jobs) == 2
    finally:
        jm.shutdown()

    # Restart recovery
    jm2 = JobManager(db=db, scheduler_db_path=sched_path)
    jm2.start()
    try:
        recovered = jm2.list_jobs()
        assert len(recovered) == 2
        assert jm2.cancel_job(job1) is True
        assert len(jm2.list_jobs()) == 1
    finally:
        jm2.shutdown()
