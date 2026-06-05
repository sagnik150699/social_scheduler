"""Tests for the SQLite post queue: add -> list-due -> atomic status transition.

Runs entirely against a temp SQLite file; no network or browser.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from social_scheduler.core.models import PostStatus
from social_scheduler.core.queue import PostQueue

NOW = datetime(2026, 6, 5, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def queue(tmp_path) -> PostQueue:
    return PostQueue(tmp_path / "poster.sqlite")


def _add(queue: PostQueue, *, when: datetime, media: str = "media/v.mp4", **kw) -> "object":
    return queue.add(platforms=["youtube"], media_path=media, scheduled_time=when, **kw)


# ── add ───────────────────────────────────────────────────────────────────────────────────────
def test_add_assigns_id_and_defaults(queue):
    post = _add(queue, when=NOW, title="hello", caption="world", thumbnail_path="t.jpg")

    assert post.id is not None
    assert post.status is PostStatus.PENDING
    assert post.attempts == 0
    assert post.last_error is None
    assert post.posted_at is None
    assert post.platforms == ["youtube"]
    assert post.title == "hello"
    assert post.thumbnail_path == "t.jpg"
    assert post.created_at.tzinfo is not None


def test_get_returns_persisted_post(queue):
    post = _add(queue, when=NOW)
    fetched = queue.get(post.id)
    assert fetched is not None
    assert fetched.id == post.id
    assert queue.get(999_999) is None


def test_scheduled_time_roundtrips_as_utc(queue):
    # A non-UTC aware time must come back as the equivalent tz-aware UTC instant.
    eastern = timezone(timedelta(hours=-4))
    when = datetime(2026, 6, 5, 8, 0, tzinfo=eastern)  # == 12:00Z
    post = _add(queue, when=when)

    fetched = queue.get(post.id)
    assert fetched.scheduled_time.tzinfo is not None
    assert fetched.scheduled_time == when
    assert fetched.scheduled_time == NOW


# ── list / list_due ───────────────────────────────────────────────────────────────────────────
def test_list_due_returns_overdue_oldest_first(queue):
    older = _add(queue, when=NOW - timedelta(hours=2), media="a")
    newer = _add(queue, when=NOW - timedelta(hours=1), media="b")
    _future = _add(queue, when=NOW + timedelta(hours=1), media="c")

    due = queue.list_due(now=NOW)
    assert [p.id for p in due] == [older.id, newer.id]


def test_list_due_is_inclusive_of_exact_now(queue):
    exact = _add(queue, when=NOW)
    assert [p.id for p in queue.list_due(now=NOW)] == [exact.id]


def test_list_filters_by_status(queue):
    a = _add(queue, when=NOW - timedelta(hours=1))
    b = _add(queue, when=NOW - timedelta(hours=2))
    queue.claim(b.id)  # b -> POSTING

    pending = queue.list(status=PostStatus.PENDING)
    assert [p.id for p in pending] == [a.id]
    assert {p.id for p in queue.list()} == {a.id, b.id}


def test_get_next_due_returns_single_oldest(queue):
    _add(queue, when=NOW - timedelta(hours=1), media="b")
    oldest = _add(queue, when=NOW - timedelta(hours=3), media="a")
    nxt = queue.get_next_due(now=NOW)
    assert nxt.id == oldest.id


# ── atomic status transition (idempotency guard) ──────────────────────────────────────────────
def test_claim_succeeds_once_then_fails(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))

    assert queue.claim(post.id) is True
    # Second claim loses the race: row is no longer PENDING.
    assert queue.claim(post.id) is False
    assert queue.get(post.id).status is PostStatus.POSTING


def test_claimed_post_drops_out_of_list_due(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    queue.claim(post.id)
    assert queue.list_due(now=NOW) == []


def test_transition_rejects_wrong_expected_state(queue):
    post = _add(queue, when=NOW)
    # Post is PENDING, not POSTING, so this transition must not fire.
    assert queue.mark_posted(post.id) is False
    assert queue.get(post.id).status is PostStatus.PENDING


def test_mark_posted_sets_posted_at_and_external_id(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    assert queue.claim(post.id) is True
    assert queue.mark_posted(post.id, external_post_id="yt-123") is True

    done = queue.get(post.id)
    assert done.status is PostStatus.POSTED
    assert done.external_post_id == "yt-123"
    assert done.posted_at is not None
    assert done.posted_at.tzinfo is not None


def test_mark_failed_records_error_and_increments_attempts(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    queue.claim(post.id)
    assert queue.mark_failed(post.id, "selector broke") is True

    failed = queue.get(post.id)
    assert failed.status is PostStatus.FAILED
    assert failed.last_error == "selector broke"
    assert failed.attempts == 1


def test_failed_post_can_be_requeued(queue):
    post = _add(queue, when=NOW - timedelta(hours=1))
    queue.claim(post.id)
    queue.mark_failed(post.id, "boom")
    assert queue.reset_to_pending(post.id) is True
    assert queue.get(post.id).status is PostStatus.PENDING
    # Attempt count is preserved across the retry.
    assert queue.get(post.id).attempts == 1
