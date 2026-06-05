"""SQLite-backed post queue.

CRUD over :class:`~social_scheduler.core.models.Post` plus the **atomic status transition** that
backs the idempotency guard (CLAUDE.md §4): a post can only be claimed for publishing once, because
``PENDING -> POSTING`` is a single conditional UPDATE that no concurrent caller can win twice.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import sessionmaker

from .models import Base, Post, PostStatus, utcnow

# Sentinel so transition helpers can distinguish "leave column unchanged" from "set it to None".
_UNSET: Any = object()


class PostQueue:
    """Thin persistence layer over the ``posts`` table.

    Accepts a filesystem path (a SQLite file is created, parent dirs included) or a full SQLAlchemy
    URL. Use :meth:`from_config` to take the path from ``config/settings.yaml``.
    """

    def __init__(self, db_path: str | Path, *, echo: bool = False) -> None:
        self._engine = create_engine(self._to_url(db_path), echo=echo, future=True)
        self._Session = sessionmaker(bind=self._engine, expire_on_commit=False, future=True)
        Base.metadata.create_all(self._engine)

    @classmethod
    def from_config(cls, settings: dict[str, Any] | None = None, **kwargs: Any) -> "PostQueue":
        from . import config

        if settings is None:
            settings = config.load_settings()
        return cls(config.get_db_path(settings), **kwargs)

    @staticmethod
    def _to_url(db_path: str | Path) -> str:
        text = str(db_path)
        if "://" in text:  # already a SQLAlchemy URL
            return text
        if text == ":memory:":
            return "sqlite:///:memory:"
        path = Path(db_path)
        if path.parent and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path}"

    # ── create ────────────────────────────────────────────────────────────────────────────────
    def add(
        self,
        *,
        platforms: Iterable[str],
        media_path: str | Path,
        scheduled_time: datetime,
        title: str = "",
        caption: str = "",
        thumbnail_path: str | Path | None = None,
        status: PostStatus = PostStatus.PENDING,
        external_post_id: str | None = None,
    ) -> Post:
        """Insert a new post and return it (with ``id`` populated)."""
        post = Post(
            platforms=list(platforms),
            media_path=str(media_path),
            thumbnail_path=str(thumbnail_path) if thumbnail_path is not None else None,
            title=title,
            caption=caption,
            scheduled_time=scheduled_time,
            status=status,
            external_post_id=external_post_id,
        )
        with self._Session() as session:
            session.add(post)
            session.commit()
            return post

    # ── read ──────────────────────────────────────────────────────────────────────────────────
    def get(self, post_id: int) -> Post | None:
        with self._Session() as session:
            return session.get(Post, post_id)

    def list(self, status: PostStatus | None = None) -> list[Post]:
        """All posts, optionally filtered by status, oldest scheduled first."""
        stmt = select(Post)
        if status is not None:
            stmt = stmt.where(Post.status == status)
        stmt = stmt.order_by(Post.scheduled_time.asc(), Post.id.asc())
        with self._Session() as session:
            return list(session.scalars(stmt))

    def list_due(
        self, now: datetime | None = None, *, status: PostStatus = PostStatus.PENDING
    ) -> list[Post]:
        """Posts of ``status`` whose ``scheduled_time <= now``, oldest first (catch-up order)."""
        now = now or utcnow()
        stmt = (
            select(Post)
            .where(Post.status == status, Post.scheduled_time <= now)
            .order_by(Post.scheduled_time.asc(), Post.id.asc())
        )
        with self._Session() as session:
            return list(session.scalars(stmt))

    def get_next_due(self, now: datetime | None = None) -> Post | None:
        """The single oldest due PENDING post, or ``None``."""
        now = now or utcnow()
        stmt = (
            select(Post)
            .where(Post.status == PostStatus.PENDING, Post.scheduled_time <= now)
            .order_by(Post.scheduled_time.asc(), Post.id.asc())
            .limit(1)
        )
        with self._Session() as session:
            return session.scalars(stmt).first()

    # ── update ────────────────────────────────────────────────────────────────────────────────
    def transition_status(
        self,
        post_id: int,
        expected: PostStatus,
        new: PostStatus,
        *,
        last_error: str | None = _UNSET,
        posted_at: datetime | None = _UNSET,
        external_post_id: str | None = _UNSET,
        increment_attempts: bool = False,
    ) -> bool:
        """Atomically move a post from ``expected`` to ``new``.

        Returns ``True`` if this call performed the transition, ``False`` if the row was not in
        ``expected`` state (already claimed/moved). This conditional UPDATE is the idempotency
        guard that prevents double-publishing.
        """
        values: dict[str, Any] = {"status": new}
        if increment_attempts:
            values["attempts"] = Post.attempts + 1
        if last_error is not _UNSET:
            values["last_error"] = last_error
        if posted_at is not _UNSET:
            values["posted_at"] = posted_at
        if external_post_id is not _UNSET:
            values["external_post_id"] = external_post_id

        stmt = (
            update(Post)
            .where(Post.id == post_id, Post.status == expected)
            .values(**values)
        )
        with self._Session() as session:
            result = session.execute(stmt)
            session.commit()
            return result.rowcount == 1

    def claim(self, post_id: int) -> bool:
        """Atomically take ownership of a post for publishing (``PENDING -> POSTING``)."""
        return self.transition_status(post_id, PostStatus.PENDING, PostStatus.POSTING)

    def mark_posted(self, post_id: int, *, external_post_id: str | None = None) -> bool:
        """Mark a claimed post published (``POSTING -> POSTED``), stamping ``posted_at``."""
        return self.transition_status(
            post_id,
            PostStatus.POSTING,
            PostStatus.POSTED,
            posted_at=utcnow(),
            external_post_id=external_post_id,
            last_error=None,
        )

    def mark_failed(self, post_id: int, error: str) -> bool:
        """Mark a claimed post failed (``POSTING -> FAILED``), recording the error + attempt."""
        return self.transition_status(
            post_id,
            PostStatus.POSTING,
            PostStatus.FAILED,
            last_error=error,
            increment_attempts=True,
        )

    def reset_to_pending(self, post_id: int) -> bool:
        """Requeue a failed post for another attempt (``FAILED -> PENDING``)."""
        return self.transition_status(post_id, PostStatus.FAILED, PostStatus.PENDING)
