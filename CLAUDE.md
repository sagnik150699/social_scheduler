# CLAUDE.md — SocialScheduler

Guidance for any AI agent (Claude Code, Codex) working in this repo. **Read this fully before
doing anything.** Then read [TASKS.md](TASKS.md).

---

## 1. What this project is

An **agent-operated posting workflow** — not an app that runs on its own. The user hands the agent
finished content: a video (or image), the exact title, the exact caption/description, optionally a
thumbnail, plus a date/time and target platforms. The agent then, inside the **user's own
signed-in Google Chrome**:

1. Attaches to Chrome over the DevTools protocol (§3).
2. Uploads the media on each platform and enters the user's text **verbatim**.
3. Uses each platform's **native scheduler** — YouTube Studio's *Schedule* visibility, Meta
   Business Suite's scheduled posts (Facebook Page + Instagram Reel/post together), LinkedIn's
   *Schedule post* — so the post lives **on the platform** as a scheduled post.
4. Verifies the post shows as *Scheduled*, records it in the ledger (§5), and reports back.

Because scheduling is platform-native, **nothing runs locally after the session ends**. The laptop
can be off at publish time; the platform publishes it. There is deliberately **no local scheduler,
no daemon/tray, no GUI, no official-API connectors, and no OAuth credentials.**

> History: this repo began as a desktop app (APScheduler + catch-up sweep + PySide6 + API
> connectors). That design was removed in July 2026 in favor of this agent-operated approach; the
> old code lives in git history (`e45bdeb` and earlier) if ever needed.

**No content generation — ever.** Never write, "improve", translate, or pad titles, captions,
hashtags, or thumbnails. If something is missing or a platform rejects it (e.g. title too long),
stop and ask the user. The agent automates clicks, not creativity.

## 2. Two modes of work

- **Operate** (most sessions): the user asks to schedule one or more posts. Follow
  [docs/PLAYBOOK.md](docs/PLAYBOOK.md), one platform at a time, obey §4, update the ledger,
  report links/status in one short summary.
- **Build** (occasionally): improve helpers, docs, or the playbook. Do **only the next unchecked
  task** in [TASKS.md](TASKS.md), make its "Done when…" pass, check it off, update the *Current
  status* block, stop. Token budgets run out mid-session — if you must stop mid-task, leave a
  `RESUMING:` note in *Current status* first.

## 3. Driving Chrome

- **One-time setup** (README + PLAYBOOK): a **dedicated Chrome profile** launched with
  `--remote-debugging-port=9222`. Chrome 136+ refuses remote debugging on the *default* profile,
  so the user signs into YouTube, Meta (Facebook/Instagram), and LinkedIn **once** in this
  dedicated profile; sessions persist across launches.
- Start/attach via `scripts/start_chrome.ps1` and the `social_scheduler.chrome` helper (task T1).
- The agent drives the **live page** with Playwright over CDP in small steps — navigate, act,
  screenshot/read the page, verify — adapting to whatever the UI looks like today. The playbook
  records the *flow* and constraints; the agent reads the *page*. Do not build a library of stored
  selectors that rot.
- Keep interactions human-paced (deliberate waits between actions), especially on Meta properties,
  which aggressively detect automation. Never run these sites headless.

## 4. Operating rules (read before every operate session)

1. **Schedule, never publish immediately** — unless the user explicitly says "post it now".
2. Before the final *Schedule* click on each platform, verify on-screen: the right
   account/channel/Page, the right media file, the exact title/caption, and the correct date, time
   **and timezone**. The user's times are **Asia/Kolkata** unless they say otherwise; platform
   pickers may show account or Page timezone — reconcile before clicking.
3. **One platform at a time.** Confirm the *Scheduled* state (and capture the URL if available)
   before starting the next platform.
4. **Duplicate guard:** before uploading, check `data/ledger.jsonl` for the same media + platform.
   If a matching entry exists, ask the user instead of re-uploading.
5. Screenshots and page dumps of logged-in sessions go under `data/` or the session scratchpad —
   both uncommitted. This repo is **public**: no cookies, tokens, screenshots, or media in git.
   Sanity-check `git status` before any commit.
6. If a flow fails halfway (e.g. a draft was created but not scheduled), report exactly what state
   the platform was left in so the user can finish or clean up by hand.

## 5. Ledger

`data/ledger.jsonl` (gitignored) — one JSON object per line, appended after each **verified**
schedule:

```json
{"scheduled_at": "2026-07-07T21:40:00+05:30", "platform": "youtube", "media": "media/clip.mp4",
 "title": "…", "publish_at": "2026-07-10T18:00:00+05:30", "status": "scheduled", "url": "…"}
```

This is the memory between sessions: it powers the duplicate guard (§4.4) and the user's
"what's scheduled?" questions. No database — append/read with plain file tools.

## 6. Layout & stack

```text
scripts/start_chrome.ps1        # launch the dedicated debug-port Chrome (T1)
src/social_scheduler/           # tiny helpers only: config.py, chrome.py (T1)
docs/PLAYBOOK.md                # per-platform scheduling flows + media constraints
config/settings.example.yaml    # template → copy to config/settings.yaml (gitignored)
data/                           # ledger.jsonl + run artifacts (gitignored)
media/                          # the user's videos/thumbnails (gitignored)
tests/                          # pytest for the helpers; never needs network/browser
```

- **Stack:** Python 3.11+; Playwright, PyYAML; pytest + ruff for dev. Add deps to
  `pyproject.toml`, don't pip-install ad hoc.
- **Paths:** Windows host. Use `pathlib.Path`; never hardcode `C:\Users\...` — resolve via config.

## 7. Build order

YouTube end-to-end first, then Meta Business Suite (Facebook + Instagram in one flow), then
LinkedIn. See [TASKS.md](TASKS.md) for the next step and
[docs/PLAYBOOK.md](docs/PLAYBOOK.md) before driving any platform.
