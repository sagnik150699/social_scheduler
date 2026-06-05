# CLAUDE.md — SocialScheduler

Guidance for any AI coding tool (Claude Code, Codex) working in this repo. **Read this fully
before doing anything.** Then read [TASKS.md](TASKS.md).

---

## 1. What this project is

A **Windows desktop app** that auto-posts the user's **pre-made** content (a video or image +
title + caption + thumbnail) to **YouTube, Instagram, and LinkedIn** at a scheduled time.

The defining requirement: **if a post's scheduled time passed while the laptop was off, it must be
posted as soon as the laptop turns back on** (a "catch-up sweep" on startup).

**This is deterministic automation, NOT generative AI.** The app never writes captions, generates
images, or invents content. The user supplies everything; the app only schedules and publishes it.
(The one exception is the *self-healing* hook in §6, which uses an AI agent to repair broken code —
never to create post content.)

## 2. The golden rule: ONE TASK AT A TIME

Token budgets run out mid-session. To survive that, work is broken into small, resumable tasks in
[TASKS.md](TASKS.md). **Every session MUST:**

1. Open [TASKS.md](TASKS.md) and read the **Current status** block at the top.
2. Do **only the next single unchecked task** — do not batch ahead, do not start the task after it.
3. Make the task pass its **"Done when…"** check (write/run its tests where it has them).
4. **Update TASKS.md**: check the task off `[x]`, and rewrite the *Current status* block to point at
   the next task with any notes a fresh session would need to resume.
5. Stop. Report what you did in one short paragraph.

If you are running low on budget **mid-task**, do not leave silently: write a `RESUMING:` note in
the *Current status* block describing exactly what is half-done and what the next step is, then stop.

## 3. How to post (connector strategy)

Posting lives in `src/social_scheduler/connectors/`. Each platform has up to two connectors behind a
common interface (`connectors/base.py`):

- **API connector first** (e.g. `youtube_api.py`) — official platform API. Robust, ToS-compliant.
- **Browser connector as fallback** (e.g. `youtube_browser.py`) — Playwright **attaches to the
  user's already-logged-in Google Chrome** over the DevTools protocol (`connect_over_cdp`). The
  user is already signed into YouTube/Instagram/LinkedIn in that Chrome, so **there is no login or
  2FA to automate** — we reuse the live session.

`connectors/registry.py` decides which to use per platform: **use the API connector if its
credentials are configured; otherwise fall back to the browser connector.** Never hardcode a choice
in the engine.

## 4. How scheduling + catch-up works

- A post is a row in the SQLite **post queue** (`core/queue.py`) with `scheduled_time` and `status`.
- `core/scheduler.py` uses **APScheduler** with a **persistent SQLite jobstore** so jobs survive
  restarts; misfires are handled, not dropped.
- **Catch-up sweep** (`core/engine.py`, run on every startup): select all posts where
  `status == PENDING AND scheduled_time <= now()` and publish them immediately, **oldest first**.
- Status lifecycle: `PENDING → POSTING → POSTED | FAILED`. Failures retry with backoff. An
  **idempotency guard** must prevent the same post from being published twice (check status
  transition atomically before publishing).

## 5. Project layout

```
src/social_scheduler/
  main.py          # entry: init db → start scheduler → run catch-up sweep → launch GUI/tray
  core/            # models.py, queue.py, scheduler.py, engine.py  (GUI-agnostic)
  connectors/      # base.py, registry.py, <platform>_api.py, <platform>_browser.py
  browser/         # chrome.py — attach to the user's logged-in Chrome via CDP
  recovery/        # agent_fix.py — self-healing hook (see §6)
  gui/             # app.py (PySide6 + system tray), compose.py, queue_view.py
config/   credentials/(gitignored)   media/(gitignored)   data/(gitignored)   docs/
```

The **core engine is GUI-agnostic** — it must run headless (for the tray / startup catch-up) with
no GUI imported. Keep posting logic out of `gui/`.

## 6. Self-healing hook (`recovery/agent_fix.py`)

When a post fails (most often a **browser selector breaking** after a platform UI change), the
engine may call this hook, which:
1. Builds a **failure bundle**: traceback, recent logs, the failing connector's file path, and (for
   browser failures) a screenshot + page HTML.
2. Shells out to the **`claude` or `codex` CLI** (configurable) inside this repo to diagnose & patch.
3. Re-queues the post for retry.

**Safety — default is `suggest` mode (opt-in to `auto-apply`):** by default it produces a diff /
branch + a tray notification for the user to review; it must **not** auto-apply or auto-commit
unless the user explicitly enables `recovery.mode: auto-apply` in `config/settings.yaml`. This hook
fixes **code**, never post content.

## 7. Conventions & guardrails

- **Stack:** Python 3.11+. Libraries: APScheduler, SQLAlchemy, Playwright, google-api-python-client
  + google-auth-oauthlib, requests, PySide6, PyYAML, platformdirs, pytest. Add deps to
  `pyproject.toml`, don't pip-install ad hoc.
- **Secrets:** never commit them — this repo is **public**. All credentials/tokens live under
  `credentials/` or `config/settings.yaml` (both gitignored). When adding a config knob, also add a
  placeholder to `config/settings.example.yaml`. Before committing, sanity-check `git status` for
  secrets, media, or `*.sqlite`.
- **Paths:** Windows host. Prefer `pathlib.Path`; never hardcode `C:\Users\...` — resolve runtime
  dirs via config or `platformdirs`.
- **Tests:** core logic (queue, scheduler, catch-up, registry) gets pytest tests that run **without**
  network or a browser (mock the connectors). Don't require real credentials to run the suite.
- **No content generation.** If a task description ever implies generating captions/images/video,
  stop and flag it — that contradicts the project's purpose.

## 8. Build order

YouTube end-to-end **first**, then LinkedIn, then Instagram — each new platform repeats the
API-connector + browser-connector pattern. See [TASKS.md](TASKS.md) for the exact next step.
Per-platform posting mechanics (API endpoints, file format rules, quotas) are documented in
[docs/RESEARCH.md](docs/RESEARCH.md) — consult it before writing a connector.
