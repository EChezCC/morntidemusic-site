#!/usr/bin/env python3
"""Fail-closed checks on dist/ and the sync filter. Run after scripts/build.py."""
import datetime as dt, json, pathlib, re, sys, xml.dom.minidom
import sync_youtube as sync
import build

DIST = build.DIST
# Every URL the previous site had indexed. None of these may disappear.
LEGACY = ["/", "/releases/", "/player/", "/focus/", "/rise/", "/sleep/", "/googlef526ac7abe37473d.html", "/robots.txt", "/sitemap.xml",
          "/assets/hero.jpg", "/assets/hero_radio.jpg", "/assets/logo.jpg", "/assets/deep-focus-coding-cover.jpg"] + [f"/releases/{s}/" for s in """
why-brain-wont-focus coastal-morning-flow merengue-lofi-tropical-beats deep-focus-coding cozy-autumn-lofi-focus autumn-cabin-piano
ocean-cliff-deep-work get-work-done-8-hours rainforest-night-rain spa-singing-bowls ocean-waves-deep-sleep deep-focus-no-vocals
first-light-quiet-focus pure-focus-ambient steady-concentration-ambient night-calm-sleep-ambient morning-piano-focus quiet-pool-sleep
rise-and-focus-morning morntide-sessions-deep-work deep-work-session""".split()]
errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


def target(path):
    return DIST / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))


for path in LEGACY:
    check(target(path).is_file(), f"legacy URL missing: {path}")

now = dt.datetime.now(dt.timezone.utc)
held = {k for k, v in json.loads(sync.EMBARGO.read_text()).items() if now < sync.when(v["publishAt"])}
texts = [p for p in DIST.rglob("*") if p.is_file() and p.suffix not in (".webp", ".jpg", ".woff2")]
for p in texts + [sync.CATALOG]:
    text = p.read_text()
    leaked = [t for t in set(re.findall(r"(?<![\w-])(?=([\w-]{11})(?![\w-]))", text)) if sync.key(t) in held]
    check(not leaked, f"embargoed video id in {p.name}: {len(leaked)}")
    if p != sync.CATALOG:
        bad = re.search(r"\bAI\b|Suno|AI-generated|built with AI|made with AI|Oct(?:ober)? 30", text)
        check(not bad, f"banned copy {bad and bad.group()!r} in {p.relative_to(DIST)}")

pages = [p for p in texts if p.suffix == ".html" and not p.name.startswith("google")]
titles = set()
for p in pages:
    html, name = p.read_text(), str(p.relative_to(DIST))
    check(html.count("<h1") == 1, f"{name}: expected one h1, got {html.count('<h1')}")
    check('<main id="main-content">' in html and 'class="skip-link"' in html, f"{name}: landmarks")
    check("<iframe" not in html, f"{name}: eager iframe")
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    check(title not in titles, f"{name}: duplicate title")
    titles.add(title)
    for block in re.findall(r'<script type="application/ld\+json">(.*?)<\/script>', html, re.S):
        json.loads(block)
    for url in re.findall(r'(?:href|src)="(/[^"]*)"', re.sub(r"<template.*?</template>", "", html, flags=re.S)):
        url = url.split("?")[0].split("#")[0]
        check(url.startswith("//") or target(url).is_file(), f"{name}: broken link {url}")

sitemap = xml.dom.minidom.parse(str(DIST / "sitemap.xml"))
locs = [n.firstChild.data[len(build.SITE):] for n in sitemap.getElementsByTagName("loc")]
check(len(locs) == len(set(locs)) == len(pages) - 1, f"sitemap has {len(locs)} URLs for {len(pages) - 1} pages")
for path in locs:
    check(target(path).is_file(), f"sitemap URL missing: {path}")

for s in build.CORE:
    words = len(" ".join(build.session_notes(s)).split())
    check(250 <= words <= 400, f"{s['slug']}: session notes are {words} words")
for key in [*build.pages.HUBS, "pomodoro", "live"]:
    body = re.search(r"<main[^>]*>(.*)</main>", target(f"/{key}/").read_text(), re.S).group(1)
    body = re.sub(r"<template.*?</template>", "", body, flags=re.S)
    words = len(re.sub(r"<[^>]+>", " ", body).split())
    check(words >= 800, f"/{key}/: only {words} words")

# sync filter
ok = {"id": "aaaaaaaaaaa", "title": "2 Hours of Piano", "published": "2026-12-20T14:30:00Z", "duration": 7200, "public": True, "music": True, "live": False}
hold = {sync.key("aaaaaaaaaaa"): {"vol": 12, "publishAt": "2026-12-27T09:30:00-05:00"}}
at = sync.when("2026-12-26T12:00:00Z")
check(sync.eligible(ok, {}, at), "sync: rejects a valid session")
for label, change in [("private", {"public": False}), ("not music", {"music": False}), ("short", {"duration": 58}), ("live replay", {"live": True}),
                      ("live title", {"title": "Deep Work Live — 50/10"}), ("future", {"published": "2026-12-27T14:30:00Z"}), ("old upload", {"published": "2026-08-01T00:00:00Z"})]:
    check(not sync.eligible({**ok, **change}, {}, at), f"sync: accepts {label}")
check(not sync.eligible(ok, hold, at), "sync: ignores embargo")
check(sync.eligible(ok, hold, sync.when("2026-12-27T15:00:00Z")), "sync: embargo never lifts")
check(sync.chapters("00:00 A\n01:00 B\n02:00 C", 300)[-1] == {"t": 120, "end": 300, "title": "C"}, "sync: chapters")
check(sync.chapters("05:00 A\n01:00 B\n02:00 C", 300) == [], "sync: invented chapters")

for message in errors:
    print("FAIL", message)
print(f"{len(pages)} pages, {len(locs)} sitemap URLs, {len(held)} ids still embargoed, {len(errors)} failures")
sys.exit(1 if errors else 0)
