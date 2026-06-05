"""Data models for the post queue.

A *post* is one unit of pre-made content (a video/image + title + caption + optional thumbnail)
scheduled to publish to one or more platforms at ``scheduled_time``. It moves through a small
status lifecycle:

    PENDING ──claim──▶ POSTING ──success──▶ POSTED
                          └────failure────▶ FAILED

All datetimes are stored and returned as **tz-aware UTC**. SQLite has no native timezone support,
so :class:`UTCDateTime` normalizes everything to UTC on the way in and re-attaches UTC on the way
out — this keeps the catch-up sweep's ``scheduled_time <= now`` comparison correct (CLAUDE.md §4).
"""

from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Integer, String, Text, TypeDecorator
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class PostStatus(enum.Enum):
    """Lifecycle states for a queued post."""

    PENDING = "PENDING"
    POSTING = "POSTING"
    POSTED = "POSTED"
    FAILED = "FAILED"


def utcnow() -> datetime:
    """Current time as a tz-aware UTC datetime."""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """A ``DateTime`` that always stores/returns tz-aware UTC.

    Naive inputs are assumed to already be UTC; aware inputs are converted. On read, values come
    back from SQLite as naive wall-clock UTC, so we re-attach :data:`timezone.utc`.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):  # noqa: ANN001
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect):  # noqa: ANN001
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class Post(Base):
    """One scheduled post and its publishing state."""

    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # One logical post may target several platforms ("youtube", "linkedin", "instagram").
    platforms: Mapped[list[str]] = mapped_column(JSON, default=list)

    media_path: Mapped[str] = mapped_column(String(1024))
    thumbnail_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    title: Mapped[str] = mapped_column(String(512), default="")
    caption: Mapped[str] = mapped_column(Text, default="")

    scheduled_time: Mapped[datetime] = mapped_column(UTCDateTime)

    status: Mapped[PostStatus] = mapped_column(
        SAEnum(PostStatus), default=PostStatus.PENDING, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    posted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    external_post_id: Mapped[str | None] = mapped_column(String(256), nullable=True)

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"Post(id={self.id!r}, platforms={self.platforms!r}, "
            f"status={self.status.name if self.status else None}, "
            f"scheduled_time={self.scheduled_time!r})"
        )
