"""Static site generator: reads data/posts/*.json, writes index, post pages, RSS blog feed and podcast feed."""
import glob, html, json, os, re, urllib.parse
from datetime import datetime, timezone
from email.utils import format_datetime
from common import text, dicts, strings, ROOT, SITE_URL, SITE_NAME, TAGLINE, HOSTS

esc = html.escape
CSS = """
:root{--bg:#eceaf4;--paper:#fff;--fg:#17171c;--mut:#5a5a68;--acc:#4338ca;--onacc:#fff;--card:#fff;--bd:#e4e2ec;--chip:#eeecfb;--soft:#f6f5fb;--warm:#c2410c;--warmbg:#fff3e8;--sec:#4338ca}
@media(prefers-color-scheme:dark){:root{--bg:#0b0b10;--paper:#14151b;--fg:#ececf2;--mut:#a3a3b3;--acc:#a5a0ff;--onacc:#14151b;--card:#1a1b23;--bd:#2a2b36;--chip:#23224a;--soft:#1b1c25;--warm:#ffa05c;--warmbg:#2a1d12;--sec:#a5a0ff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-text-size-adjust:100%}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
h1,h2,h3,.serif{font-family:Georgia,"Iowan Old Style","Times New Roman",serif;letter-spacing:-.01em}
.wrap{max-width:680px;margin:0 auto;padding:0 12px}
header.top{padding:14px 0}
header.top .wrap{display:flex;justify-content:space-between;align-items:center;gap:8px 14px;flex-wrap:wrap;padding:0 18px}
.brand{font:700 18px Georgia,serif;color:var(--fg)}.brand span{color:var(--acc)}
nav a{margin-left:14px;font-size:14px;color:var(--mut)}nav a:first-child{margin-left:0}
nav a[aria-current=page]{color:var(--fg);font-weight:700}
.paper{background:var(--paper);border:1px solid var(--bd);border-radius:12px;padding:0 0 8px;overflow:hidden;box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 28px rgba(40,30,90,.07)}
.mast{padding:26px 20px 18px;border-bottom:3px solid var(--acc);text-align:center}
.mast .word{font:700 30px/1.1 Georgia,serif;letter-spacing:-.02em;margin:0}.mast .word span{color:var(--acc)}
.mast .line{margin:10px 0 0;color:var(--mut);font-size:13.5px;display:flex;flex-wrap:wrap;gap:6px 10px;justify-content:center;align-items:center}
.title{font-size:29px;line-height:1.18;margin:22px 20px 6px}
h1{font-size:30px;line-height:1.15;margin:.3em 0}
h2{font-size:22px;margin:1.6em 0 .4em}h3{font-size:19px;line-height:1.25;margin:0 0 .35em}
.meta{color:var(--mut);font-size:14px}
.badge{display:inline-block;font:700 11px ui-sans-serif,system-ui,sans-serif;letter-spacing:.06em;text-transform:uppercase;padding:2px 9px;border-radius:999px;background:var(--acc);color:var(--onacc);vertical-align:1px}
.badge.daily{background:var(--chip);color:var(--acc)}
.badge.issue{background:transparent;color:var(--mut);border:1px solid var(--bd)}
.player{margin:18px 20px;padding:16px 18px;border-radius:12px;background:linear-gradient(135deg,#4338ca,#6d28d9);color:#fff}
.player .k{font:700 11px sans-serif;letter-spacing:.1em;text-transform:uppercase;opacity:.9}
.player .h{font:700 20px/1.25 Georgia,serif;margin:2px 0 2px;color:#fff}
.player .w{font-size:13.5px;margin:0 0 8px}
.player audio{width:100%;margin:2px 0 0;border-radius:8px}
.player a{color:#fff;text-decoration:underline}
.box{margin:18px 20px;padding:14px 18px;border-radius:12px;background:var(--chip);border:1px solid var(--bd)}
.box h2{font:700 12px ui-sans-serif,system-ui,sans-serif;letter-spacing:.1em;text-transform:uppercase;margin:0 0 6px;color:var(--acc)}
.box ol{margin:0;padding-left:1.3em}.box li{margin:.45em 0;padding-left:.2em}.box li::marker{font-weight:700;color:var(--acc)}
.toc{margin:14px 20px 4px;display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.toc .lbl{font:700 11px sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--mut);margin-right:2px}
.toc a{font-size:13px;font-weight:600;padding:3px 11px;border-radius:999px;border:1px solid var(--bd);background:var(--card);color:var(--fg)}
.toc a:hover{border-color:var(--acc);text-decoration:none}
.sec{margin-top:26px}
.sec>.bar{margin:0;padding:7px 20px;background:var(--sec);color:#fff;font:700 13px ui-sans-serif,system-ui,sans-serif;letter-spacing:.1em;text-transform:uppercase}
.sec.s1{--sec:#1d4ed8}.sec.s2{--sec:#0f766e}.sec.s3{--sec:#7e22ce}.sec.s4{--sec:#15803d}.sec.s5{--sec:#475569}
.sec.trending{--sec:#c2410c}
.sec.trending>.bar{background:linear-gradient(90deg,#c2410c,#b45309)}
.sec .bar .flame{margin-right:.4em}
.story{margin:14px 20px;padding:16px 18px;border:1px solid var(--bd);border-radius:12px;background:var(--card)}
.sec.trending .story{background:var(--warmbg)}
.story p{margin:.3em 0 .6em}
.story.top{border-width:2px;border-color:var(--sec);padding:20px 20px 18px}
.story.top h3{font-size:25px;line-height:1.2}
.story.top .tag{display:inline-block;font:700 11px sans-serif;letter-spacing:.1em;text-transform:uppercase;background:var(--sec);color:#fff;padding:2px 10px;border-radius:999px;margin-bottom:8px}
.why{margin:.7em 0;padding:8px 12px;border-left:4px solid var(--sec);background:var(--soft);border-radius:0 8px 8px 0;font-size:15px}
.why .k{display:block;font:700 11px ui-sans-serif,system-ui,sans-serif;font-variant:small-caps;text-transform:uppercase;letter-spacing:.1em;color:var(--sec);margin-bottom:2px}
.sec.trending .why{background:rgba(194,65,12,.08)}.sec.trending .why .k{color:var(--warm)}
.src{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:8px}
.src .k{font:700 11px sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin-right:2px}
.src a{font-size:12.5px;font-weight:600;border:1px solid var(--bd);background:var(--soft);padding:2px 10px;border-radius:999px;color:var(--fg)}
.src a small{font-weight:400;color:var(--mut);margin-left:4px}.src a:hover{border-color:var(--acc);text-decoration:none}
.try{margin:26px 20px 0}.try ul{padding-left:1.2em}.try li{margin:.5em 0}.try .src{display:inline-flex;margin:0 0 0 4px}
details{margin:22px 20px}summary{cursor:pointer;font-weight:700;font-size:15px}
.tr p{margin:.6em 0;font-size:15px}.tr b{color:var(--acc)}
.nl-foot{margin:30px 20px 18px;padding:20px;border-radius:12px;background:var(--soft);border:1px solid var(--bd);text-align:center}
.nl-foot h2{font-size:20px;margin:0 0 4px}.nl-foot p{margin:.3em 0 12px;color:var(--mut);font-size:14.5px}
.btn{display:inline-block;font:700 14px ui-sans-serif,system-ui,sans-serif;border:1px solid var(--acc);background:var(--acc);color:var(--onacc);padding:8px 16px;border-radius:999px;margin:0 4px 8px}
.btn.alt{background:transparent;color:var(--acc)}.btn:hover{text-decoration:none;opacity:.88}
.legal{max-width:680px;margin:0 auto;padding:18px 18px 50px;color:var(--mut);font-size:13px;text-align:center}
.hero{padding:34px 20px 24px;text-align:center;border-bottom:3px solid var(--acc)}
.hero h1{font-size:38px;margin:0}.hero h1 span{color:var(--acc)}
.hero p{color:var(--mut);font-size:17px;margin:.5em auto 1em;max-width:30em}
.pp{padding:0 20px 8px}.pp>h2{font:700 12px ui-sans-serif,system-ui,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--mut);margin:26px 0 8px}
.pp .player{margin:12px 0 0}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:16px 18px;margin:10px 0}
.card h3{margin:.3em 0 .3em}.card a.t{color:var(--fg)}
.card.compact{padding:10px 16px;margin:8px 0}.card.compact h3{font-size:16px;margin:.2em 0}
.card.lead{border:2px solid var(--acc)}
.flt{margin:12px 0 4px}.flt button{font:600 14px ui-sans-serif,system-ui,sans-serif;border:1px solid var(--bd);background:var(--card);color:var(--fg);padding:6px 14px;border-radius:999px;margin:0 6px 6px 0;cursor:pointer}
.flt button[aria-pressed=true]{background:var(--acc);color:var(--onacc);border-color:var(--acc)}
.about p,.about li{margin:.7em 0}
.skip{position:absolute;left:-999px;top:0;background:var(--card);color:var(--fg);padding:8px 12px;z-index:9}.skip:focus{left:8px;top:8px}
a:focus-visible,summary:focus-visible,audio:focus-visible,button:focus-visible{outline:3px solid var(--acc);outline-offset:2px;border-radius:4px}
img,audio{max-width:100%}p,li,h1,h2,h3,.story{overflow-wrap:anywhere}
@media(max-width:480px){body{font-size:15.5px}.wrap{padding:0 8px}.title{font-size:25px}.story.top h3{font-size:22px}.hero h1{font-size:32px}.mast{padding-left:16px;padding-right:16px}.story,.box,.player,.toc,.try,details,.nl-foot,.title{margin-left:12px;margin-right:12px}.sec>.bar{padding-left:16px}.pp{padding:0 12px 8px}.hero{padding-left:12px;padding-right:12px}}
@media print{:root{--bg:#fff;--paper:#fff;--fg:#000;--mut:#333;--acc:#222;--card:#fff;--bd:#bbb;--soft:#fff;--chip:#fff;--warmbg:#fff}
body{background:#fff;font-size:11.5pt}header.top,.skip,.player audio,.toc,.nl-foot .btn,.flt{display:none!important}
.paper{border:0;box-shadow:none;border-radius:0}.wrap{max-width:none;padding:0}.story,.why{break-inside:avoid}
.sec>.bar{background:none!important;color:#000;border-bottom:2px solid #000;padding-left:0}.player{background:none;color:#000;border:1px solid #999}.player .h,.player a{color:#000}
a{color:#000}.src a{border-color:#999}}
"""


def kind_of(p):
    """Posts written before the weekly/daily split have no 'kind': they count as weekly."""
    return "daily" if p.get("kind") == "daily" else "weekly"


def badge(p):
    k = kind_of(p)
    return f'<span class="badge {k}">{"Daily brief" if k == "daily" else "Weekly"}</span>'


def md(s):
    s = esc(text(s))
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)


def fmt_dur(sec):
    return f"{int(sec // 60)} min"


def safe_url(u):
    """Only http(s) links from feeds/social posts are allowed into href attributes."""
    u = text(u)
    return esc(u, quote=True) if re.match(r"https?://", u, re.I) else "#"


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


NAV = [("Latest", "index.html", ""), ("Archive", "archive.html", "archive"), ("About", "about.html", "about")]


def foot_html(rel, title, path):
    """Newsletter-style footer: subscribe buttons, forward-to-a-friend mailto, about link."""
    subj = urllib.parse.quote(f"{title} ({SITE_NAME})")
    body = urllib.parse.quote(f"Thought you'd like this AI digest: {SITE_URL}/{path}")
    return (f'<section class="nl-foot" aria-label="Subscribe"><h2>Enjoyed this? Get the next one.</h2>'
            f'<p>Subscribe with any RSS reader or podcast app, or pass it on.</p>'
            f'<a class="btn" href="{rel}feed.xml">Subscribe via RSS</a><a class="btn" href="{rel}podcast.xml">Podcast feed</a>'
            f'<a class="btn alt" href="mailto:?subject={subj}&amp;body={body}">Forward to a friend</a>'
            f'<a class="btn alt" href="{rel}about.html">About</a></section>')


def page(title, body, desc=TAGLINE, name="", depth=0, path="index.html", paper=True):
    """HTML pages use relative links (work locally and on Pages); feeds/canonical stay absolute."""
    rel = "../" * depth
    body = body.replace(SITE_URL + "/", rel)
    nav = "".join(f'<a href="{rel}{h}"' + (' aria-current="page"' if k == name else "") + f">{t}</a>" for t, h, k in NAV)
    inner = body + foot_html(rel, title, path)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><meta name="color-scheme" content="light dark">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:image" content="{SITE_URL}/assets/cover.png">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} (blog)" href="{SITE_URL}/feed.xml">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} (podcast)" href="{SITE_URL}/podcast.xml">
<link rel="icon" href="{rel}assets/cover.png"><link rel="stylesheet" href="{rel}assets/style.css"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap"><a class="brand" href="{rel}index.html">Context <span>Window</span></a>
<nav aria-label="Main">{nav}<a href="{rel}podcast.xml">Podcast feed</a><a href="{rel}feed.xml">RSS</a></nav></div></header>
<main id="main" class="wrap"><div class="paper">{inner}</div></main>
<div class="legal">{SITE_NAME}: written and recorded automatically from public sources by an AI agent, and voiced by AI. Check the linked sources before relying on a claim. <a href="{rel}about.html">About</a></div>
</body></html>"""


def about_html():
    return f"""<article class="about" style="padding:8px 20px"><h1 style="margin-top:26px">About {SITE_NAME}</h1>
<p>{SITE_NAME} is a digest for people who build with AI: agents, retrieval, inference, evals, open-weights models and tooling. It comes in two formats.</p>
<ul><li><b>Weekly (Thursdays):</b> the deep-dive. A full written issue recapping the week's biggest stories (even ones a daily brief already touched), with a "Trending Now" section, things to try, and a podcast of about eleven minutes.</li>
<li><b>Daily brief (every other day):</b> a short text-only post with a handful of new stories, a quick summary and a line on why each matters. No podcast.</li></ul>
<h2>Where the stories come from</h2>
<ul><li><b>Blogs and newsletters:</b> company and lab blogs (OpenAI, Google DeepMind, Hugging Face, Mistral, Meta AI and others), plus independent writers and newsletters such as Simon Willison, Latent Space, Import AI and Interconnects, and Hugging Face Daily Papers.</li>
<li><b>Social signal:</b> what the community is reacting to, from Hacker News, Bluesky, Mastodon trending links, Lobsters and new, fast-rising GitHub repositories. These appear in the "Trending Now" section. A social post is a signal of interest, not a verified fact, and the digest attributes it that way.</li></ul>
<h2>Who is speaking</h2>
<p>The podcast hosts, {HOSTS['A']} and {HOSTS['B']}, are <b>AI voices</b>. They are not real people, and their conversation is a script written by a language model from the digest.</p>
<h2>How it is made</h2>
<p>All content is <b>AI-generated from public sources</b>. A pipeline collects candidate links, a language model ranks and summarises them, then writes the script, and text-to-speech produces the audio. Every story links back to its original sources. The model can still make mistakes or miss context, so check the linked source before relying on anything here.</p>
<h2>Follow along</h2>
<p><a href="{SITE_URL}/podcast.xml">Podcast feed</a> · <a href="{SITE_URL}/feed.xml">Blog RSS</a> · <a href="{SITE_URL}/archive.html">Archive</a></p></article>"""


def host_of(u):
    m = re.match(r"https?://(?:www\.)?([^/:?#]+)", text(u), re.I)
    return m.group(1) if m else ""


def pills(links):
    out = ""
    for l in dicts(links):
        url, host = l.get("url"), host_of(l.get("url"))
        label = text(l.get("label")) or host
        if label:
            out += (f'<a href="{safe_url(url)}" rel="noopener noreferrer">{esc(label)}'
                    + (f"<small>{esc(host)}</small>" if host else "") + "</a>")
    return f'<div class="src"><span class="k">Sources</span>{out}</div>' if out else ""


def story_html(st, top=False):
    """Returns "" for a malformed story (no headline or body) so one bad entry can't break the build."""
    if not isinstance(st, dict) or not text(st.get("headline")) or not text(st.get("body")):
        return ""
    tag = '<span class="tag">Top story</span>' if top else ""
    why = f'<div class="why"><span class="k">Why it matters</span>{md(st.get("why"))}</div>' if text(st.get("why")) else ""
    return (f'<article class="story{" top" if top else ""}">{tag}<h3>{md(st.get("headline"))}</h3><p>{md(st.get("body"))}</p>'
            f'{why}{pills(st.get("links"))}</article>')


def slug(n):
    return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") or "section"


def masthead(p, num):
    return (f'<header class="mast"><p class="word">Context <span>Window</span></p><p class="line">{badge(p)}'
            f'<time datetime="{p["date"]}">{nice_date(p["date"])}</time><span class="badge issue">Issue #{num}</span></p></header>')


def post_html(p, num=1):
    daily = kind_of(p) == "daily"
    parts, chips = [], []
    for sec in dicts(p.get("sections")):
        valid = [st for st in dicts(sec.get("stories")) if story_html(st)]
        if not valid:
            continue
        i = len(parts)  # position among rendered sections, so the first good story gets "Top story"
        name = text(sec.get("name")) or "Top stories"
        sid = slug(name)
        trending = name.lower() == "trending now"
        cls = "sec trending" if trending else f"sec s{i % 5 + 1}"
        label = f'<span class="flame" aria-hidden="true">🔥</span>Trending Now' if trending else esc(name)
        chips.append(f'<a href="#{sid}">{"🔥 " if trending else ""}{esc(name)}</a>')
        stories = "".join(story_html(st, top=(not daily and i == 0 and j == 0)) for j, st in enumerate(valid))
        parts.append(f'<section class="{cls}" id="{sid}" aria-labelledby="{sid}-h"><h2 class="bar" id="{sid}-h">{label}</h2>{stories}</section>')
    secs = "".join(parts)
    toc = f'<nav class="toc" aria-label="Sections"><span class="lbl">Jump to</span>{"".join(chips)}</nav>' if len(chips) > 1 else ""
    points = "".join(f"<li>{md(x)}</li>" for x in strings(p.get("tldr")))
    box = f'<aside class="box" aria-label="In this issue"><h2>In this issue</h2><ol>{points}</ol></aside>' if points else ""
    head = masthead(p, num) + f'<h1 class="title">{esc(title_of(p))}</h1>'
    if daily:
        return (f'<article class="daily-post">{head}{box}{toc}{secs}'
                f'<p class="meta" style="margin:22px 20px 0">The weekly deep-dive and podcast comes out every Thursday. <a href="{SITE_URL}/archive.html">Archive →</a></p></article>')
    audio = audio_of(p)
    player = ""
    if audio:
        player = (f'<section class="player" aria-label="Podcast"><div class="k">Podcast</div><div class="h">🎧 Listen to this issue, {fmt_dur(audio["duration"])}</div>'
                  f'<p class="w">With {HOSTS["A"]} and {HOSTS["B"]} (AI voices) · <a href="{SITE_URL}/podcast.xml">subscribe in your podcast app</a></p>'
                  f'<audio controls preload="none" aria-label="Episode audio" src="{SITE_URL}/{audio["file"]}"></audio></section>')
    tr = "".join(f"<li>{md(t.get('text'))}" + pills(t.get("links")).replace('<span class="k">Sources</span>', "") + "</li>"
                 for t in dicts(p.get("try_this")) if text(t.get("text")))
    tryit = f'<section class="try"><h2>Try this week</h2><ul>{tr}</ul></section>' if tr else ""
    transcript = ""
    turns = "".join(f"<p><b>{HOSTS[t['speaker']]}:</b> {esc(t['text'])}</p>"
                    for t in dicts(p.get("script")) if t.get("speaker") in ("A", "B") and text(t.get("text")))
    if turns:
        transcript = f'<details><summary>Read the transcript</summary><div class="tr">{turns}</div></details>'
    return f'<article>{head}{player}{box}{toc}{secs}{tryit}{transcript}</article>'


def title_of(p):
    return text(p.get("title")) or f"{SITE_NAME}, {p['date']}"


def audio_of(p):
    """The post's audio info, or None unless it is complete enough to link and list in the feed."""
    a = p.get("audio")
    ok = isinstance(a, dict) and text(a.get("file")) and all(isinstance(a.get(k), (int, float)) for k in ("duration", "bytes"))
    return a if ok else None


def nice_date(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%A %-d %B %Y")


def build():
    posts = sorted((json.load(open(f, encoding="utf-8")) for f in glob.glob(f"{ROOT}/data/posts/*.json")), key=lambda p: p["date"], reverse=True)
    nums = {p["date"]: i + 1 for i, p in enumerate(reversed(posts))}  # Issue #N: chronological position
    os.makedirs(f"{ROOT}/assets", exist_ok=True)
    write(f"{ROOT}/assets/style.css", CSS)
    os.makedirs(f"{ROOT}/posts", exist_ok=True)
    for p in posts:
        write(f"{ROOT}/posts/{p['date']}.html", page(f"{title_of(p)} · {SITE_NAME}", post_html(p, nums[p["date"]]), " ".join(strings(p.get("tldr")))[:200], depth=1, path=f"posts/{p['date']}.html"))

    def card(p, compact=False, lead=False):
        a = f' · 🎧 {fmt_dur(audio_of(p)["duration"])}' if audio_of(p) and kind_of(p) == "weekly" else ""
        tldr = strings(p.get("tldr"))
        blurb = "" if compact else f'<div>{esc(tldr[0]) if tldr else ""}</div>'
        return (f'<div class="card{" compact" if compact else ""}{" lead" if lead else ""}" data-kind="{kind_of(p)}"><div class="meta">{badge(p)} <span class="badge issue">#{nums[p["date"]]}</span> '
                f'<time datetime="{p["date"]}">{nice_date(p["date"])}</time>{a}</div><h3><a class="t" href="{SITE_URL}/posts/{p["date"]}.html">{esc(title_of(p))}</a></h3>'
                f'{blurb}</div>')
    hero = (f'<section class="hero"><h1>Context <span>Window</span></h1><p>{TAGLINE}</p><a class="btn" href="{SITE_URL}/feed.xml">Subscribe via RSS</a>'
            f'<a class="btn alt" href="{SITE_URL}/podcast.xml">🎙 Podcast feed</a></section>')
    weeklies = [x for x in posts if kind_of(x) == "weekly"]
    dailies = [x for x in posts if kind_of(x) == "daily"]
    latest = ""
    if weeklies:
        p = weeklies[0]
        pl = ""
        if audio_of(p):
            pl =(f'<section class="player" aria-label="Podcast"><div class="k">Podcast</div><div class="h">🎧 Listen to this issue, {fmt_dur(p["audio"]["duration"])}</div>'
                  f'<p class="w">With {HOSTS["A"]} and {HOSTS["B"]} (AI voices)</p>'
                  f'<audio controls preload="none" aria-label="Latest episode audio" src="{SITE_URL}/{p["audio"]["file"]}"></audio></section>')
        latest = f'<h2>Latest weekly issue</h2>{card(p, lead=True)}{pl}'
    if dailies:
        latest += "<h2>Daily briefs</h2>" + "".join(card(x, compact=True) for x in dailies[:7])
    if len(posts) > 1:
        latest += f"<p><a href='{SITE_URL}/archive.html'>Full archive →</a></p>"
    write(f"{ROOT}/index.html", page(f"{SITE_NAME}: AI engineering digest & podcast", hero + f'<div class="pp">{latest}</div>', name="index"))
    write(f"{ROOT}/about.html", page(f"About · {SITE_NAME}", about_html(), "How Context Window is made: sources, AI voices and AI-generated content.", name="about", path="about.html"))
    # Filter buttons are created by JS, so without JS there are no dead buttons and every card shows.
    flt_js = """<script>(function(){var box=document.getElementById('flt');if(!box)return;
var cards=document.querySelectorAll('#archive-list .card');
[['all','All'],['weekly','Weekly'],['daily','Daily']].forEach(function(f){var b=document.createElement('button');b.type='button';b.textContent=f[1];
b.setAttribute('aria-pressed',f[0]==='all'?'true':'false');
b.onclick=function(){box.querySelectorAll('button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});
cards.forEach(function(c){c.hidden=!(f[0]==='all'||c.getAttribute('data-kind')===f[0])})};box.appendChild(b)})})();</script>"""
    write(f"{ROOT}/archive.html", page(f"Archive · {SITE_NAME}", "<div class='pp'><h1 style='margin-top:26px'>Archive</h1><div class='flt' id='flt' role='group' aria-label='Filter issues'></div>"
                                       + "<div id='archive-list'>" + "".join(card(x) for x in posts) + "</div></div>" + flt_js, name="archive", path="archive.html"))

    now = format_datetime(datetime.now(timezone.utc))
    def rfc(d): return format_datetime(datetime.strptime(d, "%Y-%m-%d").replace(hour=7, tzinfo=timezone.utc))
    items = "".join(f"<item><title>{esc(title_of(p))}</title><link>{SITE_URL}/posts/{p['date']}.html</link><guid>{SITE_URL}/posts/{p['date']}.html</guid>"
                    f"<pubDate>{rfc(p['date'])}</pubDate><category>{'Daily brief' if kind_of(p) == 'daily' else 'Weekly'}</category><description>{esc(' '.join(strings(p.get('tldr'))))}</description></item>" for p in posts[:30])
    write(f"{ROOT}/feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{SITE_NAME}</title><link>{SITE_URL}/</link>'
                                        f"<description>{esc(TAGLINE)}</description><lastBuildDate>{now}</lastBuildDate>{items}</channel></rss>")
    eps = "".join(f"""<item><title>{esc(title_of(p))}</title><link>{SITE_URL}/posts/{p['date']}.html</link><guid isPermaLink="false">cw-{p['date']}</guid>
<pubDate>{rfc(p['date'])}</pubDate><description>{esc(' '.join(strings(p.get('tldr'))))}</description>
<enclosure url="{SITE_URL}/{p['audio']['file']}" length="{p['audio']['bytes']}" type="audio/mpeg"/><itunes:duration>{int(p['audio']['duration'])}</itunes:duration><itunes:explicit>false</itunes:explicit></item>"""
                  for p in posts if audio_of(p))
    write(f"{ROOT}/podcast.xml", f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>
<title>{SITE_NAME}</title><link>{SITE_URL}/</link><language>en</language><description>{esc(TAGLINE)} Hosted by {HOSTS['A']} and {HOSTS['B']} (AI voices).</description>
<itunes:author>{SITE_NAME}</itunes:author><itunes:summary>{esc(TAGLINE)}</itunes:summary><itunes:explicit>false</itunes:explicit>
<itunes:category text="Technology"/><itunes:image href="{SITE_URL}/assets/cover.png"/><image><url>{SITE_URL}/assets/cover.png</url><title>{SITE_NAME}</title><link>{SITE_URL}/</link></image>
<lastBuildDate>{now}</lastBuildDate>{eps}</channel></rss>""")


if __name__ == "__main__":
    build()
