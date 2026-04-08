"""
Alarm scheduler — APScheduler backed by SQLite.
Persists alarms across restarts.

Usage:
    from alarm.scheduler import AlarmScheduler
    sched = AlarmScheduler(on_alarm=my_handler)
    sched.start()
    sched.set_alarm("07:30")
    sched.cancel_alarm("07:30")
    sched.list_alarms()
"""

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

import config

log = logging.getLogger(__name__)


class AlarmScheduler:
    def __init__(self, on_alarm) -> None:
        """
        on_alarm: callable(alarm_id: str) — called when an alarm fires.
        """
        self._on_alarm = on_alarm
        jobstores = {
            "default": SQLAlchemyJobStore(url=f"sqlite:///{config.DB_PATH}")
        }
        self._scheduler = BackgroundScheduler(jobstores=jobstores)

    def start(self) -> None:
        self._scheduler.start()
        log.info("Alarm scheduler started. Loaded %d alarm(s).", len(self.list_alarms()))

    def stop(self) -> None:
        self._scheduler.shutdown(wait=False)

    def set_alarm(self, time_str: str) -> str:
        """
        Schedule a daily recurring alarm at HH:MM.
        Returns the job ID.

        Args:
            time_str: "HH:MM" (24-hour)
        """
        try:
            t = datetime.strptime(time_str, "%H:%M")
        except ValueError:
            raise ValueError(f"Invalid time format: {time_str!r}. Use HH:MM.")

        job_id = f"alarm_{t.hour:02d}{t.minute:02d}"

        # Remove existing alarm at same time if any
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)

        self._scheduler.add_job(
            func=self._fire,
            trigger="cron",
            hour=t.hour,
            minute=t.minute,
            id=job_id,
            name=f"Alarm {time_str}",
            replace_existing=True,
            misfire_grace_time=60,
        )

        log.info("Alarm set: %s (job_id=%s)", time_str, job_id)
        return job_id

    def cancel_alarm(self, time_str: str) -> bool:
        """
        Cancel a daily alarm by time string "HH:MM".
        Returns True if cancelled, False if not found.
        """
        try:
            t = datetime.strptime(time_str, "%H:%M")
        except ValueError:
            return False

        job_id = f"alarm_{t.hour:02d}{t.minute:02d}"
        job = self._scheduler.get_job(job_id)
        if job:
            self._scheduler.remove_job(job_id)
            log.info("Alarm cancelled: %s", time_str)
            return True

        log.warning("No alarm found for: %s", time_str)
        return False

    def cancel_all(self) -> None:
        """Cancel all scheduled alarms."""
        for job in self._scheduler.get_jobs():
            if job.id.startswith("alarm_"):
                self._scheduler.remove_job(job.id)
        log.info("All alarms cancelled.")

    def list_alarms(self) -> list[str]:
        """Return list of scheduled alarm times as 'HH:MM' strings."""
        alarms = []
        for job in self._scheduler.get_jobs():
            if job.id.startswith("alarm_"):
                trigger = job.trigger
                # Extract hour/minute from CronTrigger fields
                h = str(trigger.fields[5])   # hour field
                m = str(trigger.fields[6])   # minute field
                alarms.append(f"{int(h):02d}:{int(m):02d}")
        return sorted(alarms)

    def _fire(self) -> None:
        """Called by APScheduler when an alarm triggers."""
        log.info("ALARM FIRED")
        self._on_alarm()
