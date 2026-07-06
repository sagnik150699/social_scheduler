# SocialScheduler

You hand an AI agent a finished video, the exact title and caption, a date/time, and the target
platforms. The agent opens **your own signed-in Google Chrome**, uploads the content to
**YouTube Studio**, **Meta Business Suite** (Facebook Page + Instagram Reel/post), and
**LinkedIn**, and schedules it with each platform's **native scheduler**.

The post then lives *on the platform* as a scheduled post — your laptop can be off when it
publishes. Nothing runs locally in the background: no daemon, no tray app, no local scheduler,
no platform API keys.

**The agent never writes content.** Titles and captions are yours, entered verbatim. If something
is missing, it asks; it doesn't invent.

> ⚠️ **Status: redesigned scaffold.** The repo just pivoted from a desktop-app design (local
> scheduler + catch-up on boot) to this agent-operated approach. The Chrome attach helper and the
> first live platform runs are the next tasks — see [TASKS.md](TASKS.md).

## How a posting session works

1. You tell the agent (e.g. Claude Code in this repo): *video path, title, caption, thumbnail
   (optional), date/time, platforms.*
2. The agent attaches to your debug-enabled Chrome (see setup below) — the one where you're
   already signed into YouTube, Facebook/Instagram, and LinkedIn. No logins or 2FA to automate.
3. Per platform, it follows [docs/PLAYBOOK.md](docs/PLAYBOOK.md): upload the media, enter your
   text verbatim, set the platform's *Schedule* option, and verify the post shows as **Scheduled**.
4. It records each scheduled post in `data/ledger.jsonl` (gitignored) — the duplicate guard and
   your "what's scheduled?" answer — and reports back with times and links.

## One-time setup

### Requirements

- **Windows 10/11**, **Python 3.11+**, **Google Chrome**.

### Install

```powershell
# from the project root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
# No `playwright install` needed — the agent attaches to your real Chrome, not a bundled browser.

# create your local config from the template (settings.yaml is gitignored)
copy config\settings.example.yaml config\settings.yaml
```

### Dedicated Chrome profile (the important bit)

Chrome 136+ refuses remote debugging on your *default* profile, so the agent uses a dedicated one:

1. Pick a folder **outside this repo** for the profile, e.g.
   `C:\Users\<you>\AppData\Local\SocialSchedulerChrome`, and set it as `browser.user_data_dir` in
   `config/settings.yaml`.
2. Launch it with `scripts/start_chrome.ps1` (built in task T1; until then:
   `chrome.exe --remote-debugging-port=9222 --user-data-dir="<that folder>"`).
3. In that Chrome window, sign into **YouTube**, **business.facebook.com** (Facebook +
   Instagram), and **LinkedIn** once. The sessions persist for future runs.

For Instagram scheduling, your IG account must be a **Business/Creator** account linked to your
Facebook Page in Meta Business Suite.

## Project layout

```text
scripts/start_chrome.ps1        # launch the dedicated debug-port Chrome (task T1)
src/social_scheduler/           # tiny helpers: config.py, chrome.py (task T1)
docs/PLAYBOOK.md                # per-platform scheduling flows + media constraints
config/settings.example.yaml    # template → copy to config/settings.yaml (gitignored)
data/                           # ledger.jsonl + run screenshots (gitignored)
media/                          # your videos/thumbnails (gitignored)
tests/                          # pytest for the helpers (no network/browser needed)
```

## Security & privacy

This repo is meant to be **public**, while everything sensitive stays local:

- `config/settings.yaml`, `media/`, `data/` (ledger + screenshots of logged-in pages), cookie /
  storage-state files, HAR files, Playwright traces, and all media file types are **gitignored**.
- The dedicated Chrome profile — which holds live login cookies for every platform — must live
  **outside the repo**; profile-folder patterns are gitignored as a safety net anyway.
- Always eyeball `git status` before committing.

## Working on this repo (humans & AI tools)

Read [CLAUDE.md](CLAUDE.md) first — it defines the two modes (*operate* = schedule the user's
posts via the playbook; *build* = do exactly the next task in [TASKS.md](TASKS.md)) and the
operating rules (schedule-only, verbatim text, verify before the final click, ledger, no secrets
in git).

## Author

Built by **Sagnik Bhattacharya** — [sagnikbhattacharya.com](https://sagnikbhattacharya.com).

## License

TBD.
