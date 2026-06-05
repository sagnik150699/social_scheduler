"""Tests for the APScheduler wrapper (T2): persistent jobstore + misfire handling.

No jobs are actually fired (the scheduler is started **paused**); we assert wiring and that a
scheduled job survives a simulated restart by reopening the same SQLite jobstore. No network/browser.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from social_scheduler.core.models import PostStatus
from social_scheduler.core.queue import PostQueue
from social_scheduler.core.scheduler import PostScheduler

# Base scheduler test run-dates on the REAL clock and keep them in the future: these tests assert
# wiring/persistence, not firing, so a one-shot job must never come due (which would race the
# paused scheduler's shutdown). "Overdue" behavior is covered by the engine/catch-up tests instead.
NOW = datetime.now(timezone.utc) + timedelta(days=1)


@pytest.fixture
def queue(tmp_path) -> PostQueue:
    return PostQueue(tmp_path / "poster.sqlite")


@pytest.fixture
def jobstore(tmp_path):
    return tmp_path / "jobstore.sqlite"


def _add(queue: PostQueue, *, when: datetime):
    return queue.add(platforms=["youtube"], media_path="media/v.mp4", scheduled_time=when)


# ── misfire mapping ──────────────────────────────────────────────────────────────────────────--
@pytest.mark.parametrize(
    "configured, expected",
    [(0, None), (None, None), (120, 120), (1, 1)],
)
def test_misfire_seconds_maps_to_grace_time(jobstore, configured, expected):
    # 0 / None both mean "always run an overdue job"; a positive value is a real grace window.
    sched = PostScheduler(jobstore_path=jobstore, misfire_grace_seconds=configured)
    assert sched._misfire_grace_time == expected


def test_scheduled_job_carries_always_run_misfire_by_default(queue, jobstore):
    post = _add(queue, when=NOW)
    sched = PostScheduler(jobstore_path=jobstore)  # default misfire = always run
    sched.start(paused=True)
    try:
        sched.schedule_post(post)
        assert sched.get_job(post.id).misfire_grace_time is None
    finally:
        sched.shutdown()


# ── persistence across restart ─────────────────────────────────────────────────────────────────
def test_job_survives_restart_via_persistent_jobstore(queue, jobstore):
    post = _add(queue, when=NOW + timedelta(days=1))

    first = PostScheduler(jobstore_path=jobstore)
    first.start(paused=True)
    first.schedule_post(post)
    assert first.get_job(post.id) is not None
    first.shutdown()  # disposes the jobstore engine (releases the SQLite file on Windows)

    # "Reboot": a brand-new scheduler over the same jobstore file still has the job.
    second = PostScheduler(jobstore_path=jobstore)
    second.start(paused=True)
    try:
        job = second.get_job(post.id)
        assert job is not None
        assert post.id in job.args  # the post id we need to publish is preserved
    finally:
        second.shutdown()


def test_schedule_post_replaces_existing_job(queue, jobstore):
    post = _add(queue, when=NOW + timedelta(hours=1))
    sched = PostScheduler(jobstore_path=jobstore)
    sched.start(paused=True)
    try:
        sched.schedule_post(post)
        sched.schedule_post(post)  # reschedule, must not duplicate
        assert len(sched.get_jobs()) == 1
    finally:
        sched.shutdown()


def test_unschedule_removes_job(queue, jobstore):
    post = _add(queue, when=NOW + timedelta(hours=1))
    sched = PostScheduler(jobstore_path=jobstore)
    sched.start(paused=True)
    try:
        sched.schedule_post(post)
        sched.unschedule_post(post.id)
        assert sched.get_job(post.id) is None
    finally:
        sched.shutdown()


# ── schedule_pending ─────────────────────────────────────────────────────────────────────────--
def test_schedule_pending_only_schedules_pending_posts(queue, jobstore):
    p1 = _add(queue, when=NOW + timedelta(hours=1))
    p2 = _add(queue, when=NOW + timedelta(hours=2))
    done = _add(queue, when=NOW + timedelta(hours=3))
    queue.claim(done.id)
    queue.mark_posted(done.id)  # done is POSTED, must be skipped

    sched = PostScheduler(jobstore_path=jobstore)
    sched.start(paused=True)
    try:
        job_ids = sched.schedule_pending(queue)
        assert len(job_ids) == 2
        scheduled = {j.id for j in sched.get_jobs()}
        assert scheduled == {f"post:{p1.id}", f"post:{p2.id}"}
        assert f"post:{done.id}" not in scheduled
    finally:
        sched.shutdown()


# ── from_config ──────────────────────────────────────────────────────────────────────────────--
def test_from_config_reads_timezone_and_misfire(tmp_path):
    settings = {
        "paths": {"data_dir": str(tmp_path)},  # absolute → written under tmp, not the repo
        "scheduler": {"timezone": "UTC", "misfire_grace_seconds": 0},
    }
    sched = PostScheduler.from_config(settings)
    assert sched._misfire_grace_time is None
    assert (tmp_path / "jobstore.sqlite").parent.exists()
