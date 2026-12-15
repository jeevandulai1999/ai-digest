"""Static site generator: reads data/posts/*.json, writes index, post pages, RSS blog feed and podcast feed."""
import glob, html, json, os, re
from datetime import datetime, timezone
from email.utils import format_datetime
from common import ROOT, SITE_URL, SITE_NAME, TAGLINE, HOSTS

esc = html.escape
CSS = """
:root{--bg:#fbfaf7;--fg:#1b1b1f;--mut:#6b6b76;--acc:#4f46e5;--card:#fff;--bd:#e7e5df;--chip:#eeeafd}
@media(prefers-color-scheme:dark){:root{--bg:#0f1014;--fg:#ececf1;--mut:#9a9aa8;--acc:#9a94ff;--card:#17181e;--bd:#272832;--chip:#23224a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.65 ui-serif,Georgia,"Iowan Old Style",serif}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:720px;margin:0 auto;padding:0 22px}
header.top{border-bottom:1px solid var(--bd);padding:18px 0;font-family:ui-sans-serif,system-ui,sans-serif}
header.top .wrap{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.brand{font-weight:800;font-size:19px;color:var(--fg);letter-spacing:-.02em}.brand span{color:var(--acc)}
nav a{margin-left:16px;font-size:14px;color:var(--mut)}
h1,h2,h3,.sans{font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;letter-spacing:-.02em}
h1{font-size:34px;line-height:1.15;margin:.2em 0 .3em}h2{font-size:21px;margin:2em 0 .5em;padding-bottom:.3em;border-bottom:1px solid var(--bd)}
h3{font-size:18px;margin:1.4em 0 .2em}.meta{color:var(--mut);font:14px ui-sans-serif,system-ui,sans-serif}
.hero{padding:44px 0 10px}.hero p{color:var(--mut);font-size:19px;margin:.2em 0 1em}
.btns a{display:inline-block;font:600 14px ui-sans-serif,system-ui,sans-serif;border:1px solid var(--bd);background:var(--card);color:var(--fg);padding:7px 13px;border-radius:999px;margin:0 6px 6px 0}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:20px 22px;margin:16px 0}
.card h3{margin:.1em 0 .3em}.card a.t{color:var(--fg)}
.tldr{background:var(--chip);border-radius:14px;padding:6px 22px;margin:22px 0;font-family:ui-sans-serif,system-ui,sans-serif;font-size:16px}
.tldr li{margin:.5em 0}
.why{color:var(--mut);font-size:15.5px;border-left:3px solid var(--acc);padding-left:12px;margin:.6em 0}
.src a{font:13px ui-sans-serif,system-ui,sans-serif;background:var(--chip);padding:2px 9px;border-radius:999px;margin-right:6px;display:inline-block}
audio{width:100%;margin:14px 0 4px}details{margin:24px 0}summary{cursor:pointer;font:600 15px ui-sans-serif,system-ui,sans-serif}
.tr p{margin:.6em 0}.tr b{color:var(--acc);font-family:ui-sans-serif,system-ui,sans-serif}
footer{border-top:1px solid var(--bd);margin-top:60px;padding:26px 0 50px;color:var(--mut);font:14px ui-sans-serif,system-ui,sans-serif}
.player{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:14px 18px;margin:20px 0}
.skip{position:absolute;left:-999px;top:0;background:var(--card);color:var(--fg);padding:8px 12px;z-index:9}.skip:focus{left:8px;top:8px}
a:focus-visible,summary:focus-visible,audio:focus-visible{outline:3px solid var(--acc);outline-offset:2px;border-radius:4px}
nav a[aria-current=page]{color:var(--fg);font-weight:600}
h2.trending{border-bottom-color:#f59e0b}h2.trending .flame{margin-right:.35em}
img,audio{max-width:100%}.card,p,li,h1,h2,h3{overflow-wrap:anywhere}
.about p,.about li{margin:.7em 0}
.badge{display:inline-block;font:700 11px ui-sans-serif,system-ui,sans-serif;letter-spacing:.04em;text-transform:uppercase;padding:2px 9px;border-radius:999px;margin-right:8px;vertical-align:1px;background:var(--acc);color:var(--bg)}
.badge.daily{background:var(--chip);color:var(--acc)}
.card.compact{padding:12px 18px;margin:10px 0}.card.compact h3{font-size:16px;margin:.1em 0}
.flt{margin:14px 0 4px}.flt button{font:600 14px ui-sans-serif,system-ui,sans-serif;border:1px solid var(--bd);background:var(--card);color:var(--fg);padding:6px 14px;border-radius:999px;margin:0 6px 6px 0;cursor:pointer}
.flt button[aria-pressed=true]{background:var(--acc);color:var(--bg);border-color:var(--acc)}
.daily-post .tldr{margin:14px 0}.daily-post h3{font-size:17px;margin:1.1em 0 .1em}.daily-post h2{font-size:19px;margin:1.4em 0 .4em}
@media(max-width:560px){body{font-size:16px}h1{font-size:28px}.hero{padding-top:28px}nav a{margin:0 14px 0 0}.card{padding:16px}}
"""


def kind_of(p):
    """Posts written before the weekly/daily split have no 'kind': they count as weekly."""
    return "daily" if p.get("kind") == "daily" else "weekly"


def badge(p):
    k = kind_of(p)
    return f'<span class="badge {k}">{"Daily brief" if k == "daily" else "Weekly"}</span>'


def md(s):
    s = esc(s or "")
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)


def fmt_dur(sec):
    return f"{int(sec // 60)} min"


def safe_url(u):
    """Only http(s) links from feeds/social posts are allowed into href attributes."""
    u = (u or "").strip()
    return esc(u, quote=True) if re.match(r"https?://", u, re.I) else "#"


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


NAV = [("Latest", "index.html", ""), ("Archive", "archive.html", "archive"), ("About", "about.html", "about")]


def page(title, body, desc=TAGLINE, name="", depth=0):
    """HTML pages use relative links (work locally and on Pages); feeds/canonical stay absolute."""
    rel = "../" * depth
    body = body.replace(SITE_URL + "/", rel)
    nav = "".join(f'<a href="{rel}{h}"' + (' aria-current="page"' if k == name else "") + f">{t}</a>" for t, h, k in NAV)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:image" content="{SITE_URL}/assets/cover.png">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} (blog)" href="{SITE_URL}/feed.xml">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} (podcast)" href="{SITE_URL}/podcast.xml">
<link rel="icon" href="{rel}assets/cover.png"><link rel="stylesheet" href="{rel}assets/style.css"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap"><a class="brand" href="{rel}index.html">Context <span>Window</span></a>
<nav aria-label="Main">{nav}<a href="{SITE_URL}/podcast.xml">Podcast feed</a><a href="{SITE_URL}/feed.xml">RSS</a></nav></div></header>
<main id="main" class="wrap">{body}</main>
<footer><div class="wrap">{SITE_NAME}: written and recorded automatically from public sources by an AI agent, and voiced by AI. Check the linked sources before relying on a claim. <a href="{rel}about.html">About</a></div></footer>
</body></html>"""


def about_html():
    return f"""<article class="about"><h1 style="margin-top:34px">About {SITE_NAME}</h1>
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


def story_html(st):
    links = "".join(f'<a href="{safe_url(l["url"])}" rel="noopener noreferrer">{esc(l["label"])} ↗</a>' for l in st.get("links", []))
    return f'<h3>{md(st["headline"])}</h3><p>{md(st["body"])}</p><div class="why"><b>Why it matters:</b> {md(st["why"])}</div><div class="src">{links}</div>'


def post_html(p):
    daily = kind_of(p) == "daily"
    def sec_h(n):
        return '<h2 class="trending"><span class="flame" aria-hidden="true">🔥</span>Trending Now</h2>' if n.strip().lower() == "trending now" else f"<h2>{esc(n)}</h2>"
    secs = "".join(sec_h(s["name"]) + "".join(story_html(st) for st in s["stories"]) for s in p["sections"])
    tr = "".join(f"<li>{md(t['text'])} " + "".join(f'<span class="src"><a href="{safe_url(l["url"])}" rel="noopener noreferrer">{esc(l["label"])} ↗</a></span>' for l in t.get("links", [])) + "</li>"
                 for t in p.get("try_this", []))
    audio = None if daily else p.get("audio")
    player = ""
    if audio:
        player = f'<div class="player sans"><b>🎧 Listen · {fmt_dur(audio["duration"])}</b><audio controls preload="none" aria-label="Episode audio" src="{SITE_URL}/{audio["file"]}"></audio><span class="meta">With {HOSTS["A"]} and {HOSTS["B"]} · <a href="{SITE_URL}/podcast.xml">subscribe in your podcast app</a></span></div>'
    transcript = ""
    if p.get("script") and not daily:
        transcript = '<details><summary>Read the transcript</summary><div class="tr">' + "".join(
            f"<p><b>{HOSTS[t['speaker']]}:</b> {esc(t['text'])}</p>" for t in p["script"]) + "</div></details>"
    if daily:
        return (f'<article class="daily-post"><p class="meta" style="margin-top:34px">{badge(p)}<time datetime="{p["date"]}">{nice_date(p["date"])}</time></p><h1>{esc(p["title"])}</h1>'
                f'<div class="tldr"><ul>{"".join(f"<li>{md(x)}</li>" for x in p["tldr"])}</ul></div>{secs}'
                f'<p class="meta" style="margin-top:28px">The weekly deep-dive and podcast comes out every Thursday. <a href="{SITE_URL}/archive.html">Archive →</a></p></article>')
    return (f'<article><p class="meta" style="margin-top:34px">{badge(p)}<time datetime="{p["date"]}">{nice_date(p["date"])}</time></p><h1>{esc(p["title"])}</h1>{player}'
            f'<div class="tldr"><b>Key takeaways</b><ul>{"".join(f"<li>{md(x)}</li>" for x in p["tldr"])}</ul></div>{secs}'
            f'<h2>Try this week</h2><ul>{tr}</ul>{transcript}</article>')


def nice_date(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%A %-d %B %Y")


def build():
    posts = sorted((json.load(open(f, encoding="utf-8")) for f in glob.glob(f"{ROOT}/data/posts/*.json")), key=lambda p: p["date"], reverse=True)
    os.makedirs(f"{ROOT}/assets", exist_ok=True)
    write(f"{ROOT}/assets/style.css", CSS)
    os.makedirs(f"{ROOT}/posts", exist_ok=True)
    for p in posts:
        write(f"{ROOT}/posts/{p['date']}.html", page(f"{p['title']} · {SITE_NAME}", post_html(p), " ".join(p["tldr"])[:200], depth=1))

    def card(p, compact=False):
        a = f' · 🎧 {fmt_dur(p["audio"]["duration"])}' if p.get("audio") and kind_of(p) == "weekly" else ""
        blurb = "" if compact else f'<div>{esc(p["tldr"][0]) if p["tldr"] else ""}</div>'
        return (f'<div class="card{" compact" if compact else ""}" data-kind="{kind_of(p)}"><div class="meta">{badge(p)}<time datetime="{p["date"]}">{nice_date(p["date"])}</time>{a}</div><h3><a class="t" href="{SITE_URL}/posts/{p["date"]}.html">{esc(p["title"])}</a></h3>'
                f'{blurb}</div>')
    hero = (f'<section class="hero"><h1>{SITE_NAME}</h1><p>{TAGLINE}</p><div class="btns"><a href="{SITE_URL}/podcast.xml">🎙 Podcast feed</a>'
            f'<a href="{SITE_URL}/feed.xml">📰 RSS</a></div></section>')
    weeklies = [x for x in posts if kind_of(x) == "weekly"]
    dailies = [x for x in posts if kind_of(x) == "daily"]
    latest = ""
    if weeklies:
        p = weeklies[0]
        latest = f'<h2>Latest weekly issue</h2>{card(p)}' + (f'<div class="player sans"><audio controls preload="none" aria-label="Latest episode audio" src="{SITE_URL}/{p["audio"]["file"]}"></audio></div>' if p.get("audio") else "")
    if dailies:
        latest += "<h2>Daily briefs</h2>" + "".join(card(x, compact=True) for x in dailies[:7])
    if len(posts) > 1:
        latest += f"<p><a href='{SITE_URL}/archive.html'>Full archive →</a></p>"
    write(f"{ROOT}/index.html", page(f"{SITE_NAME}: AI engineering digest & podcast", hero + latest, name="index"))
    write(f"{ROOT}/about.html", page(f"About · {SITE_NAME}", about_html(), "How Context Window is made: sources, AI voices and AI-generated content.", name="about"))
    # Filter buttons are created by JS, so without JS there are no dead buttons and every card shows.
    flt_js = """<script>(function(){var box=document.getElementById('flt');if(!box)return;
var cards=document.querySelectorAll('#archive-list .card');
[['all','All'],['weekly','Weekly'],['daily','Daily']].forEach(function(f){var b=document.createElement('button');b.type='button';b.textContent=f[1];
b.setAttribute('aria-pressed',f[0]==='all'?'true':'false');
b.onclick=function(){box.querySelectorAll('button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});
cards.forEach(function(c){c.hidden=!(f[0]==='all'||c.getAttribute('data-kind')===f[0])})};box.appendChild(b)})})();</script>"""
    write(f"{ROOT}/archive.html", page(f"Archive · {SITE_NAME}", "<h1 style='margin-top:34px'>Archive</h1><div class='flt' id='flt' role='group' aria-label='Filter issues'></div>"
                                       + "<div id='archive-list'>" + "".join(card(x) for x in posts) + "</div>" + flt_js, name="archive"))

    now = format_datetime(datetime.now(timezone.utc))
    def rfc(d): return format_datetime(datetime.strptime(d, "%Y-%m-%d").replace(hour=7, tzinfo=timezone.utc))
    items = "".join(f"<item><title>{esc(p['title'])}</title><link>{SITE_URL}/posts/{p['date']}.html</link><guid>{SITE_URL}/posts/{p['date']}.html</guid>"
                    f"<pubDate>{rfc(p['date'])}</pubDate><category>{'Daily brief' if kind_of(p) == 'daily' else 'Weekly'}</category><description>{esc(' '.join(p['tldr']))}</description></item>" for p in posts[:30])
    write(f"{ROOT}/feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{SITE_NAME}</title><link>{SITE_URL}/</link>'
                                        f"<description>{esc(TAGLINE)}</description><lastBuildDate>{now}</lastBuildDate>{items}</channel></rss>")
    eps = "".join(f"""<item><title>{esc(p['title'])}</title><link>{SITE_URL}/posts/{p['date']}.html</link><guid isPermaLink="false">cw-{p['date']}</guid>
<pubDate>{rfc(p['date'])}</pubDate><description>{esc(' '.join(p['tldr']))}</description>
<enclosure url="{SITE_URL}/{p['audio']['file']}" length="{p['audio']['bytes']}" type="audio/mpeg"/><itunes:duration>{int(p['audio']['duration'])}</itunes:duration><itunes:explicit>false</itunes:explicit></item>"""
                  for p in posts if p.get("audio"))
    write(f"{ROOT}/podcast.xml", f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>
<title>{SITE_NAME}</title><link>{SITE_URL}/</link><language>en</language><description>{esc(TAGLINE)} Hosted by {HOSTS['A']} and {HOSTS['B']} (AI voices).</description>
<itunes:author>{SITE_NAME}</itunes:author><itunes:summary>{esc(TAGLINE)}</itunes:summary><itunes:explicit>false</itunes:explicit>
<itunes:category text="Technology"/><itunes:image href="{SITE_URL}/assets/cover.png"/><image><url>{SITE_URL}/assets/cover.png</url><title>{SITE_NAME}</title><link>{SITE_URL}/</link></image>
<lastBuildDate>{now}</lastBuildDate>{eps}</channel></rss>""")


if __name__ == "__main__":
    build()
