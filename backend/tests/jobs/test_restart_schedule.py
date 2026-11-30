"""Real APScheduler startup restores persisted deadlines without replay storms."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app import models, scheduler, tasks
from app.job_time import as_utc

@pytest.mark.asyncio
@pytest.mark.parametrize('saved', ['future', 'overdue', 'last_only', 'new', 'disabled'])
async def test_restart_restores_saved_schedule(sessions, monkeypatch, saved):
    now = datetime.now(timezone.utc)
    future = now + timedelta(hours=2)
    if saved != 'new':
        with sessions() as db:
            db.add(models.JobSchedule(job_name='sync_from_booklore', interval_seconds=86400, is_enabled=saved!='disabled', next_execution=future if saved in ('future','disabled') else (now-timedelta(days=1) if saved=='overdue' else None), last_execution=now-timedelta(days=2)))
            db.commit()
    sched = AsyncIOScheduler(timezone='UTC')
    sched.start(paused=True)
    monkeypatch.setattr(scheduler, 'scheduler', sched)
    monkeypatch.setattr(scheduler, 'JOB_DEFINITIONS', {'sync_from_booklore': {'default_interval':86400}})
    workload = AsyncMock()
    monkeypatch.setattr(tasks, 'sync_from_booklore', workload)
    try:
        await scheduler.initialize_jobs()
        job = sched.get_job('sync_from_booklore')
        if saved == 'disabled':
            assert job is None
            return
        next_run = as_utc(job.next_run_time)
        if saved == 'future':
            assert next_run == future
        elif saved in ('overdue','last_only'):
            assert now <= next_run <= datetime.now(timezone.utc)+timedelta(seconds=1)
        else:
            assert abs((next_run-now).total_seconds()-86400) < 2
        with sessions() as db:
            record = db.query(models.JobSchedule).one()
            assert as_utc(record.next_execution) == next_run
            assert record.interval_seconds == 86400
        workload.assert_not_awaited()
    finally:
        sched.shutdown(wait=False)
