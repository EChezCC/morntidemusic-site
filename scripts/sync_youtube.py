#!/usr/bin/env python3
"""Append newly Public 2-hour sessions to data/catalog.json.

Source: YouTube Data API v3 when YOUTUBE_API_KEY is set; otherwise the channel RSS feed plus each
public watch page (often bot-blocked on CI runners, in which case this exits non-zero and changes nothing).
A video is added only if it is public, Music category, at least 45 minutes, not a Short, not a live
stream or replay, published on/after SINCE, and past its embargo in data/embargo.json.

  python3 scripts/sync_youtube.py [--dry-run]
"""
import datetime as dt, hashlib, json, os, pathlib, re, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data/catalog.json"
EMBARGO = ROOT / "data/embargo.json"   # sha256(video id) -> {vol, publishAt}: ids stay unreadable until public
CHANNEL = "UCjIlIYsKiIyUOVsHpItKOWA"
SINCE = "2026-12-01"
MIN_SECONDS = 2700
UA = {"User-Agent": "Mozilla/5.0", "Cookie": "CONSENT=YES+1", "Accept-Language": "en-US"}
TAGS = {"pomodoro": r"pomodoro|50/10", "coding": r"cod(?:e|ing)|programm", "adhd": r"adhd", "study": r"study|exam",
        "reading": r"read|writ|librar", "cozy": r"cozy|cabin|fireplace|rain|snow"}
SKIP_TITLE = re.compile(r"#shorts|\blive\s*[—–-]", re.I)
STOP = set("a an the of for to and in on with your this that music hour hours 2 1 no vocals morntide".split())


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def key(video_id):
    return hashlib.sha256(video_id.encode()).hexdigest()


def when(stamp):
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def chapters(description, duration):
    """Only timestamps written in the description; never invented. YouTube's rules: starts at 0, 3+ rising."""
    found = []
    for line in (description or "").splitlines():
        m = re.match(r"^\W*((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—:]?\s+(.+)$", line.strip())
        if m:
            t = 0
            for part in m.group(1).split(":"):
                t = t * 60 + int(part)
            found.append((t, m.group(2).strip()))
    starts = [t for t, _ in found]
    if len(found) < 3 or starts[0] != 0 or starts != sorted(set(starts)) or starts[-1] >= duration:
        return []
    return [{"t": t, "end": end, "title": name} for (t, name), end in zip(found, starts[1:] + [duration])]


def thumbnail(video_id):
    try:
        url = f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg"
        urllib.request.urlopen(urllib.request.Request(url, headers=UA, method="HEAD"), timeout=20)
        return url
    except OSError:
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def entry(video_id, title, published, duration, description, slug, vol, use_cases):
    return {"id": video_id, "slug": slug, "vol": vol, "title": re.sub(r"\s*[|·]\s*Morntide(?: Focus Lab)?\s*$", "", title),
            "publishedAt": published, "duration": duration, "status": "public", "useCases": use_cases,
            "description": description or "", "chapters": chapters(description, duration), "thumb": thumbnail(video_id)}


def save(catalog):
    CATALOG.write_text(json.dumps(catalog, indent=1, ensure_ascii=False) + "\n")


def api(path, **params):
    params["key"] = os.environ["YOUTUBE_API_KEY"]
    return json.loads(fetch(f"https://www.googleapis.com/youtube/v3/{path}?{urllib.parse.urlencode(params)}"))


def from_api():
    items = api("playlistItems", part="contentDetails", playlistId="UU" + CHANNEL[2:], maxResults=50)["items"]
    ids = [i["contentDetails"]["videoId"] for i in items]
    for v in api("videos", part="snippet,contentDetails,status,liveStreamingDetails", id=",".join(ids))["items"]:
        m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"]["duration"])
        d, h, mi, s = (int(x or 0) for x in m.groups())
        yield {"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"],
               "duration": d * 86400 + h * 3600 + mi * 60 + s, "description": v["snippet"]["description"],
               "public": v["status"]["privacyStatus"] == "public", "music": v["snippet"]["categoryId"] == "10",
               "live": "liveStreamingDetails" in v or v["snippet"]["liveBroadcastContent"] != "none"}


def from_watch_pages(known):
    feed = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}")
    entries = re.findall(r"<yt:videoId>([^<]+).*?<title>([^<]*).*?<published>([^<]+)", feed, re.S)
    if not entries:
        sys.exit("ABORT: empty RSS feed")
    for video_id, title, published in entries:
        if video_id in known or published < SINCE or SKIP_TITLE.search(title):
            continue
        try:
            page = fetch("https://www.youtube.com/watch?v=" + video_id)
        except OSError as error:
            sys.exit(f"ABORT: watch page refused ({error}); set YOUTUBE_API_KEY. Nothing changed")
        m = re.search(r"ytInitialPlayerResponse\s*=\s*", page)
        player = json.JSONDecoder().raw_decode(page[m.end():])[0] if m else {}
        v, micro = player.get("videoDetails"), player.get("microformat", {}).get("playerMicroformatRenderer")
        if not v or not micro:
            if player.get("playabilityStatus", {}).get("status") in (None, "LOGIN_REQUIRED"):
                sys.exit("ABORT: YouTube blocked the watch page (set YOUTUBE_API_KEY); nothing changed")
            continue
        yield {"id": video_id, "title": v["title"], "published": micro["publishDate"], "duration": int(v["lengthSeconds"]),
               "description": v.get("shortDescription", ""), "public": not micro.get("isUnlisted", False),
               "music": micro.get("category") == "Music", "live": "liveBroadcastDetails" in micro or v.get("isLiveContent", False)}


def eligible(v, embargo, now):
    hold = embargo.get(key(v["id"]))
    return (v["public"] and v["music"] and not v["live"] and v["duration"] >= MIN_SECONDS
            and v["published"] >= SINCE and when(v["published"]) <= now
            and not SKIP_TITLE.search(v["title"])
            and (hold is None or now >= when(hold["publishAt"])))


def main():
    dry = "--dry-run" in sys.argv
    catalog = json.loads(CATALOG.read_text())
    embargo = json.loads(EMBARGO.read_text())
    known = {s["id"] for s in catalog["sessions"]}
    source = "api" if os.environ.get("YOUTUBE_API_KEY") else "rss+watch"
    videos = list(from_api() if source == "api" else from_watch_pages(known))
    now = dt.datetime.now(dt.timezone.utc)
    added = []
    for v in sorted(videos, key=lambda v: v["published"]):
        if v["id"] in known or not eligible(v, embargo, now):
            continue
        vol = embargo.get(key(v["id"]), {}).get("vol") or 1 + max(s["vol"] or 0 for s in catalog["sessions"])
        words = [w for w in re.findall(r"[a-z0-9]+", v["title"].lower()) if w not in STOP][:4]
        use_cases = [tag for tag, pattern in TAGS.items() if re.search(pattern, v["title"], re.I)] + ["deep-work"]
        e = entry(v["id"], v["title"], v["published"], v["duration"], v["description"],
                  "-".join(words + ["vol", str(vol)]), vol, use_cases)
        e.update(tier="core", mood="focus", stores=[], shorts=[])
        catalog["sessions"].insert(0, e)
        added.append(e)
    print(f"source={source} checked={len(videos)} added={len(added)} dry_run={dry}")
    for e in added:
        print(f"  + vol {e['vol']} /releases/{e['slug']}/ {e['publishedAt']}")
    if added and not dry:
        save(catalog)


if __name__ == "__main__":
    main()
