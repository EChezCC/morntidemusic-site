#!/usr/bin/env python3
"""Build dist/ for Cloudflare Pages from data/catalog.json.

  python3 scripts/build.py && python3 scripts/check.py

Pages: / /pomodoro/ /live/ four guide hubs, /releases/ and /releases/<slug>/, /player/, /focus/ /rise/ /sleep/,
404.html, sitemap.xml (with video entries), _headers, _redirects. Standard library only.
"""
import hashlib, html, json, pathlib, re, shutil
import notes, pages

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = "https://morntidemusic.com"
UPDATED = "2026-12-26"          # last hand edit of the page templates and copy (sitemap lastmod floor)
GA = "G-29XZ8MKWQS"
PLAYLIST = "PLW5TEEuOdNeY"
PLAYLIST_URL = f"https://www.youtube.com/playlist?list={PLAYLIST}"
CHANNEL = "https://www.youtube.com/@Morntidemusic"
SUBSCRIBE = CHANNEL + "?sub_confirmation=1"
LIVE_URL = CHANNEL + "/live"
FLAGSHIP, POMODORO_VIDEO, LONG_VIDEO = "MPDy0P-CVc0", "Ei5sEtMMuds", "L11Hc6Jc1SA"
CODING_CLASSIC = "R2rgrxRU0ro"

SESSIONS = json.loads((ROOT / "data/catalog.json").read_text())["sessions"]
BYID = {s["id"]: s for s in SESSIONS}
assert len({s["slug"] for s in SESSIONS}) == len(SESSIONS), "duplicate slug"
NEWEST = sorted((s for s in SESSIONS if s["tier"] == "core"), key=lambda s: s["publishedAt"], reverse=True)
ARCHIVE = sorted((s for s in SESSIONS if s["tier"] == "archive"), key=lambda s: s["publishedAt"], reverse=True)
CORE = [s for s in NEWEST if s["vol"]] + [s for s in NEWEST if not s["vol"]]   # numbered volumes, then flagships

e = lambda v: html.escape(str(v), quote=True)
url_of = lambda s: f"/releases/{s['slug']}/"


def iso(sec):
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return "PT" + (f"{h}H" if h else "") + (f"{m}M" if m else "") + (f"{s}S" if s else "")


def human(sec):
    h, m = divmod(round(sec / 60), 60)
    return " ".join(p for p in (f"{h} hr" if h else "", f"{m} min" if m else "") if p)


def clock(sec):
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def paragraphs(s):
    """Prose from the YouTube description: no headings, links, chapters, hashtags or production disclosures."""
    out = []
    for block in re.split(r"\n\s*\n", s["description"]):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if lines and re.match(r"(continue your|chapters|⏱)", lines[0], re.I):
            break
        if lines and lines[0].isupper():
            lines = lines[1:]
        text = " ".join(lines)
        if not text or re.search(r"https?://|^#|\bAI\b|A\.I\.|Suno|Oct(?:ober)? 30|[Ss]ubscribe|\d{1,2}:\d{2} ", text):
            continue
        out.append(text)
    return out


def summary(s, limit=300):
    text = (paragraphs(s) or [s["title"]])[0]
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:—") + "…"


def pill(s):
    if s["tier"] == "archive":
        return "ARCHIVE"
    if "pomodoro" in s["useCases"]:
        return "50/10 POMODORO"
    return "COZY WORLD" if "cozy" in s["useCases"] else "DEEP WORK"


# ---------- shared markup ----------
def asset(name):
    """Copy a css/js source to a content-hashed name so /assets/* can be cached forever."""
    data = (ROOT / "src" / name).read_bytes()
    stem, ext = name.split(".")
    out = f"assets/{stem}.{hashlib.sha256(data).hexdigest()[:8]}.{ext}"
    (DIST / out).write_bytes(data)
    return "/" + out


ASSETS = {}
GA_SNIPPET = ('<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
              f'gtag("config","{GA}",{{anonymize_ip:true,allow_google_signals:false,allow_ad_personalization_signals:false}});'
              'addEventListener("load",function(){setTimeout(function(){var s=document.createElement("script");s.async=1;'
              f's.src="https://www.googletagmanager.com/gtag/js?id={GA}";document.head.appendChild(s)}},1500)}});</script>')
GUIDES = [("coding-music", "Coding Music"), ("adhd-focus-music", "ADHD Focus Music"), ("study-music", "Study Music"), ("reading-music", "Reading & Writing")]


def link(href, text, path, extra=""):
    cur = ' aria-current="page"' if href == path or (href == "/releases/" and path.startswith(href)) else ""
    return f'<a href="{href}"{cur}{extra}>{text}</a>'


def header(path):
    in_guides = " current" if path.strip("/") in dict(GUIDES) else ""
    current = ' aria-current="page"' if path == "/" else ""
    guides = "".join(f"<li>{link(f'/{k}/', e(v), path)}</li>" for k, v in GUIDES)
    live = link("/live/", 'Live<span class="live-dot" aria-hidden="true" hidden></span>', path)
    return (f'<a class="skip-link" href="#main-content">Skip to content</a><header class="site-header"><div class="wrap bar">'
            f'<a class="brand" href="/"{current}><img src="/assets/logo-84.webp" alt="" width="42" height="42" loading="eager">MORNTIDE</a>'
            f'<nav aria-label="Main"><ul><li>{live}</li><li>{link("/pomodoro/", "Pomodoro", path)}</li><li>{link("/releases/", "Sessions", path)}</li>'
            f'<li class="has-menu"><button type="button" class="menu-button{in_guides}" popovertarget="guides" aria-expanded="false">Guides <span aria-hidden="true">▾</span></button>'
            f'<ul id="guides" popover="auto">{guides}</ul></li><li>{link("/player/", "Player", path)}</li></ul></nav>'
            f'<a class="btn subscribe" href="{SUBSCRIBE}" data-ga="yt_subscribe_click" data-loc="nav" aria-label="Subscribe on YouTube"><span class="sub-long">Subscribe on YouTube</span><span class="sub-short" aria-hidden="true">Subscribe</span></a></div></header>')


def footer():
    col = lambda title, items: f'<div><h2>{title}</h2><ul>' + "".join(f"<li>{i}</li>" for i in items) + "</ul></div>"
    a = lambda href, text, extra="": f'<a href="{href}"{extra}>{text}</a>'
    return ('<footer><div class="wrap"><p class="about">Original instrumental focus sessions curated and mastered in-house for deep work, coding, study, and reading. No vocals, no drops, no sudden shifts.</p><div class="cols">'
            + col("Listen", [a("/live/", "Live Focus Radio"), a("/pomodoro/", "50/10 Pomodoro Timer"), a("/player/", "Music Player"), a("/releases/", "All Sessions")])
            + col("Focus Guides", [a("/coding-music/", "Coding Music"), a("/adhd-focus-music/", "ADHD Focus Music"), a("/study-music/", "Study Music"), a("/reading-music/", "Reading &amp; Writing")])
            + col("YouTube &amp; Archive", [a(CHANNEL, "@Morntidemusic"), a(SUBSCRIBE, "Subscribe", ' data-ga="yt_subscribe_click" data-loc="footer"'),
                                            a(PLAYLIST_URL, "Uninterrupted Work Hours Playlist", ' data-ga="yt_playlist_click" data-loc="footer"'), a("/rise/", "Rise Archive"), a("/sleep/", "Sleep Archive")])
            + '</div><p class="legal">© 2026 Morntide · morntidemusic.com</p></div></footer>')


def page(path, title, desc, body, ld=(), group="site", image=None, scripts=(), robots="index, follow"):
    image = image or SITE + "/assets/hero.jpg"
    data = "".join('<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + "</script>" for d in ld)
    js = "".join(f'<script src="{ASSETS[n]}" defer></script>' for n in ("site.js", *scripts))
    head = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(title)}</title><meta name="description" content="{e(desc)}"><meta name="robots" content="{robots}">'
            f'<meta name="theme-color" content="#0B1C28">'
            + (f'<link rel="canonical" href="{SITE}{path}">' if path != "/404.html" else "")
            + ('<meta name="google-site-verification" content="fMe-KFpkkVGrvUJE3P4QwtkAutIXdgrSrhrjchv6JHU">' if path == "/" else "")
            + f'<meta property="og:type" content="website"><meta property="og:site_name" content="Morntide"><meta property="og:url" content="{SITE}{path}">'
              f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:image" content="{e(image)}">'
              f'<meta name="twitter:card" content="summary_large_image">'
              f'<link rel="icon" href="/assets/logo-84.webp" type="image/webp">'
              f'<link rel="preload" href="/assets/fonts/outfit.woff2" as="font" type="font/woff2" crossorigin>'
              f'<link rel="preload" href="/assets/fonts/cormorant.woff2" as="font" type="font/woff2" crossorigin>'
              f'<link rel="stylesheet" href="{ASSETS["site.css"]}">{data}{GA_SNIPPET}{js}</head>')
    out = DIST / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f'{head}<body data-group="{group}">{header(path)}<main id="main-content">{body}</main>{footer()}</body></html>')


def picture(vid, sizes, priority=False):
    s = BYID[vid]
    srcset = f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg 320w, https://i.ytimg.com/vi/{vid}/hqdefault.jpg 480w"
    if "maxresdefault" in s["thumb"]:
        srcset += f", {s['thumb']} 1280w"
    load = 'fetchpriority="high"' if priority else 'loading="lazy"'
    fallback = ("if(!this.dataset.fb){this.dataset.fb=1;this.removeAttribute('srcset');"
                "this.src='https://i.ytimg.com/vi/'+this.dataset.vid+'/hqdefault.jpg';}")
    return (f'<img src="{s["thumb"]}" srcset="{srcset}" sizes="{sizes}" alt="" width="1280" height="720" {load} decoding="async" '
            f'data-vid="{vid}" onerror="{e(fallback)}">')


def facade(vid, priority=False, loc="player"):
    s = BYID[vid]
    return (f'<div class="yt-lite card-media">{picture(vid, "(max-width: 900px) 100vw, 880px", priority)}'
            f'<button type="button" data-ga="embed_play" data-vid="{vid}" data-loc="{loc}" data-title="{e(s["title"])}" aria-label="Play {e(s["title"])} — {human(s["duration"])}">'
            f'<span class="play" aria-hidden="true"></span><span class="len" aria-hidden="true">{human(s["duration"])}</span></button></div>')


def strip(vid, loc):
    watch = f"https://www.youtube.com/watch?v={vid}" + (f"&list={PLAYLIST}" if BYID[vid]["tier"] == "core" else "")
    return (f'<div class="actions" data-strip><a class="btn" data-watch href="{e(watch)}" data-ga="yt_watch_click" data-vid="{vid}" data-loc="{loc}">Watch on YouTube</a>'
            f'<a class="btn ghost" href="{PLAYLIST_URL}" data-ga="yt_playlist_click" data-loc="{loc}">Open 2-Hour Focus Playlist</a>'
            f'<a class="btn ghost" href="{SUBSCRIBE}" data-ga="yt_subscribe_click" data-loc="{loc}">Subscribe</a></div>')


def card(s, heading="h3", attrs=""):
    watch = f"https://www.youtube.com/watch?v={s['id']}"
    return (f'<li class="card"{attrs}><a class="card-link" href="{url_of(s)}"><span class="card-media">{picture(s["id"], "(max-width: 640px) 100vw, 360px")}</span>'
            f'<span class="pill">{pill(s)}</span><{heading}>{e(s["title"])}</{heading}><span class="meta">{human(s["duration"])}</span></a>'
            f'<a class="watch" href="{watch}" data-ga="yt_watch_click" data-vid="{s["id"]}" data-loc="card">Watch on YouTube<span class="sr-only">: {e(s["title"])}</span></a></li>')


def cards(items, heading="h3"):
    return '<ul class="grid">' + "".join(card(s, heading) for s in items) + "</ul>"


def crumbs(*trail):
    items = [("Home", "/"), *trail]
    visible = "".join(f'<li><a href="{u}">{e(n)}</a></li>' for n, u in items[:-1])
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items)]}
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{visible}<li aria-current="page">{e(items[-1][0])}</li></ol></nav>', ld


def faq(items, title="Questions and answers"):
    block = f'<h2>{title}</h2>' + "".join(f"<div class=\"faq\"><h3>{e(q)}</h3><p>{e(a)}</p></div>" for q, a in items)
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}
    return block, ld


def prose(sections):
    return "".join(f"<h2>{e(h)}</h2>" + "".join(f"<p>{e(p)}</p>" for p in ps) for h, ps in sections)


def itemlist(items):
    return {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": len(items), "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "url": SITE + url_of(s), "name": s["title"]} for i, s in enumerate(items)]}


ORG = {"@type": "MusicGroup", "name": "Morntide", "url": SITE + "/", "sameAs": [CHANNEL]}


def video_ld(s, url):
    v = {"@context": "https://schema.org", "@type": "VideoObject", "name": s["title"], "description": summary(s),
         "thumbnailUrl": [s["thumb"]], "uploadDate": s["publishedAt"], "duration": iso(s["duration"]),
         "embedUrl": f"https://www.youtube-nocookie.com/embed/{s['id']}", "url": url, "publisher": ORG, "isFamilyFriendly": True}
    if s["chapters"]:
        v["hasPart"] = [{"@type": "Clip", "name": c["title"], "startOffset": c["t"], "endOffset": c["end"],
                         "url": f"https://www.youtube.com/watch?v={s['id']}&t={c['t']}s"} for c in s["chapters"]]
    return v


# ---------- pages ----------
def home():
    tabs = "".join(f'<button type="button" class="chip" aria-pressed="{str(v == FLAGSHIP).lower()}" data-swap="{v}">{label}</button>'
                   for v, label in ((FLAGSHIP, "One work hour"), (POMODORO_VIDEO, "50/10 Pomodoro"), (LONG_VIDEO, "2 hours deep work")))
    templates = "".join(f'<template id="swap-{v}">{facade(v, loc="home_flagship")}</template>' for v in (FLAGSHIP, POMODORO_VIDEO, LONG_VIDEO))
    hubs = "".join(f'<li class="tile"><a href="/{k}/"><h3>{e(name)}</h3><span>{e(pages.HUBS[k]["lede"])}</span></a></li>' for k, name in GUIDES)
    faqs, faq_ld = faq(pages.HOME_FAQ, "Common questions")
    body = f'''<section class="hero"><picture class="hero-picture"><source media="(max-width: 640px)" srcset="/assets/hero-mobile.webp" type="image/webp"><img class="hero-bg" src="/assets/hero-desktop.webp" alt="" width="1600" height="900" fetchpriority="high" decoding="async"></picture>
<div class="wrap hero-copy"><p class="kicker">DEEP WORK · 50/10 POMODORO · NO VOCALS</p><h1>Uninterrupted Focus Music for Deep Work.</h1>
<p class="lede">2-hour electric piano, felt piano, and restrained guitar sessions crafted for coding, studying, and calm concentration. No lyrics. No drops.</p>
<div class="actions"><a class="btn" href="/pomodoro/">Start 50/10 Pomodoro Timer</a><a class="btn ghost" href="/live/">Watch Live Focus Radio</a><a class="text-link" href="{SUBSCRIBE}" data-ga="yt_subscribe_click" data-loc="hero">Subscribe on YouTube →</a></div></div></section>
<section class="wrap narrow"><h2>Start here: the flagship session</h2><div class="chips" role="group" aria-label="Choose a session">{tabs}</div><div id="flagship">{facade(FLAGSHIP, loc="home_flagship")}</div>{strip(FLAGSHIP, "home_flagship")}{templates}</section>
<section class="wrap"><h2>Choose your focus mode</h2><ul class="tiles">{hubs}</ul></section>
<section class="wrap"><h2>Latest 2-hour sessions</h2>{cards([s for s in NEWEST if s["vol"]][:6])}<p><a class="btn ghost" href="/releases/">All Sessions →</a></p></section>
<section class="band"><div class="wrap"><h2>Daily Focus Radio</h2><p class="status" data-live-status>Daily Live: 8:00 AM – 7:15 PM ET (11h 15m)</p>
<div class="actions"><a class="btn" href="{LIVE_URL}" data-ga="yt_live_click" data-loc="home_banner">Join Today's Live on YouTube</a><a class="btn ghost" href="/live/">Live Schedule &amp; Replay Guide</a></div></div></section>
<section class="wrap prose"><h2>Why Morntide works</h2><p>{e(pages.HOME_WHY)}</p>{faqs}</section>'''
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "Morntide", "url": SITE + "/"},
          {"@context": "https://schema.org", **ORG, "genre": ["Instrumental", "Focus music"], "image": SITE + "/assets/hero.jpg"},
          {**itemlist(NEWEST[:6]), "name": "Latest Morntide sessions"}, faq_ld]
    page("/", "Morntide — Uninterrupted Focus Music & 50/10 Pomodoro Sessions",
         "2-hour vocal-free electric piano, felt piano, and restrained guitar sessions for deep work, coding, ADHD focus, and studying. Free 50/10 Pomodoro timer & daily live radio.",
         body, ld, group="home")


def pomodoro():
    path = "/pomodoro/"
    trail, crumb_ld = crumbs(("Pomodoro Timer", path))
    faqs, faq_ld = faq(pages.POMODORO_FAQ)
    modes = "".join(f'<button type="button" class="chip" data-mode="{m}" aria-pressed="{str(m == "50/10").lower()}">{label}</button>'
                    for m, label in (("50/10", "50 / 10 Deep Work"), ("25/5", "25 / 5 Classic"), ("90/20", "90 / 20 Ultradian")))
    sounds = [(POMODORO_VIDEO, "Vol. 10 · 50/10 Winter Dawn Desk"), (FLAGSHIP, "Flagship · One Work Hour"), ("d_d4jokhni8", "Vol. 11 · Cozy Winter Cabin"), ("GrIhjz2Opgc", "Vol. 8 · Rainy Window Coding")]
    picks = "".join(f'<button type="button" class="chip" data-swap="{v}" aria-pressed="{str(v == POMODORO_VIDEO).lower()}">{e(n)}</button>' for v, n in sounds)
    templates = "".join(f'<template id="swap-{s["id"]}">{facade(s["id"], loc="pomodoro")}</template>' for s in SESSIONS)
    body = f'''<section class="wrap narrow">{trail}<h1>Free 50/10 Pomodoro timer with focus music</h1><p class="lede">Pick a task, start the block and let a calm session play.</p>
<div class="timer" id="timer"><div class="chips" role="group" aria-label="Timer mode">{modes}</div>
<label for="task">What is your #1 task this block?</label><input id="task" type="text" maxlength="120" autocomplete="off">
<p class="phase" id="phase" role="status">Focus</p><p class="digits" id="digits" role="timer">50:00</p><progress id="progress" max="1" value="0" aria-label="Block progress"></progress>
<div class="actions center"><button type="button" class="btn" id="start">Start</button><button type="button" class="btn ghost" id="reset">Reset</button><button type="button" class="btn ghost" id="skip">Skip Phase</button><button type="button" class="btn ghost" id="chime" aria-pressed="true">Chime: On</button></div>
<p class="meta">Focus blocks completed today: <strong id="count">0</strong></p></div>
<div class="nudge" id="nudge" role="status" hidden><p><span id="nudge-minutes">50</span> minutes complete. Subscribe on YouTube to keep Morntide's 2-hour sessions one click away.</p><a class="btn" href="{SUBSCRIBE}" data-ga="yt_subscribe_click" data-loc="pomodoro_complete">Subscribe on YouTube</a></div>
<h2>Soundscape</h2><div class="chips" role="group" aria-label="Soundscape">{picks}<a class="chip" href="{LIVE_URL}" data-ga="yt_live_click" data-loc="pomodoro">Today's Live Focus Radio</a></div>
<div id="soundscape">{facade(POMODORO_VIDEO, True, "pomodoro")}</div>{strip(POMODORO_VIDEO, "pomodoro")}{templates}</section>
<section class="wrap prose">{prose(pages.POMODORO_SECTIONS)}{faqs}</section>'''
    app = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Morntide 50/10 Pomodoro Focus Timer", "url": SITE + path,
           "applicationCategory": "ProductivityApplication", "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
    page(path, "Free 50/10 Pomodoro Timer with Focus Music | Morntide",
         "Distraction-free 50/10 Deep Work, 25/5 Pomodoro, and 90/20 Ultradian focus timer paired with Morntide's 2-hour vocal-free YouTube sessions and 432/648 Hz chimes.",
         body, [app, faq_ld, crumb_ld], group="pomodoro", scripts=("pomodoro.js",))


def live():
    path = "/live/"
    trail, crumb_ld = crumbs(("Live Focus Radio", path))
    faqs, faq_ld = faq(pages.LIVE_FAQ)
    worlds = "".join(f"<li>{e(w)}</li>" for w in pages.WORLDS)
    rows = "".join(f'<tr><th scope="row">{z}</th><td>{a}</td><td>{b}</td></tr>' for z, a, b in pages.ZONES)
    offhours = cards([BYID[POMODORO_VIDEO], BYID[FLAGSHIP]])
    body = f'''<section class="wrap narrow">{trail}<h1>Study with me live: 50/10 Focus Radio</h1><p class="status" data-live-status>Starts daily at 8:00 AM ET</p>
<p class="lede">Eleven hours of calm 50/10 deep work blocks every day, with warm piano and no talking.</p>
<div class="actions"><a class="btn" href="{LIVE_URL}" data-ga="yt_live_click" data-loc="live_hero">Watch Live on YouTube</a><a class="btn ghost" href="/pomodoro/">Launch the Pomodoro Timer</a></div>
<h2>World rotation</h2><p>Ten calm atmospheres take turns through the week.</p><ul class="worlds">{worlds}</ul>
<h2>Off hours? Start here</h2>{facade(POMODORO_VIDEO, True, "live_fallback")}{strip(POMODORO_VIDEO, "live_fallback")}{offhours}</section>
<section class="wrap prose">{prose(pages.LIVE_SECTIONS)}<h2>Live hours by time zone</h2><div class="table"><table><thead><tr><th scope="col">Zone</th><th scope="col">Starts</th><th scope="col">Ends</th></tr></thead><tbody>{rows}</tbody></table></div>{faqs}</section>'''
    event = {"@context": "https://schema.org", "@type": "BroadcastEvent", "name": "Morntide Focus Radio", "isLiveBroadcast": True, "url": LIVE_URL,
             "eventSchedule": {"@type": "Schedule", "repeatFrequency": "P1D", "startTime": "08:00", "endTime": "19:15", "scheduleTimezone": "America/New_York"}}
    page(path, "Study With Me Live — 50/10 Pomodoro Focus Radio (8 AM–7:15 PM ET) | Morntide",
         "Join Morntide Focus Radio live daily from 8:00 AM to 7:15 PM ET for 11+ hours of calm 50/10 Pomodoro deep work blocks, warm piano, and zero talking.",
         body, [event, video_ld(BYID[POMODORO_VIDEO], SITE + path), faq_ld, crumb_ld], group="live")


def hub(key):
    h, path = pages.HUBS[key], f"/{key}/"
    featured = [BYID[i] for i in h["ids"]]
    featured += [s for s in NEWEST if s["publishedAt"] > UPDATED and h["use"] in s["useCases"] and s not in featured]
    trail, crumb_ld = crumbs((dict(GUIDES)[key], path))
    faqs, faq_ld = faq(h["faq"])
    first = featured[0]["id"]
    body = f'''<section class="wrap narrow">{trail}<h1>{e(h["h1"])}</h1><p class="lede">{e(h["lede"])}</p>{facade(first, True, key)}{strip(first, key)}</section>
<section class="wrap"><h2>Featured sessions</h2>{cards(featured)}<p><a class="btn ghost" href="/pomodoro/">Use with the 50/10 Pomodoro Timer</a></p></section>
<section class="wrap prose">{prose(h["sections"])}{faqs}</section>'''
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": h["h1"], "url": SITE + path}, itemlist(featured), faq_ld, crumb_ld]
    page(path, h["title"], h["desc"], body, ld, group=key)


def releases_index():
    path = "/releases/"
    trail, crumb_ld = crumbs(("Sessions", path))
    filters = [("core", "All Deep Work"), ("pomodoro", "50/10 Pomodoro"), ("coding", "Coding"), ("study", "Study & Reading"), ("archive", "Archive")]
    chips = "".join(f'<button type="button" class="chip" data-filter="{k}" aria-pressed="{str(k == "core").lower()}">{e(v)}</button>' for k, v in filters)
    items = ""
    for s in CORE + ARCHIVE:
        tags = {s["tier"], *s["useCases"]} | ({"study"} if "reading" in s["useCases"] else set())
        items += card(s, "h2", f' data-tags="{" ".join(sorted(tags))}"' + (" hidden" if s["tier"] == "archive" else ""))
    body = f'<section class="wrap">{trail}<h1>All sessions</h1><p class="lede">Two-hour and one-hour instrumental sessions for deep work, newest volumes first.</p><div class="chips" role="group" aria-label="Filter sessions">{chips}</div><ul class="grid" id="sessions">{items}</ul></section>'
    page(path, "Focus Music Sessions — Deep Work, Coding & Study | Morntide",
         "Every Morntide focus session: 2-hour deep work volumes, 50/10 Pomodoro, coding and study music, plus the archive.",
         body, [itemlist(CORE), crumb_ld], group="releases")


BANNER = (f'<aside class="banner"><p>Looking for Morntide\'s newest 2-hour Deep Work sessions? Start a free 50/10 Pomodoro block or open the Uninterrupted Work Hours playlist on YouTube.</p>'
          f'<div class="actions"><a class="btn" href="/pomodoro/">Open 50/10 Pomodoro Timer</a><a class="btn ghost" href="{PLAYLIST_URL}" data-ga="yt_playlist_click" data-loc="archive_banner">Open Playlist on YouTube</a></div></aside>')


def session_notes(s):
    """250-400 words: description prose, hand-written notes when we have them, then advice by use case."""
    text = paragraphs(s)[:2] + notes.NOTES.get(s["id"], [])
    for use in s["useCases"] + ["deep-work"]:
        advice = notes.ADVICE[use]
        if advice not in text and len(" ".join(text).split()) < 265:
            text.append(advice)
    if len(" ".join(text).split()) < 265:
        text.append(notes.SETUP)
    return text


def release(s):
    path = url_of(s)
    core = s["tier"] == "core"
    trail, crumb_ld = crumbs(("Sessions", "/releases/"), (s["title"], path))
    stores = "".join(f'<a class="btn ghost" href="{e(x["url"])}" data-ga="store_click" data-loc="{e(x["name"])}">{e(x["name"])}</a>' for x in s["stores"])
    shorts = "".join(f'<a class="btn ghost" href="https://www.youtube.com/shorts/{i}" data-ga="yt_watch_click" data-vid="{i}" data-loc="short">Watch the Short{" " + str(n + 1) if n else ""}</a>' for n, i in enumerate(s["shorts"]))
    more = f'<div class="actions secondary"><a class="btn ghost" href="/pomodoro/?v={s["id"]}">Use with 50/10 Pomodoro Timer</a><a class="btn ghost" href="/player/?v={s["id"]}">Open in Player</a>{stores}{shorts}</div>'
    text = session_notes(s) if core else paragraphs(s)
    chapters = ""
    if s["chapters"]:
        rows = "".join(f'<li><a href="https://www.youtube.com/watch?v={s["id"]}&amp;t={c["t"]}s" data-ga="yt_chapter_click" data-vid="{s["id"]}" data-loc="release"><span class="t">{clock(c["t"])}</span> {e(c["title"])}</a></li>' for c in s["chapters"])
        chapters = f'<h2>Chapters</h2><ol class="chapters">{rows}</ol>'
    related = [x for x in CORE if x["id"] != s["id"]]
    if s["vol"]:   # neighbouring volumes first
        related.sort(key=lambda x: abs((x["vol"] or 99) - s["vol"]))
    body = f'''<article class="wrap narrow">{trail}{"" if core else BANNER}<p class="pill">{pill(s)}</p><h1>{e(s["title"])}</h1><p class="meta">{human(s["duration"])} · Published <time datetime="{s["publishedAt"]}">{s["publishedAt"][:10]}</time></p>
{facade(s["id"], True, "release")}{strip(s["id"], "release")}{more}<div class="notes"><h2>Session notes</h2>{"".join(f"<p>{e(p)}</p>" for p in text)}</div>{chapters}{"" if core else BANNER}</article>
<section class="wrap"><h2>More Deep Work Sessions</h2>{cards(related[:3])}</section>'''
    recording = {"@context": "https://schema.org", "@type": "MusicRecording", "name": s["title"], "url": SITE + path, "duration": iso(s["duration"]),
                 "byArtist": ORG, "datePublished": s["publishedAt"][:10], "image": s["thumb"], "sameAs": [f"https://www.youtube.com/watch?v={s['id']}"] + [x["url"] for x in s["stores"]]}
    page(path, f"{s['title']} | Morntide", summary(s, 160), body, [video_ld(s, SITE + path), recording, crumb_ld], group="release", image=s["thumb"])


def mood(key, title, intro):
    path = f"/{key}/"
    trail, crumb_ld = crumbs(("Sessions", "/releases/"), (key.title(), path))
    items = [s for s in CORE + ARCHIVE if s["mood"] == key]
    body = f'<section class="wrap">{trail}{BANNER}<h1>{e(title)}</h1><p class="lede">{e(intro)}</p>{cards(items, "h2")}{BANNER}</section>'
    page(path, f"{title} | Morntide", intro, body, [itemlist(items), crumb_ld], group="archive")


def player():
    path = "/player/"
    default = BYID[FLAGSHIP]
    tracks = "".join(f'<li><button type="button" data-track="{s["id"]}" aria-current="{str(s is default).lower()}">{picture(s["id"], "112px")}<span><b>{e(s["title"])}</b><small>{human(s["duration"])}</small></span></button></li>' for s in CORE)
    data = {s["id"]: {"title": s["title"], "slug": s["slug"]} for s in SESSIONS}
    templates = "".join(f'<template id="swap-{s["id"]}">{facade(s["id"])}</template>' for s in SESSIONS)
    body = f'''<section class="wrap narrow"><h1>Music player</h1><div id="stage">{facade(FLAGSHIP, True)}</div><h2 class="now" id="now">{e(default["title"])}</h2>{strip(FLAGSHIP, "player")}
<p><a class="btn ghost" id="with-timer" href="/pomodoro/?v={FLAGSHIP}">Use with the 50/10 Pomodoro Timer</a></p><h2>Tracklist</h2><ol class="tracks">{tracks}</ol>{templates}
<script type="application/json" id="player-data">{json.dumps(data).replace("<", chr(92) + "u003c")}</script></section>'''
    page(path, "Focus Music Player — Morntide Deep Work Sessions", "Play Morntide's vocal-free deep work sessions with one click and switch between volumes.", body, group="player", scripts=("player.js",))


def sitemap(paths):
    bypath = {url_of(s): s for s in SESSIONS}
    newest = NEWEST[0]["publishedAt"][:10]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">']
    for p in paths:
        s = bypath.get(p)
        mod = max(UPDATED, s["publishedAt"][:10] if s else newest)
        video = ""
        if s:
            length = f"<video:duration>{s['duration']}</video:duration>" if s["duration"] <= 28800 else ""   # Google's maximum
            video = (f"<video:video><video:thumbnail_loc>{e(s['thumb'])}</video:thumbnail_loc><video:title>{e(s['title'][:100])}</video:title>"
                     f"<video:description>{e(summary(s))}</video:description><video:player_loc>https://www.youtube-nocookie.com/embed/{s['id']}</video:player_loc>"
                     f"{length}<video:publication_date>{s['publishedAt']}</video:publication_date></video:video>")
        out.append(f"<url><loc>{SITE}{p}</loc><lastmod>{mod}</lastmod>{video}</url>")
    (DIST / "sitemap.xml").write_text("\n".join(out + ["</urlset>"]) + "\n")


HEADERS = """/assets/*
  Cache-Control: public, max-age=31536000, immutable
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: SAMEORIGIN
  Permissions-Policy: camera=(), microphone=(), geolocation=()
"""


def main():
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "assets", DIST / "assets")
    for f in ("robots.txt", "googlef526ac7abe37473d.html"):
        shutil.copy(ROOT / f, DIST / f)
    for n in ("site.css", "site.js", "pomodoro.js", "player.js"):
        ASSETS[n] = asset(n)
    home(); pomodoro(); live()
    for key in pages.HUBS:
        hub(key)
    releases_index()
    for s in SESSIONS:
        release(s)
    player()
    mood("focus", "Focus music for deep work", "Morning piano, soft electronic and ambient beds for deep work, coding and study. No lyrics, no drops.")
    mood("rise", "Calm music to start the day", "Warm morning sessions with a little more lift, from First Light to singing bowls.")
    mood("sleep", "Sleep and night ambient", "Ocean waves, night rain and soft night ambient for winding down. No vocals, no sudden changes.")
    page("/404.html", "Page not found | Morntide", "That page does not exist.",
         '<section class="wrap narrow"><h1>Page not found</h1><p>That address does not exist.</p><div class="actions"><a class="btn" href="/">Home</a><a class="btn ghost" href="/releases/">All sessions</a></div></section>', robots="noindex")
    paths = ["/", "/pomodoro/", "/live/", *[f"/{k}/" for k in pages.HUBS], "/releases/", "/player/", "/focus/", "/rise/", "/sleep/", *[url_of(s) for s in CORE + ARCHIVE]]
    sitemap(paths)
    (DIST / "_headers").write_text(HEADERS)
    (DIST / "_redirects").write_text("/spa-bowls/ /releases/spa-singing-bowls/ 301\n/spa-bowls /releases/spa-singing-bowls/ 301\n")
    print(f"built {len(paths)} URLs ({len(SESSIONS)} sessions: {len(CORE)} core, {len(ARCHIVE)} archive)")


if __name__ == "__main__":
    main()
