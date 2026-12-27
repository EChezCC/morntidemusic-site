# morntidemusic.com

Static site for Morntide, generated from `data/catalog.json` and deployed to Cloudflare Pages (`morntidemusic-site`).

## Build, check, preview

    python3 scripts/build.py     # -> dist/
    python3 scripts/check.py     # legacy URLs, links, JSON-LD, sitemap, embargo, copy rules, sync filter
    wrangler pages deploy dist --project-name morntidemusic-site --branch <preview-branch>

Production deploys only from `main`. Python 3.11+, no dependencies.

## Content
- `data/catalog.json`: every session. `tier` is `core` (home, nav, player) or `archive` (kept live, with a banner).
- `data/embargo.json`: scheduled sessions as `sha256(id) -> {vol, publishAt}`, so unpublished ids never sit in this public repo.
- `scripts/pages.py` hub and Pomodoro copy, `scripts/notes.py` per-session notes, `src/` CSS and JS.

## YouTube sync
`.github/workflows/sync-youtube.yml` runs `scripts/sync_youtube.py` daily. With the `YOUTUBE_API_KEY` secret it uses the Data API;
without it, RSS plus watch pages, which GitHub runners are often blocked from. It adds only public Music sessions of 45 minutes or more
published since 2026-12-01, never Shorts or live replays. A new session gets template notes until someone adds them to `scripts/notes.py`.

    python3 scripts/sync_youtube.py --dry-run

See JARVIS_DNS.md for DNS.
