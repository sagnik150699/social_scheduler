# TASKS — SocialScheduler

This file is the **single source of truth for progress**. It exists so work can be done **one small
task at a time** and resumed cleanly when a session's token budget runs out. See the rules in
[CLAUDE.md](CLAUDE.md) §2.

**How to use this file (every session):** read *Current status* → do **only the next unchecked
task** → make its *Done when…* pass → check it off → update *Current status* → stop.

---

## Current status

- **Last completed:** `T2 — Scheduler + catch-up sweep`
- **Next task:** `T3 — Connector interface + registry`
- **Resume notes:** `core/engine.py` — `PostEngine.publish_post(post_id)` (idempotent: opens with
  the atomic `PENDING→POSTING` `claim()`, then publishes, then `mark_posted`/`mark_failed`; catches
  connector exceptions), `run_catchup(now=None)` (publishes all overdue PENDING oldest-first),
  `PublishResult`+`Connector` **Protocol** placeholder + `LoggingConnector` no-op, `Outcome`/
  `PublishOutcome`, and module-level `run_post_job(post_id)` (builds engine `from_config` — the
  picklable callable APScheduler stores). `core/scheduler.py` — `PostScheduler` wraps
  `BackgroundScheduler` + a **persistent** `SQLAlchemyJobStore` (`data/jobstore.sqlite`);
  `misfire_grace_time=None` = "always run overdue" (0/None both map to it), `coalesce=True`;
  `schedule_post`/`schedule_pending`/`unschedule_post`/`from_config`; deterministic job id
  `post:{id}`. `core/config.py` gained `get_jobstore_path`/`JOBSTORE_FILENAME`. **31 passing tests**
  (13 queue + 8 `tests/test_engine.py` + 10 `tests/test_scheduler.py`), no network/browser;
  scheduler tests run `start(paused=True)` with future run-dates so no job actually fires.
  **Env note:** APScheduler 3.11 (+tzdata/tzlocal) now installed; still on Python 3.14;
  PySide6/Playwright/Google libs still NOT installed (`pip install -e .[dev]` not run); `ruff` not
  installed. **For T3:** create `connectors/base.py` with the real `Connector` protocol
  (`validate(post)` + `publish(post) -> Result`) and `connectors/registry.py` (API connector if
  creds present, else browser, else clear error). The engine currently carries a *temporary*
  `PublishResult`/`Connector`/`LoggingConnector` in `engine.py` — T3 should formalize these in
  `connectors/base.py`; the engine only needs `publish(post) -> result-with-.ok/.external_post_id/
  .error`. Read [docs/RESEARCH.md](docs/RESEARCH.md) before writing any real connector.

---

## Roadmap

Each task is small and independently completable. Do them in order; later tasks assume earlier ones.

- [x] **T0 — Scaffold & docs**
  - Create CLAUDE.md, README.md, TASKS.md, .gitignore, docs/RESEARCH.md, pyproject.toml,
    config/settings.example.yaml, and the empty `src/social_scheduler/` package skeleton.
  - **Done when:** `git status` shows no secrets/media/db; `python -c "import social_scheduler"`
    works after `pip install -e .`.

- [x] **T1 — Core models + SQLite post queue**
  - `core/models.py`: a `Post` dataclass/ORM model + `PostStatus` enum
    (`PENDING, POSTING, POSTED, FAILED`); fields: id, platform(s), media_path, thumbnail_path,
    title, caption, scheduled_time (tz-aware UTC), status, attempts, last_error, created_at,
    posted_at, external_post_id.
  - `core/queue.py`: SQLite-backed CRUD — add, list (by status / due), update status atomically,
    get next due. DB path comes from config.
  - **Done when:** pytest covers add → list-due → atomic status transition, using a temp SQLite DB
    (no network/browser).

- [x] **T2 — Scheduler + catch-up sweep**
  - `core/scheduler.py`: APScheduler with a persistent SQLite jobstore + misfire handling.
  - `core/engine.py`: `run_catchup()` (publish all `PENDING && scheduled_time <= now`, oldest
    first) and `publish_due(post)`; use a **no-op/logging connector** for now. Idempotency guard so
    a post can't be published twice.
  - **Done when:** a pytest simulates an overdue post + restart and asserts the catch-up sweep
    publishes it exactly once.

- [ ] **T3 — Connector interface + registry**
  - `connectors/base.py`: `Connector` protocol — `validate(post)` and `publish(post) -> Result`.
  - `connectors/registry.py`: pick API connector if creds configured, else browser connector; raise
    a clear error if neither is available.
  - **Done when:** pytest with fake connectors proves API-preferred-then-browser-fallback selection.

- [ ] **T4 — Chrome CDP attach helper**
  - `browser/chrome.py`: launch/attach to the user's logged-in Chrome via `--remote-debugging-port`
    + Playwright `connect_over_cdp`; return a usable page/context. Document the one-time Chrome
    setup in README.
  - **Done when:** helper connects to a manually-started debug Chrome and opens a tab (manual check
    documented; unit-test the URL/port wiring).

- [ ] **T5 — YouTube API connector**
  - `connectors/youtube_api.py`: OAuth (google-auth-oauthlib), `videos.insert` resumable upload +
    `thumbnails.set`. Reads client secret from `credentials/`. See docs/RESEARCH.md §YouTube.
  - **Done when:** dry-run/unit tests cover request building + token load (mock the Google client);
    a documented manual run uploads a private test video.

- [ ] **T6 — YouTube browser connector (fallback)**
  - `connectors/youtube_browser.py`: via logged-in Chrome (T4), drive YouTube Studio upload:
    file, title, thumbnail, visibility/schedule. Selectors centralized for easy repair.
  - **Done when:** documented manual run uploads a video through the logged-in Chrome session.

- [ ] **T7 — Desktop GUI (PySide6) + tray**
  - `gui/compose.py` (add post: media, title, caption, thumbnail, platforms, date/time),
    `gui/queue_view.py` (scheduled/posted/failed, re-run failed), `gui/app.py` (window +
    `QSystemTrayIcon` background mode). Wire into `main.py`.
  - **Done when:** app launches, you can schedule a post that lands in the queue, and closing the
    window minimizes to tray instead of quitting.

- [ ] **T8 — Auto-start at Windows login + E2E YouTube dry run**
  - Register the app to launch at login (Startup folder or Task Scheduler) so the catch-up sweep
    runs on boot. Full end-to-end: schedule in the past → start app → it posts to YouTube.
  - **Done when:** documented E2E run posts an overdue YouTube item on startup.

- [ ] **T9 — Self-healing hook**
  - `recovery/agent_fix.py`: build failure bundle (traceback, logs, connector path, screenshot +
    HTML for browser failures) and invoke `claude`/`codex` CLI. Default `suggest` mode (diff +
    tray notification); opt-in `auto-apply`. Config in settings.yaml.
  - **Done when:** an injected connector failure produces a bundle and triggers the configured CLI
    in suggest mode (mock the CLI in tests).

- [ ] **T10 — LinkedIn connectors** (`linkedin_api.py` + `linkedin_browser.py`)
  - Repeat T5–T6 for LinkedIn. API: self-serve "Share on LinkedIn" `w_member_social`. See
    docs/RESEARCH.md §LinkedIn. **Done when:** documented manual post to own profile via each path.

- [ ] **T11 — Instagram connectors** (`instagram_api.py` + `instagram_browser.py`)
  - Repeat T5–T6 for Instagram. API needs Business/Creator account + Meta app (container →
    publish; JPEG only). See docs/RESEARCH.md §Instagram. **Done when:** documented manual post via
    each path.

---

## Backlog / nice-to-have (not scheduled yet)
- Carousels / multi-image posts; Stories.
- Per-platform tailored caption/format overrides for one logical post.
- Retry/backoff tuning + a dead-letter view in the GUI.
- Packaging into a single Windows installer (PyInstaller).
