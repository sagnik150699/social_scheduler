"""Publishing engine + catch-up sweep — the GUI-agnostic heart of the app.

Two responsibilities (CLAUDE.md §4):

* :meth:`PostEngine.publish_post` takes a single queued post from ``PENDING`` to
  ``POSTED``/``FAILED``. It is **idempotent**: the first thing it does is the atomic
  ``PENDING -> POSTING`` claim in :meth:`PostQueue.claim`, so the same post can never be published
  twice even if two callers (a scheduler firing + a catch-up sweep) race for it.
* :meth:`PostEngine.run_catchup` is the **startup sweep**: every post whose scheduled time passed
  while the machine was off is published immediately, oldest first.

Actual platform posting (YouTube/LinkedIn/Instagram, API + browser connectors) arrives in T3+. For
now the engine drives a :class:`LoggingConnector` placeholder so the scheduling/catch-up/idempotency
machinery can be built and tested with no network or browser. T3 formalizes the connector interface
in ``connectors/base.py``; the only contract the engine relies on here is ``publish(post) ->
PublishResult``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Protocol

from .models import Post
from .queue import PostQueue

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PublishResult:
    """What a connector reports back from a single :meth:`Connector.publish` attempt."""

    ok: bool
    external_post_id: str | None = None
    error: str | None = None


class Connector(Protocol):
    """Minimal placeholder for the T3 connector interface — just enough for the engine."""

    def publish(self, post: Post) -> PublishResult:  # pragma: no cover - protocol
        ...


class LoggingConnector:
    """No-op connector: logs what *would* be posted and reports success.

    Stand-in until real connectors exist (T5+). Never touches the network.
    """

    def publish(self, post: Post) -> PublishResult:
        log.info(
            "publish(noop): post id=%s platforms=%s media=%s title=%r",
            post.id,
            post.platforms,
            post.media_path,
            post.title,
        )
        return PublishResult(ok=True, external_post_id=f"noop-{post.id}")


class Outcome(str, Enum):
    """Result of an engine publish attempt for one post."""

    PUBLISHED = "published"
    FAILED = "failed"
    SKIPPED = "skipped"  # lost the claim race / not PENDING — already handled elsewhere


@dataclass(frozen=True)
class PublishOutcome:
    post_id: int
    outcome: Outcome
    external_post_id: str | None = None
    error: str | None = None

    @property
    def published(self) -> bool:
        return self.outcome is Outcome.PUBLISHED


class PostEngine:
    """Drives posts through their lifecycle using a connector. GUI-agnostic; runs headless."""

    def __init__(self, queue: PostQueue, connector: Connector | None = None) -> None:
        self.queue = queue
        self.connector = connector or LoggingConnector()

    @classmethod
    def from_config(
        cls, settings: dict[str, Any] | None = None, connector: Connector | None = None
    ) -> "PostEngine":
        return cls(PostQueue.from_config(settings), connector=connector)

    def publish_post(self, post_id: int) -> PublishOutcome:
        """Publish a single post, guarding against double-publish via the atomic claim.

        ``PENDING -> POSTING`` is a conditional UPDATE; only the caller that wins it proceeds to
        publish. Everyone else gets :attr:`Outcome.SKIPPED`.
        """
        if not self.queue.claim(post_id):
            log.debug("skip post id=%s: not claimable (already claimed/posted/failed)", post_id)
            return PublishOutcome(post_id, Outcome.SKIPPED)

        post = self.queue.get(post_id)
        if post is None:  # pragma: no cover - claimed row should always be fetchable
            return PublishOutcome(post_id, Outcome.SKIPPED)

        try:
            result = self.connector.publish(post)
        except Exception as exc:  # noqa: BLE001 - any connector failure becomes a FAILED post
            log.exception("post id=%s raised during publish", post_id)
            error = f"{type(exc).__name__}: {exc}"
            self.queue.mark_failed(post_id, error)
            return PublishOutcome(post_id, Outcome.FAILED, error=error)

        if result.ok:
            self.queue.mark_posted(post_id, external_post_id=result.external_post_id)
            log.info("post id=%s published (external_id=%s)", post_id, result.external_post_id)
            return PublishOutcome(post_id, Outcome.PUBLISHED, external_post_id=result.external_post_id)

        error = result.error or "connector reported failure without an error message"
        self.queue.mark_failed(post_id, error)
        log.warning("post id=%s failed: %s", post_id, error)
        return PublishOutcome(post_id, Outcome.FAILED, error=error)

    def run_catchup(self, now: datetime | None = None) -> list[PublishOutcome]:
        """Publish every overdue ``PENDING`` post, oldest first (CLAUDE.md §4 startup sweep).

        Returns one outcome per post attempted. Safe to call repeatedly: posts already published
        are no longer due, and the per-post claim makes a re-run a no-op for in-flight posts.
        """
        outcomes: list[PublishOutcome] = []
        due = self.queue.list_due(now=now)
        if due:
            log.info("catch-up sweep: %d overdue post(s) to publish", len(due))
        for post in due:
            outcomes.append(self.publish_post(post.id))
        return outcomes


def run_post_job(post_id: int) -> None:
    """Module-level entry point stored in APScheduler's persistent jobstore.

    Must be importable and take only picklable args so a scheduled job survives a process restart
    (CLAUDE.md §4). It rebuilds the engine from config and publishes the one post it was scheduled
    for; the atomic claim keeps it idempotent against the catch-up sweep.
    """
    PostEngine.from_config().publish_post(post_id)
