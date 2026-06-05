"""Tests for the publishing engine + catch-up sweep (T2).

The headline scenario (TASKS.md T2 "Done when"): an overdue post survives a restart and the
catch-up sweep publishes it **exactly once**. Everything runs against a temp SQLite file with a
fake connector — no network, no browser.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from social_scheduler.core.engine import (
    LoggingConnector,
    Outcome,
    PostEngine,
    PublishResult,
)
from social_scheduler.core.models import PostStatus
from social_scheduler.core.queue import PostQueue

NOW = datetime(2026, 6, 5, 12, 0, tzinfo=timezone.utc)


class CountingConnector:
    """Records every publish so tests can assert a post is published exactly once."""

    def __init__(self, *, ok: bool = True, error: str | None = None, raises: bool = False) -> None:
        self.ok = ok
        self.error = error
        self.raises = raises
        self.published_ids: list[int] = []

    def publish(self, post) -> PublishResult:
        self.published_ids.append(post.id)
        if self.raises:
            raise RuntimeError("selector not found")
        return PublishResult(ok=self.ok, external_post_id=f"ext-{post.id}", error=self.error)

    @property
    def count(self) -> int:
        return len(self.published_ids)


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "poster.sqlite"


@pytest.fixture
def queue(db_path) -> PostQueue:
    return PostQueue(db_path)


def _add(queue: PostQueue, *, when: datetime, **kw):
    return queue.add(platforms=["youtube"], media_path="media/v.mp4", scheduled_time=when, **kw)


# ── single post lifecycle ──────────────────────────────────────────────────────────────────────
def test_publish_post_marks_posted_with_external_id(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    conn = CountingConnector()
    engine = PostEngine(queue, conn)

    result = engine.publish_post(post.id)

    assert result.outcome is Outcome.PUBLISHED
    assert result.published is True
    assert result.external_post_id == f"ext-{post.id}"
    done = queue.get(post.id)
    assert done.status is PostStatus.POSTED
    assert done.external_post_id == f"ext-{post.id}"
    assert done.posted_at is not None


def test_publish_post_is_idempotent_within_a_process(queue):
    # Two publish attempts for the same post (e.g. scheduler + catch-up racing) → published once.
    post = _add(queue, when=NOW - timedelta(hours=1))
    conn = CountingConnector()
    engine = PostEngine(queue, conn)

    first = engine.publish_post(post.id)
    second = engine.publish_post(post.id)

    assert first.outcome is Outcome.PUBLISHED
    assert second.outcome is Outcome.SKIPPED
    assert conn.count == 1


def test_connector_failure_marks_failed_and_records_error(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    conn = CountingConnector(ok=False, error="API rejected upload")
    engine = PostEngine(queue, conn)

    result = engine.publish_post(post.id)

    assert result.outcome is Outcome.FAILED
    failed = queue.get(post.id)
    assert failed.status is PostStatus.FAILED
    assert failed.last_error == "API rejected upload"
    assert failed.attempts == 1


def test_connector_exception_is_caught_and_marks_failed(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    conn = CountingConnector(raises=True)
    engine = PostEngine(queue, conn)

    result = engine.publish_post(post.id)

    assert result.outcome is Outcome.FAILED
    failed = queue.get(post.id)
    assert failed.status is PostStatus.FAILED
    assert "selector not found" in failed.last_error
    assert failed.attempts == 1


# ── catch-up sweep ───────────────────────────────────────────────────────────────────────────--
def test_catchup_publishes_overdue_oldest_first(queue):
    older = _add(queue, when=NOW - timedelta(hours=3))
    newer = _add(queue, when=NOW - timedelta(hours=1))
    future = _add(queue, when=NOW + timedelta(hours=1))
    conn = CountingConnector()
    engine = PostEngine(queue, conn)

    outcomes = engine.run_catchup(now=NOW)

    assert [o.post_id for o in outcomes] == [older.id, newer.id]
    assert all(o.published for o in outcomes)
    # Future post untouched.
    assert queue.get(future.id).status is PostStatus.PENDING
    # Oldest published first.
    assert conn.published_ids == [older.id, newer.id]


def test_catchup_after_restart_publishes_exactly_once(db_path):
    # Arrange: one overdue post written by a "previous run".
    setup_queue = PostQueue(db_path)
    post = setup_queue.add(
        platforms=["youtube"],
        media_path="media/v.mp4",
        scheduled_time=NOW - timedelta(hours=2),
    )
    conn = CountingConnector()  # shared across both runs to count total publishes

    # First boot: catch-up publishes the overdue post.
    engine1 = PostEngine(PostQueue(db_path), conn)
    first = engine1.run_catchup(now=NOW)
    assert [o.post_id for o in first] == [post.id]
    assert conn.count == 1
    assert PostQueue(db_path).get(post.id).status is PostStatus.POSTED

    # Simulate a restart: brand-new engine + queue over the SAME database.
    engine2 = PostEngine(PostQueue(db_path), conn)
    second = engine2.run_catchup(now=NOW + timedelta(hours=1))

    # Nothing due anymore; the post is NOT published a second time.
    assert second == []
    assert conn.count == 1


def test_catchup_with_nothing_due_is_noop(queue):
    _add(queue, when=NOW + timedelta(hours=1))
    engine = PostEngine(queue, CountingConnector())
    assert engine.run_catchup(now=NOW) == []


# ── default connector ────────────────────────────────────────────────────────────────────────--
def test_default_logging_connector_publishes_without_network(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    engine = PostEngine(queue)  # defaults to LoggingConnector
    assert isinstance(engine.connector, LoggingConnector)

    result = engine.publish_post(post.id)

    assert result.outcome is Outcome.PUBLISHED
    assert queue.get(post.id).status is PostStatus.POSTED
