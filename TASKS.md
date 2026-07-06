# TASKS — SocialScheduler

Single source of truth for **build-mode** progress (see [CLAUDE.md](CLAUDE.md) §2). Work one small
task at a time so any session can resume cleanly after a token budget runs out.

**How to use this file (every build session):** read *Current status* → do **only the next
unchecked task** → make its *Done when…* pass → check it off → update *Current status* → stop.

*Operate-mode* sessions (actually scheduling the user's posts) don't belong here — they follow
[docs/PLAYBOOK.md](docs/PLAYBOOK.md) and log to `data/ledger.jsonl`.

---

## Current status

- **Last completed:** `P0 — Pivot to agent-operated, platform-native scheduling` (2026-07-07)
- **Next task:** `T1 — Chrome debug profile + attach helper`
- **Resume notes:** The repo was redesigned: the agent uploads posts through the user's signed-in
  Chrome and uses each platform's **own** scheduler, so the old local-scheduling machinery
  (APScheduler jobstore, catch-up engine, SQLite queue, PySide6 GUI, API connectors, recovery
  hook) was **deleted** — it survives in git history at `e45bdeb` and earlier. Docs
  (CLAUDE.md / README / PLAYBOOK / settings.example.yaml / pyproject) all describe the new design.
  `tests/test_config.py` (4 tests) covers the settings loader and passes.
  **Env note:** run Python things with `py -3.14` — plain `python` resolves to a bare 3.11 with
  no dev deps. 3.14 has pytest + PyYAML; **Playwright is NOT installed** on either
  (`pip install -e .[dev]` not run since the dependency trim). For T1 remember the Chrome ≥136
  restriction: the debug port only works with a **non-default** `--user-data-dir`.

---

## Roadmap

- [x] **P0 — Pivot to agent-operated, platform-native scheduling** *(2026-07-07)*
  - Rewrote CLAUDE.md / README.md / TASKS.md, replaced docs/RESEARCH.md with docs/PLAYBOOK.md,
    trimmed pyproject + settings.example.yaml, removed scheduler/engine/queue/GUI/connector/
    recovery code and their tests.

- [ ] **T1 — Chrome debug profile + attach helper**
  - `scripts/start_chrome.ps1`: launch the user's Chrome with `--remote-debugging-port=9222` and a
    **dedicated** `--user-data-dir` (from `config/settings.yaml`; Chrome ≥136 ignores the debug
    port on the default profile). Reuse the window if one is already listening.
  - `src/social_scheduler/chrome.py`: `attach()` → Playwright `connect_over_cdp` against
    `browser.cdp_url`, returning the existing context; `is_up()` health check; readable errors
    ("Chrome not started — run scripts/start_chrome.ps1").
  - README: one-time setup — run the script, sign into YouTube / Meta / LinkedIn once in that
    profile.
  - **Done when:** with the script-launched Chrome running, `python -m social_scheduler.chrome`
    attaches and opens a tab; unit tests cover config/URL wiring without a browser.

- [ ] **T2 — First YouTube scheduled upload (agent-run)**
  - Operate the flow in [docs/PLAYBOOK.md](docs/PLAYBOOK.md) §YouTube end-to-end with a real test
    video: upload in Studio, fill title/description/thumbnail verbatim, set visibility →
    **Schedule**, verify the Content list shows *Scheduled*, append the ledger entry.
  - Update the playbook with anything the live UI did differently.
  - **Done when:** a video sits in YouTube Studio as *Scheduled* and `data/ledger.jsonl` has the
    entry.

- [ ] **T3 — Meta Business Suite: Facebook + Instagram in one flow**
  - Same as T2 via business.facebook.com: create post/reel with both the Facebook Page and the
    linked Instagram account selected, schedule it, verify both appear under Planner → Scheduled.
  - Prereq to verify with the user first: IG account is Business/Creator and linked to the Page.
  - **Done when:** one run leaves a scheduled post on both FB and IG, ledger updated, playbook
    corrected from reality.

- [ ] **T4 — LinkedIn scheduled post**
  - Same via linkedin.com: Start a post → attach video → caption → clock icon → schedule; verify
    under "View all scheduled posts".
  - **Done when:** a scheduled LinkedIn post exists, ledger updated, playbook corrected.

- [ ] **T5 — Full multi-platform run + polish**
  - One user request → all requested platforms scheduled in a single session, duplicate guard
    exercised (re-running must refuse to re-upload), failure-state reporting per CLAUDE.md §4.6.
  - **Done when:** a documented end-to-end run schedules the same video on YouTube + Meta +
    LinkedIn with one ledger entry per platform.

---

## Backlog / nice-to-have (not scheduled yet)

- Batch mode: several posts in one session from a folder of videos + a manifest.
- Per-platform caption overrides for one logical post.
- A `ledger` helper (`list upcoming`, `mark posted`) if the JSONL file gets unwieldy.
- Thumbnail support on platforms beyond YouTube where the UI allows it.
