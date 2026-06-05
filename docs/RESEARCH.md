# RESEARCH — How posting works on each platform

Reference for building connectors. Captures what actually happens when you publish, the account/app
prerequisites, file-format rules, and quotas. Verify specifics against the linked official docs
before implementing a connector — platform APIs change.

> Two strategies per platform (see [CLAUDE.md](../CLAUDE.md) §3):
> **(A) Official API** — preferred, needs one-time credential setup.
> **(B) Browser fallback** — Playwright attached to the user's already-logged-in Chrome via the
> DevTools protocol; reuses live sessions, so no login/2FA, but selectors break when UIs change.

---

## YouTube — Data API v3

**Account/app setup (one-time):** Google Cloud project → enable *YouTube Data API v3* → create an
**OAuth 2.0 Client ID** (Desktop app) → download the client secret JSON into `credentials/`. First
run opens a browser consent screen; the refresh token is cached locally.

**Publishing flow (API):**
1. `videos.insert` — uploads the video and sets `snippet` (title, description, tags, categoryId) and
   `status` (privacyStatus: `private`/`unlisted`/`public`, or `publishAt` for native scheduling).
   For any file > 5 MB (i.e. all videos) use the **resumable upload protocol**: POST initiates a
   session; chunks go via PUT; `308` = chunk OK, `201` = complete.
2. `thumbnails.set` — uploads the custom thumbnail for the new video id.

**Format/limits:** Common formats (MP4/H.264 + AAC) work. Quota: default **10,000 units/day**;
`videos.insert` ≈ **100 units** (recently reduced from ~1,600), so ~100 uploads/day is feasible.
No monetary cost — you're bounded only by quota units. `thumbnails.set` costs ~50 units.

**Browser fallback:** drive **YouTube Studio** (studio.youtube.com) upload dialog — choose file,
fill title/description, upload thumbnail, set visibility or schedule, publish.

**Docs:** https://developers.google.com/youtube/v3/docs/videos/insert ·
https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol

---

## Instagram — Graph API (content publishing)

**Account/app setup (one-time, heaviest of the three):**
- Instagram must be a **Business or Creator** account, **linked to a Facebook Page**.
- Create a **Meta Developer app**; request **`instagram_business_content_publish`** (this scope
  replaced the older `instagram_basic` / `instagram_content_publish`, deprecated 2025-01-27).
- App Review is required for production beyond ~25 test users.

**Publishing flow (API) — two steps:**
1. `POST /{ig-user-id}/media` — create a **media container** referencing a **publicly reachable
   URL** of the image/video (the API fetches it; local files must be hosted/temporarily exposed),
   plus the caption. Extra params for Reels / carousels / Stories.
2. `POST /{ig-user-id}/media_publish` — publish the container.

**Format/limits:** **Images must be JPEG** (no PNG/WebP/GIF), aspect ratio 4:5 → 1.91:1 (1:1 ok).
Reels: H.264 + AAC, 3 s–15 min; only **5–90 s @ 9:16** are eligible for the Reels tab (otherwise
posts as a normal video). Rate limit: **~100 API-published posts / rolling 24 h** (all types).

**Browser fallback:** Instagram aggressively detects automation — use the logged-in-Chrome path and
keep interactions human-paced. Web upload supports image/Reel posting with caption.

**Docs:** https://developers.facebook.com/docs/instagram-platform/content-publishing/

---

## LinkedIn — "Share on LinkedIn" / Posts API

**Account/app setup (one-time):** Create a **LinkedIn Developer app** → add the self-serve
**"Share on LinkedIn"** product → request scope **`w_member_social`** (post to **your own
profile**). OAuth 2.0; cache the token in `credentials/`.

> Note: posting to **Company Pages** (`w_organization_social`) or ads needs **Marketing Developer
> Platform / partner approval** (slow, enterprise, costly). **Personal-profile** posting via
> `w_member_social` is self-serve — that's our v1 target.

**Publishing flow (API):**
1. For media: **register an upload** (images/video), then upload the binary to the returned URL.
2. Create the share (UGC Posts / Posts API) referencing the registered media + commentary text +
   visibility.

**Format/limits:** text, single/multi image, and video supported. Respect per-user rate limits.

**Browser fallback:** drive linkedin.com "Start a post" composer in the logged-in Chrome — add
text, attach media, post.

**Docs:** https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api

---

## Browser fallback — attaching to the user's logged-in Chrome

The user is already signed into all three platforms in their normal Chrome, so we **reuse that
session** instead of automating logins:
1. Start Chrome with remote debugging, e.g.
   `chrome.exe --remote-debugging-port=9222 --user-data-dir="<a profile dir>"`.
2. In Python: `browser = playwright.chromium.connect_over_cdp("http://localhost:9222")`, then grab
   the existing context/page.

**Caveats (handled in task T4):** a Chrome already running on the default profile won't expose the
debug port retroactively; document a one-time setup where the user launches a debug-enabled Chrome
(ideally a dedicated profile they sign into once). Selectors change often — centralize them per
connector so the self-healing hook ([CLAUDE.md](../CLAUDE.md) §6) can repair them.

---

### Implications baked into the design
- **Idempotency matters:** uploads are slow and retried (esp. catch-up after boot) — guard against
  double-posting by transitioning `PENDING→POSTING` atomically before publishing.
- **Instagram needs a public URL** for media; plan for a temporary local file host or rely on the
  browser fallback for purely-local files.
- **Per-platform validation** before publishing (e.g. JPEG-only for IG images) belongs in each
  connector's `validate(post)`.
