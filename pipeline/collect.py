"""Gather candidate stories from RSS/Atom feeds, Hacker News and Hugging Face Daily Papers."""
import json, re, time, html, urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from common import http_get, UA

FEEDS = [  # (source name, url, weight 1-3); only feeds verified to return valid XML
    ("OpenAI", "https://openai.com/news/rss.xml", 3),
    ("Anthropic", "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml", 3),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml", 3),
    ("Google AI", "https://blog.google/technology/ai/rss/", 2),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml", 3),
    ("Mistral", "https://mistral.ai/rss.xml", 2),
    ("NVIDIA", "https://blogs.nvidia.com/feed/", 2),
    ("Microsoft Research", "https://www.microsoft.com/en-us/research/feed/", 2),
    ("AWS ML Blog", "https://aws.amazon.com/blogs/machine-learning/feed/", 1),
    ("Meta Engineering", "https://engineering.fb.com/category/ml-applications/feed/", 1),
    ("GitHub Blog", "https://github.blog/ai-and-ml/feed/", 1),
    ("PyTorch", "https://pytorch.org/blog/feed.xml", 1),
    ("vLLM releases", "https://github.com/vllm-project/vllm/releases.atom", 1),
    ("llama.cpp releases", "https://github.com/ggml-org/llama.cpp/releases.atom", 1),
    ("Ars Technica", "https://arstechnica.com/ai/feed/", 2),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", 2),
    ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed", 2),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", 2),
    ("Simon Willison", "https://simonwillison.net/atom/everything/", 3),
    ("Latent Space", "https://www.latent.space/feed", 3),
    ("Import AI", "https://importai.substack.com/feed", 2),
    ("Interconnects", "https://www.interconnects.ai/feed", 3),
    ("Ahead of AI", "https://magazine.sebastianraschka.com/feed", 3),
    ("Ben's Bites", "https://www.bensbites.com/feed", 2),
    ("Lilian Weng", "https://lilianweng.github.io/index.xml", 1),
]
BLOG_PER_SOURCE = 4  # max candidates from any single feed/source in the blog pool
HN_QUERIES = ["LLM", "AI agents", "Claude", "GPT", "open source model", "inference", "MCP", "fine-tuning", "RAG"]


def _txt(el, *names):
    for n in names:
        for child in el.iter():
            if child.tag.split("}")[-1] == n and (child.text or child.attrib.get("href")):
                return (child.text or "").strip() or child.attrib.get("href")
    return ""


def _clean(s, n=420):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def _date(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def fetch_feed(f):
    name, url, w = f
    out = []
    try:
        root = ET.fromstring(http_get(url))
    except Exception as e:
        return out, f"{name}: {type(e).__name__}"
    nodes = [e for e in root.iter() if e.tag.split("}")[-1] in ("item", "entry")]
    def _when(e):
        d = _date(_txt(e, "pubDate", "published", "updated", "date"))
        return d.timestamp() if d else 0
    nodes.sort(key=_when, reverse=True)  # some feeds (e.g. mirrors) are not newest-first
    for it in nodes[:25]:
        link = ""
        for c in it:
            if c.tag.split("}")[-1] == "link":
                link = c.attrib.get("href") or (c.text or "").strip()
                if link:
                    break
        d = _date(_txt(it, "pubDate", "published", "updated", "date"))
        out.append({"source": name, "weight": w, "title": _clean(_txt(it, "title"), 200), "url": link,
                    "date": d.isoformat() if d else None,
                    "snippet": _clean(_txt(it, "description", "summary", "encoded", "content"))})
    return out, None


def fetch_hn(days):
    cutoff = int(time.time()) - days * 86400
    out = []
    for q in HN_QUERIES:
        u = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({
            "query": q, "tags": "story", "numericFilters": f"points>60,created_at_i>{cutoff}", "hitsPerPage": 12})
        try:
            for h in json.loads(http_get(u)).get("hits", []):
                if h.get("url"):
                    out.append({"source": "Hacker News", "weight": 2, "title": h.get("title", ""), "url": h["url"],
                                "date": h.get("created_at"), "snippet": f"{h.get('points', 0)} points, {h.get('num_comments', 0)} comments on HN",
                                "score": h.get("points", 0)})
        except Exception:
            pass
    return out


def fetch_hf_papers():
    out = []
    try:
        for p in json.loads(http_get("https://huggingface.co/api/daily_papers?limit=30")):
            pp = p.get("paper", {})
            out.append({"source": "HF Daily Papers", "weight": 2, "title": pp.get("title", ""),
                        "url": f"https://huggingface.co/papers/{pp.get('id')}", "date": p.get("publishedAt"),
                        "snippet": _clean(pp.get("summary", ""), 350) + f" ({pp.get('upvotes', 0)} upvotes)",
                        "score": pp.get("upvotes", 0)})
    except Exception:
        pass
    return out


AI_RE = re.compile(r"\b(ai|llm|llms|gpt|claude|gemini|openai|anthropic|deepmind|mistral|qwen|deepseek|llama|agent|agents|mcp|rag|inference|transformer|diffusion|open[- ]weights?|fine-?tun|model|neural|copilot|codex|cursor|hugging ?face|nvidia|gpu)\b", re.I)
BSKY_QUERIES = ["LLM", "AI agents", "open weights", "Claude", "GPT", "AI engineering", "MCP"]
MASTO = ["sigmoid.social", "hachyderm.io", "mastodon.social"]


def fetch_bluesky(days):
    since = datetime.fromtimestamp(time.time() - days * 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for q in BSKY_QUERIES:
        u = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?" + urllib.parse.urlencode({"q": q, "sort": "top", "limit": 25, "since": since, "lang": "en"})
        try:
            posts = json.loads(http_get(u, headers={"User-Agent": "python-requests/2.31"})).get("posts", [])
        except Exception:
            continue
        for p in posts:
            score = p.get("likeCount", 0) + 2 * p.get("repostCount", 0) + p.get("replyCount", 0)
            if score < 150:
                continue
            ext = (p.get("embed") or {}).get("external") or {}
            try:
                rkey = p["uri"].split("/")[-1]
                handle = p["author"]["handle"]
            except (KeyError, TypeError):
                continue
            text = _clean(p.get("record", {}).get("text", ""), 300)
            url = ext.get("uri") or f"https://bsky.app/profile/{handle}/post/{rkey}"
            out.append({"source": "Bluesky", "weight": 2, "title": (ext.get("title") or text)[:200], "url": url, "date": p.get("indexedAt"),
                        "snippet": f"@{handle}: {text} [{p.get('likeCount',0)} likes, {p.get('repostCount',0)} reposts on Bluesky]", "score": score})
    return out


def fetch_mastodon():
    out = []
    for inst in MASTO:
        try:
            for l in json.loads(http_get(f"https://{inst}/api/v1/trends/links?limit=20")):
                if not AI_RE.search(l.get("title", "") + " " + l.get("description", "")):
                    continue
                h = l.get("history") or [{}]
                uses = sum(int(x.get("uses", 0)) for x in h[:3])
                out.append({"source": "Mastodon trends", "weight": 1, "title": _clean(l["title"], 200), "url": l["url"], "date": l.get("published_at"),
                            "snippet": _clean(l.get("description", ""), 250) + f" [shared {uses} times on Mastodon, last 3 days]", "score": uses})
        except Exception:
            pass
    return out


def fetch_lobsters():
    out = []
    for tag in ("ai", "ml"):
        try:
            for s in json.loads(http_get(f"https://lobste.rs/t/{tag}.json")):
                if s["score"] >= 8:
                    out.append({"source": "Lobsters", "weight": 1, "title": s["title"], "url": s.get("url") or s["comments_url"], "date": s["created_at"],
                                "snippet": f"{s['score']} points, {s['comment_count']} comments on Lobsters", "score": s["score"] * 5})
        except Exception:
            pass
    return out


def fetch_github(days):
    day = datetime.fromtimestamp(time.time() - days * 86400, timezone.utc).strftime("%Y-%m-%d")
    out = []
    for topic in ("llm", "ai-agents", "mcp", "rag"):
        u = "https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": f"topic:{topic} created:>{day}", "sort": "stars", "per_page": 6})
        try:
            for r in json.loads(http_get(u, headers={"Accept": "application/vnd.github+json"})).get("items", []):
                if r["stargazers_count"] >= 150:
                    out.append({"source": "GitHub (new & rising)", "weight": 2, "title": (r["full_name"] + ": " + _clean(r.get("description") or "", 120)).rstrip(": "), "url": r["html_url"],
                                "date": r["created_at"], "snippet": f"{r['stargazers_count']} stars in under {days} days, language {r.get('language')}", "score": r["stargazers_count"]})
        except Exception:
            pass
    return out


def _safe(fn, *args):
    """Run one source; any failure yields no items instead of aborting the run."""
    try:
        return list(fn(*args) or [])
    except Exception:
        return []


SOCIAL_MAX = 8  # hard cap per social source
SOCIAL_CAPS = {"Hacker News": 8, "Bluesky": 8, "GitHub (new & rising)": 8, "Mastodon trends": 6, "Lobsters": 6}
SOCIAL_TARGET, BLOG_TARGET = 45, 65


def cap_per_source(items, cap):
    """Keep at most `cap` items per source, preserving the incoming order (highest weight/newest first)."""
    counts, out = {}, []
    for it in items:
        if counts.get(it["source"], 0) < cap:
            counts[it["source"]] = counts.get(it["source"], 0) + 1
            out.append(it)
    return out


def pick_social(items, seen, target=SOCIAL_TARGET):
    """Dedupe, then take the top items per source (caps) and fill any gap by score,
    so one platform's raw numbers (e.g. GitHub stars) can't crowd out the others."""
    urls, pool = set(seen), []
    for it in sorted(items, key=lambda x: -x.get("score", 0)):
        if not it.get("url") or not it.get("title") or it["url"] in urls:
            continue
        urls.add(it["url"])
        it["social"] = True
        pool.append(it)
    chosen, counts = [], {}
    for it in pool:
        if counts.get(it["source"], 0) < SOCIAL_CAPS.get(it["source"], 6):
            counts[it["source"]] = counts.get(it["source"], 0) + 1
            chosen.append(it)
    ids = {id(x) for x in chosen}  # fill any gap by score, but never past SOCIAL_MAX per source
    for it in pool:
        if len(chosen) >= target:
            break
        if id(it) not in ids and counts.get(it["source"], 0) < SOCIAL_MAX:
            counts[it["source"]] = counts.get(it["source"], 0) + 1
            chosen.append(it)
    return sorted(chosen, key=lambda x: -x.get("score", 0))[:target]


def collect(days=5, seen=()):
    items, errors = [], []
    with ThreadPoolExecutor(6) as ex:
        for res, err in ex.map(fetch_feed, FEEDS):
            items += res
            if err:
                errors.append(err)
    items += _safe(fetch_hf_papers)
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    keep, urls = [], set(seen)
    for it in items:
        if not it.get("url") or it["url"] in urls or not it.get("title"):
            continue
        d = _date(it["date"])
        if d and d.timestamp() < cutoff:
            continue
        urls.add(it["url"])
        keep.append(it)
    # blogs/newsletters first, then by community score
    keep.sort(key=lambda x: (-x["weight"], -x.get("score", 0), -(_date(x["date"]) or datetime.min.replace(tzinfo=timezone.utc)).timestamp()))
    keep = cap_per_source(keep, BLOG_PER_SOURCE)[:BLOG_TARGET]
    urls |= {it["url"] for it in keep}
    social_raw = []
    for name, fn, args in (("HN", fetch_hn, (days,)), ("Bluesky", fetch_bluesky, (days,)), ("Mastodon", fetch_mastodon, ()),
                           ("Lobsters", fetch_lobsters, ()), ("GitHub", fetch_github, (days,))):
        got = _safe(fn, *args)
        if not got:
            errors.append(f"{name}: no items")
        social_raw += got
    return keep + pick_social(social_raw, urls), errors


if __name__ == "__main__":  # dry run: python3 pipeline/collect.py
    c, e = collect(5, [])
    print(len(c), "candidates;", sum(1 for x in c if x.get("social")), "social; notes:", e)
