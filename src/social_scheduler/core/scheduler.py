"""APScheduler wrapper with a persistent jobstore + catch-up-friendly misfire handling.

The post queue (the ``posts`` SQLite table) is the source of truth for *what* to publish and *when*;
this scheduler is the timer that fires a publish at ``scheduled_time``. Two properties matter
(CLAUDE.md §4):

* **Persistence** — jobs live in a SQLite :class:`SQLAlchemyJobStore`, so a job scheduled before a
  reboot is still there after it. The job stores only the ``post_id`` and a reference to the
  module-level :func:`~social_scheduler.core.engine.run_post_job`, both picklable, so it survives a
  process restart.
* **Misfire handling** — if the app was off when a job was due, we still want it to run on the next
  start rather than being silently dropped. ``misfire_grace_time=None`` means "run no matter how
  late"; ``coalesce=True`` collapses a backlog of missed firings into one. (Belt-and-suspenders: the
  startup catch-up sweep in the engine also republishes anything overdue.)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler

from .engine import run_post_job
from .models import Post
from .queue import PostQueue

# APScheduler's default misfire_grace_time is 1s, which would drop jobs missed during downtime.
# None disables the grace window entirely → an overdue job always runs. We treat a configured 0
# ("always run overdue", per settings.example.yaml) the same way.
_ALWAYS_RUN: int | None = None


def _job_id(post_id: int) -> str:
    return f"post:{post_id}"


class PostScheduler:
    """Thin wrapper over a persistent :class:`BackgroundScheduler` for publishing posts."""

    def __init__(
        self,
        *,
        jobstore_path: str | Path,
        timezone: str = "UTC",
        misfire_grace_seconds: int | None = None,
        coalesce: bool = True,
        job_func: Callable[[int], Any] = run_post_job,
    ) -> None:
        self._job_func = job_func
        self._coalesce = coalesce
        # 0 or None both mean "always run an overdue job" (see _ALWAYS_RUN).
        self._misfire_grace_time = _ALWAYS_RUN if not misfire_grace_seconds else int(
            misfire_grace_seconds
        )
        jobstores = {"default": SQLAlchemyJobStore(url=self._to_url(jobstore_path))}
        self._scheduler = BackgroundScheduler(jobstores=jobstores, timezone=timezone)

    @classmethod
    def from_config(
        cls, settings: dict[str, Any] | None = None, **kwargs: Any
    ) -> "PostScheduler":
        from . import config

        if settings is None:
            settings = config.load_settings()
        sched = settings.get("scheduler", {})
        return cls(
            jobstore_path=config.get_jobstore_path(settings),
            timezone=sched.get("timezone", "UTC"),
            misfire_grace_seconds=sched.get("misfire_grace_seconds", None),
            **kwargs,
        )

    @staticmethod
    def _to_url(jobstore_path: str | Path) -> str:
        text = str(jobstore_path)
        if "://" in text:
            return text
        path = Path(jobstore_path)
        if path.parent and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path}"

    # ── lifecycle ─────────────────────────────────────────────────────────────────────────────
    def start(self, *, paused: bool = False) -> None:
        """Start the background scheduler (flushing pending jobs to the persistent store)."""
        self._scheduler.start(paused=paused)

    def shutdown(self, *, wait: bool = True) -> None:
        self._scheduler.shutdown(wait=wait)

    @property
    def running(self) -> bool:
        return self._scheduler.running

    # ── scheduling ────────────────────────────────────────────────────────────────────────────
    def schedule_post(self, post: Post) -> str:
        """(Re)schedule one post to publish at its ``scheduled_time``. Returns the job id.

        Uses a deterministic per-post job id so re-scheduling replaces rather than duplicates.
        """
        job = self._scheduler.add_job(
            self._job_func,
            trigger="date",
            run_date=post.scheduled_time,
            args=[post.id],
            id=_job_id(post.id),
            name=f"publish post {post.id}",
            replace_existing=True,
            misfire_grace_time=self._misfire_grace_time,
            coalesce=self._coalesce,
        )
        return job.id

    def schedule_pending(self, queue: PostQueue) -> list[str]:
        """Schedule a job for every still-PENDING post (e.g. on startup after catch-up)."""
        from .models import PostStatus

        return [self.schedule_post(p) for p in queue.list(status=PostStatus.PENDING)]

    def unschedule_post(self, post_id: int) -> None:
        self._scheduler.remove_job(_job_id(post_id))

    def get_job(self, post_id: int):
        return self._scheduler.get_job(_job_id(post_id))

    def get_jobs(self):
        return self._scheduler.get_jobs()
