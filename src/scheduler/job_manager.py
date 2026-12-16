"""APScheduler 3.x job manager for one-time and recurring daily weather emails."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from src.config import AppConfig, DB_PATH, SCHEDULER_DB_PATH
from src.database.db_manager import DatabaseManager
from src.scheduler.job_store import create_job_store
from src.services.air_quality_service import AirQualityService
from src.services.ai_service import AIService
from src.services.email_service import EmailService
from src.services.recommendation_service import RecommendationEngine
from src.services.report_service import ReportService
from src.services.weather_service import WeatherService
from src.utils.logger import get_logger
from src.utils.security import redact_secrets


def execute_weather_email_job(
    job_id: str,
    location_id: int,
    sender_email: str,
    receiver_email: str,
    activity_type: str = "general",
    db_path_str: str = str(DB_PATH),
) -> None:
    """Stable, importable job function executed by APScheduler at delivery time."""
    logger = get_logger()
    db = DatabaseManager(Path(db_path_str))
    config = AppConfig()
    now_utc = datetime.now(timezone.utc).isoformat()

    location = db.get_location_by_id(location_id)
    if not location:
        msg = f"Location ID {location_id} not found for job {job_id}."
        logger.error(msg)
        db.record_error("scheduler", msg, job_id=job_id)
        db.record_delivery(receiver_email, "Unknown", "failed", job_id=job_id, error_message=msg)
        return

    loc_name = location["name"]
    try:
        weather_svc = WeatherService(config)
        aq_svc = AirQualityService(config)
        rec_engine = RecommendationEngine()
        ai_svc = AIService(config)
        report_svc = ReportService()
        email_svc = EmailService(config)

        weather = weather_svc.fetch_weather(
            location["latitude"], location["longitude"], location["timezone"]
        )
        air_quality = aq_svc.fetch_air_quality(
            location["latitude"], location["longitude"], location["timezone"]
        )
        rec = rec_engine.recommend_best_windows(
            weather["hourly_next_12"], activity=activity_type, air_quality=air_quality
        )
        ai_briefing = ai_svc.generate_briefing(loc_name, weather, air_quality, rec)
        rendered = report_svc.render(
            location, weather, air_quality, ai_briefing, config.groq_model
        )

        ok, status_msg = email_svc.send_email(
            sender_email=sender_email,
            receiver_email=receiver_email,
            subject=rendered["subject"],
            html_body=rendered["html_body"],
            text_body=rendered["text_body"],
        )

        delivery_status = "sent" if ok else "failed"
        db.record_delivery(
            recipient=receiver_email,
            location_name=loc_name,
            status=delivery_status,
            subject=rendered["subject"],
            job_id=job_id,
            error_message=None if ok else status_msg,
        )
        db.update_job_execution(
            job_id=job_id,
            last_execution=now_utc,
            next_execution=None,
            delivery_status=delivery_status,
            error_message=None if ok else status_msg,
        )
        if ok:
            logger.info("Scheduled job %s delivered to %s.", job_id, receiver_email)
        else:
            logger.error("Scheduled job %s failed: %s", job_id, status_msg)
    except Exception as exc:
        safe_err = redact_secrets(str(exc), [config.groq_api_key])
        logger.exception("Scheduled job %s raised exception: %s", job_id, safe_err)
        db.record_error("scheduler", safe_err, job_id=job_id)
        db.record_delivery(
            recipient=receiver_email,
            location_name=loc_name,
            status="failed",
            job_id=job_id,
            error_message=safe_err,
        )
        db.update_job_execution(
            job_id=job_id,
            last_execution=now_utc,
            next_execution=None,
            delivery_status="failed",
            error_message=safe_err,
        )


class JobManager:
    """Manages APScheduler lifecycle, one-time jobs, and daily recurring jobs."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        scheduler_db_path: Path = SCHEDULER_DB_PATH,
    ) -> None:
        self.db = db or DatabaseManager()
        self.scheduler_db_path = Path(scheduler_db_path)
        jobstores = {"default": create_job_store(self.scheduler_db_path)}
        self.scheduler = BackgroundScheduler(
            jobstores=jobstores,
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,
            },
        )

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.start()

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def schedule_one_time(
        self,
        location_id: int,
        sender_email: str,
        receiver_email: str,
        run_date_str: str,
        run_time_str: str,
        timezone_name: str,
        activity_type: str = "general",
    ) -> str:
        """Schedule a one-time weather email at YYYY-MM-DD HH:MM in timezone_name."""
        tz = ZoneInfo(timezone_name)
        run_dt = datetime.strptime(f"{run_date_str} {run_time_str}", "%Y-%m-%d %H:%M").replace(
            tzinfo=tz
        )
        if run_dt <= datetime.now(tz):
            raise ValueError("Scheduled date/time must be in the future.")

        # Duplicate prevention
        for existing in self.db.list_scheduled_jobs():
            if (
                existing["schedule_type"] == "one_time"
                and existing["recipient"] == receiver_email
                and existing["scheduled_time"] == f"{run_date_str} {run_time_str}"
                and existing["timezone"] == timezone_name
            ):
                raise ValueError("A one-time job for this recipient and time already exists.")

        job_id = f"once_{uuid.uuid4().hex[:10]}"
        trigger = DateTrigger(run_date=run_dt)
        job = self.scheduler.add_job(
            execute_weather_email_job,
            trigger=trigger,
            id=job_id,
            replace_existing=False,
            kwargs={
                "job_id": job_id,
                "location_id": location_id,
                "sender_email": sender_email,
                "receiver_email": receiver_email,
                "activity_type": activity_type,
                "db_path_str": str(self.db.db_path),
            },
        )
        next_run = job.next_run_time.isoformat() if job.next_run_time else run_dt.isoformat()
        self.db.save_scheduled_job(
            job_id=job_id,
            location_id=location_id,
            recipient=receiver_email,
            sender_email=sender_email,
            schedule_type="one_time",
            scheduled_time=f"{run_date_str} {run_time_str}",
            timezone_name=timezone_name,
            next_execution=next_run,
            activity_type=activity_type,
        )
        return job_id

    def schedule_daily(
        self,
        location_id: int,
        sender_email: str,
        receiver_email: str,
        run_time_str: str,
        timezone_name: str,
        activity_type: str = "general",
    ) -> str:
        """Schedule a recurring daily weather email at HH:MM in timezone_name."""
        hour, minute = map(int, run_time_str.split(":"))
        tz = ZoneInfo(timezone_name)

        for existing in self.db.list_scheduled_jobs():
            if (
                existing["schedule_type"] == "daily"
                and existing["recipient"] == receiver_email
                and existing["scheduled_time"] == run_time_str
                and existing["timezone"] == timezone_name
            ):
                raise ValueError("A daily job for this recipient and time already exists.")

        job_id = f"daily_{uuid.uuid4().hex[:10]}"
        trigger = CronTrigger(hour=hour, minute=minute, timezone=tz)
        job = self.scheduler.add_job(
            execute_weather_email_job,
            trigger=trigger,
            id=job_id,
            replace_existing=False,
            kwargs={
                "job_id": job_id,
                "location_id": location_id,
                "sender_email": sender_email,
                "receiver_email": receiver_email,
                "activity_type": activity_type,
                "db_path_str": str(self.db.db_path),
            },
        )
        next_run = job.next_run_time.isoformat() if job.next_run_time else None
        self.db.save_scheduled_job(
            job_id=job_id,
            location_id=location_id,
            recipient=receiver_email,
            sender_email=sender_email,
            schedule_type="daily",
            scheduled_time=run_time_str,
            timezone_name=timezone_name,
            next_execution=next_run,
            activity_type=activity_type,
        )
        return job_id

    def list_jobs(self) -> list[dict[str, Any]]:
        """Return scheduled jobs enriched with live APScheduler next_run_time."""
        rows = self.db.list_scheduled_jobs()
        for row in rows:
            ap_job = self.scheduler.get_job(row["job_id"])
            if ap_job and ap_job.next_run_time:
                row["next_execution"] = ap_job.next_run_time.isoformat()
        return rows

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a scheduled job in both APScheduler and SQLite."""
        existing = self.db.get_scheduled_job(job_id)
        if not existing:
            return False
        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass
        self.db.cancel_scheduled_job(job_id)
        return True
