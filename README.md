# SocialScheduler

A Windows desktop app that **automatically posts your pre-made content** (video/image + title +
caption + thumbnail) to **YouTube, Instagram, and LinkedIn** at a time you choose — and if the
scheduled time passed while your laptop was off, it posts as soon as the laptop turns back on.

This is **deterministic automation, not generative AI** — you supply all the content; the app only
schedules and publishes it.

> ⚠️ **Status: early scaffold.** The core post queue (SQLite-backed, with an atomic idempotency
> guard) is implemented and tested; the scheduler, connectors, and GUI are next. Features are built
> one task at a time — see [TASKS.md](TASKS.md) for what's done and what's next.

## How it works

- **You** add a post in the desktop app: pick the media, type the title/caption, attach a thumbnail,
  choose the platforms and the date/time.
- A **persistent scheduler** stores it and publishes at the chosen time.
- **Catch-up on boot:** anything whose time passed while the PC was off is published right after
  startup. The app can auto-launch at login and sit in the system tray.
- **Posting strategy per platform:** it uses the **official API** when you've set up credentials,
  and otherwise **falls back to driving your already-logged-in Google Chrome** (so there's no login
  or 2FA to deal with).
- **Self-healing (opt-in):** if a connector breaks (e.g. a site changes its layout), it can invoke
  a Claude Code / Codex agent to propose a fix for you to review.

See [docs/RESEARCH.md](docs/RESEARCH.md) for the per-platform posting mechanics.

## Requirements

### System

- **Windows 10/11** (the app targets a Windows host; catch-up relies on auto-start at login).
- **Python 3.11 or newer.**
- **Google Chrome** — only needed for the browser-fallback connectors. You sign into
  YouTube/Instagram/LinkedIn in Chrome once and the app reuses that session.

### Accounts & credentials (per platform, optional)

The official-API path needs one-time credential setup; without it the app uses the Chrome fallback.
See [docs/RESEARCH.md](docs/RESEARCH.md) for the exact setup per platform.

- **YouTube** — Google Cloud OAuth client (Desktop) for *YouTube Data API v3*; client secret JSON in
  `credentials/`.
- **LinkedIn** — LinkedIn Developer app with the `w_member_social` scope (personal-profile posting).
- **Instagram** — Business/Creator account + Meta app with `instagram_business_content_publish`
  (heaviest setup; JPEG-only images).

### Python dependencies

Installed via `pip install -e ".[dev]"`:

- Runtime: `APScheduler`, `SQLAlchemy`, `PyYAML`, `platformdirs`, `requests`, `playwright`,
  `google-api-python-client`, `google-auth-oauthlib`, `google-auth`, `PySide6`.
- Dev/test: `pytest`, `pytest-mock`, `ruff`.

## Setup (development)

```powershell
# from the project root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# (optional) install Playwright's bundled browser — only if you launch a managed browser;
# attaching to your own logged-in Chrome via CDP does not require this.
playwright install chromium

# create your local config from the template (this file is gitignored)
copy config\settings.example.yaml config\settings.yaml
```

## Guide

### 1. Configure

Edit `config/settings.yaml` (your gitignored copy of the example). At minimum, confirm the
`paths`, `scheduler`, and which `platforms` are `enabled`. For the API path on a platform, drop its
credentials into `credentials/` and fill in that platform's `api:` block; leave the block empty to
use the Chrome browser fallback instead.

### 2. Browser-fallback setup (one-time)

To let the app reuse your logged-in Chrome, start Chrome with remote debugging enabled (details in
[docs/RESEARCH.md](docs/RESEARCH.md) → *Browser fallback*):

```powershell
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\path\to\a\profile"
```

Sign into YouTube / Instagram / LinkedIn in that window once. The `--remote-debugging-port` must
match `browser.cdp_url` in your settings.

### 3. Run the app

> Wiring the GUI/tray entry point lands in tasks T7–T8 — until then this prints a scaffold notice.

```powershell
python -m social_scheduler
```

Once implemented, the desktop window lets you **compose a post** (media, title, caption, thumbnail,
platforms, date/time) and view the **queue** (scheduled / posted / failed, with re-run). Closing the
window minimizes to the system tray so the scheduler and catch-up sweep keep running in the
background. A post you schedule in the past is published immediately by the catch-up sweep on the
next startup.

### 4. Run the tests

Core logic is covered by pytest and runs **without** network or a browser:

```powershell
python -m pytest
```

## Project layout

```text
src/social_scheduler/
  main.py        # entry: init db -> start scheduler -> catch-up sweep -> GUI/tray
  core/          # models.py, queue.py, scheduler.py, engine.py (GUI-agnostic)
  connectors/    # base.py, registry.py, <platform>_api.py, <platform>_browser.py
  browser/       # chrome.py - attach to your logged-in Chrome via CDP
  recovery/      # agent_fix.py - self-healing hook
  gui/           # app.py (PySide6 + tray), compose.py, queue_view.py
config/   credentials/(gitignored)   media/(gitignored)   data/(gitignored)   docs/
```

## Tech stack

Python 3.11+ · PySide6 (GUI + tray) · APScheduler + SQLAlchemy/SQLite (scheduling + queue) ·
Playwright (Chrome fallback) · google-api-python-client (YouTube) · requests (LinkedIn/Instagram).

## Secrets & privacy

This repo is meant to be **public**. Credentials, tokens, your media, and the database are all
**gitignored** (`credentials/`, `config/settings.yaml`, `media/`, `data/`). Never commit them.
Always check `git status` before pushing.

## Contributing / working with AI tools

Work proceeds **one small task at a time** to stay resumable across token limits. If you (or an AI
tool like Claude Code / Codex) pick this up: read [CLAUDE.md](CLAUDE.md), then do the next unchecked
task in [TASKS.md](TASKS.md).

## Author

Built by **Sagnik Bhattacharya** — [sagnikbhattacharya.com](https://sagnikbhattacharya.com).

## License

TBD.
