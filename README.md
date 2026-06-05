# Agentic Scheduled Poster

A Windows desktop app that **automatically posts your pre-made content** (video/image + title +
caption + thumbnail) to **YouTube, Instagram, and LinkedIn** at a time you choose — and if the
scheduled time passed while your laptop was off, it posts as soon as the laptop turns back on.

This is **deterministic automation, not generative AI** — you supply all the content; the app only
schedules and publishes it.

> ⚠️ **Status: early scaffold.** Only the project skeleton, docs, and task plan exist so far.
> Features are built one task at a time — see [TASKS.md](TASKS.md) for what's done and what's next.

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

## Tech stack

Python 3.11+ · PySide6 (GUI + tray) · APScheduler + SQLAlchemy/SQLite (scheduling + queue) ·
Playwright (Chrome fallback) · google-api-python-client (YouTube) · requests (LinkedIn/Instagram).

## Setup (development)

```powershell
# from the project root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# create your local config from the template (this file is gitignored)
copy config\settings.example.yaml config\settings.yaml
```

Then run the app (once `main.py` is implemented):

```powershell
python -m scheduled_poster
```

### Browser-fallback setup (one-time)

To let the app reuse your logged-in Chrome, start Chrome with remote debugging enabled (details in
[docs/RESEARCH.md](docs/RESEARCH.md) → *Browser fallback*):

```powershell
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\path\to\a\profile"
```

Sign into YouTube / Instagram / LinkedIn in that window once.

## Secrets & privacy

This repo is meant to be **public**. Credentials, tokens, your media, and the database are all
**gitignored** (`credentials/`, `config/settings.yaml`, `media/`, `data/`). Never commit them.
Always check `git status` before pushing.

## Contributing / working with AI tools

Work proceeds **one small task at a time** to stay resumable across token limits. If you (or an AI
tool like Claude Code / Codex) pick this up: read [CLAUDE.md](CLAUDE.md), then do the next unchecked
task in [TASKS.md](TASKS.md).

## License

TBD.
