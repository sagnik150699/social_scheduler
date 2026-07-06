# PLAYBOOK — scheduling a post on each platform

The step-by-step flows an agent follows in **operate mode** (see [CLAUDE.md](../CLAUDE.md) §2/§4).
These describe the *flow and constraints*, not exact selectors — always read the live page and
adapt; platform UIs change. When reality differs, fix this file in the same session.

**Last reviewed against the live UIs:** never (flows below are from research, not yet exercised —
T2–T4 in [TASKS.md](../TASKS.md) validate them).

---

## 0. Attach to the signed-in Chrome (always first)

1. Ensure the dedicated debug Chrome is running — `scripts/start_chrome.ps1` (one-time profile
   setup in [README](../README.md)). Health-check `http://localhost:9222/json/version`.
2. Attach with Playwright: `chromium.connect_over_cdp(browser.cdp_url)` → use the **existing**
   context (that's where the logins live). Never open an incognito/fresh context.
3. Work in a new tab; leave the user's other tabs alone. Screenshot into `data/` (gitignored) at
   each verification point.
4. Human pacing: wait for pages to settle, pause between actions, type rather than instantly
   filling where a site is sensitive (Meta especially). Never headless.

Before touching any platform: run the **duplicate guard** — grep `data/ledger.jsonl` for the same
media path + platform (CLAUDE.md §4.4).

---

## 1. YouTube — YouTube Studio

**URL:** https://studio.youtube.com

1. Confirm the correct **channel** (avatar, top right) matches what the user expects.
2. **Create → Upload videos** → pick the file (the file input accepts a local path; uploads of
   large videos take a while — the details form can be filled during upload).
3. **Details:** title (max 100 chars), description (max 5000) — both **verbatim** from the user.
   Upload the thumbnail if given. Answer the required **"Made for kids?"** question (default *No,
   it's not made for kids* unless the user says otherwise).
4. Click through **Video elements** and **Checks**. Prefer letting the copyright check finish;
   flag any claim to the user before scheduling.
5. **Visibility → Schedule** → set date + time. The picker shows a timezone — confirm it matches
   the user's intended Asia/Kolkata time. Click **Schedule**.
6. **Verify:** Content list shows the video with visibility *Scheduled* and the right date. Grab
   the video link (Studio shows it in the upload dialog) for the ledger.

Constraints: MP4 (H.264 + AAC) is safest; >15 min requires a verified channel; scheduling implies
the video sits as *Private* until publish time.

---

## 2. Meta — Facebook Page + Instagram via Business Suite

**URL:** https://business.facebook.com (Meta Business Suite)

**Prerequisites (ask the user once, note the answer in the ledger/notes):** the Instagram account
is **Business or Creator** and is **linked to the Facebook Page** in Business Suite. Without that,
IG scheduling from the browser isn't available.

1. Confirm the correct **Page / business portfolio** in the top-left switcher.
2. **Create post** (or **Planner → Create**). In *Post to*, tick **both** the Facebook Page and
   the Instagram account (one flow schedules both).
3. Add the video. A vertical video will post to Instagram as a **Reel** — that's the intended
   behaviour. Caption **verbatim**; if the user gave different captions per platform, use the
   *Customize by platform* option rather than compromising the text.
4. **Scheduling options → Schedule** → date + time. Business Suite uses the **Page's timezone** —
   verify it renders the user's intended local time. Confirm **Schedule**.
5. **Verify:** Planner (or Content → Scheduled) lists the post for **both** Facebook and
   Instagram at the right time. One ledger line per platform.

Constraints: IG Reels want 9:16 MP4 (H.264/AAC); captions ≤2200 chars, ≤30 hashtags; Business
Suite scheduling is bounded (roughly ≥20 min and ≤75 days ahead — the UI enforces the real
limits). Meta is the most automation-sensitive platform: slow down, and if a checkpoint/captcha
appears, stop and hand control to the user.

---

## 3. LinkedIn

**URL:** https://www.linkedin.com (posting to the user's own profile)

1. Confirm the signed-in **profile** is the intended one.
2. Feed → **Start a post** → add the **video** → wait for the upload/processing to complete.
3. Caption **verbatim** (limit 3000 chars; only the first ~200 show before "…see more" — but never
   rewrite to fit; that's the user's call).
4. Click the **clock icon** next to the Post button → **Schedule post** → date + time (LinkedIn's
   picker offers fixed increments and roughly a 1 hour–3 months window; it uses the user's local
   timezone) → **Schedule**.
5. **Verify:** the "Post scheduled" confirmation; check *clock icon → View all scheduled posts*
   lists it. Ledger entry.

Constraints: native video up to ~15 min / 5 GB, MP4 preferred.

---

## 4. After all platforms

1. Append one ledger line per platform to `data/ledger.jsonl` (format in CLAUDE.md §5) — only for
   posts **verified** as scheduled.
2. Report to the user: per platform — scheduled time, link (if any), and anything odd (copyright
   check pending, timezone mismatch resolved, etc.).
3. If anything was left half-done on a platform, say exactly what state it's in (CLAUDE.md §4.6).
