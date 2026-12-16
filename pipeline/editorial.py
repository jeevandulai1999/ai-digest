"""LLM editorial layer: rank/cluster candidates into a digest, then write the two-host script."""
import json
from common import llm_json, text, dicts, strings, HOSTS, SITE_NAME

DIGEST_SYS = f"""You are the editor of "{SITE_NAME}", a newsletter for working AI engineers (people who build with LLMs: agents, RAG, inference, evals, open-weights models, tooling).
From a numbered list of candidate stories, write the issue. Rules:
- Merge duplicates/same-event items into ONE story; cite every candidate id you used.
- Rank for an engineer's usefulness: new models with usable licences, APIs/SDK/tool releases, infra/inference advances, solid papers, hands-on lessons beat funding news, CEO interviews and hype.
- Only use facts present in the candidate titles/snippets. Never invent numbers, benchmarks or quotes. If a snippet is thin, say less.
- Be concrete and plain-spoken. No hype words, no filler.
- Each story: a headline, 2-4 sentence 'body', and one-sentence 'why' (why it matters to someone building with AI).
- Candidates tagged [SOCIAL] come from social platforms (Hacker News, Bluesky, Mastodon, Lobsters, GitHub rising repos) and show what the AI community is actually reacting to. Use them two ways: (1) as a signal to rank a story higher, mentioning the buzz in the story ('this is the most-discussed...') only using the engagement numbers in the snippet; (2) put the 3-6 most notable social-first items (viral threads, debates, fast-rising repos, community reactions) in a dedicated section named "Trending Now". Never present a social claim as established fact; attribute it ("a Bluesky thread argues...").
- SOURCE DIVERSITY: do not let one source supply more than ~2 of the stories in an issue (count a story for every source it cites), unless that source is the primary source for a major release. Prefer primary sources (lab blogs, release notes, GitHub releases) as the FIRST link of a story and cite independent coverage second. Individual commentators (e.g. Simon Willison) are one voice among many, not the backbone: use them for added colour, and when a claim is only reported by a single commentator or outlet, say so in the story ("according to X").
- This is the WEEKLY issue: the candidates span the last 7 days, so recap the week's biggest stories.
- Pick 14-18 stories total across sections from: Trending Now, Models, Tools & Infra, Agents & Apps, Papers Worth Reading, Industry (use only sections that have content; put Trending Now second, right after Models if there is a major model release, else first).
- 'try_this': 2-3 concrete things to try this week, each tied to a story.
- 'tldr': 3 bullet strings, the most important takeaways.
- 'title': a short, specific issue title (no issue numbers).
Return ONLY JSON: {{"title":str,"tldr":[str],"sections":[{{"name":str,"stories":[{{"headline":str,"body":str,"why":str,"ids":[int]}}]}}],"try_this":[{{"text":str,"ids":[int]}}]}}"""

DAILY_SYS = f"""You are the editor of "{SITE_NAME}", writing the short DAILY BRIEF (text only) for working AI engineers (agents, RAG, inference, evals, open-weights models, tooling).
From a numbered list of candidate stories, write a compact brief. Rules:
- Merge duplicates/same-event items into ONE story; cite every candidate id you used.
- Rank for an engineer's usefulness: new models with usable licences, APIs/SDK/tool releases, infra advances, solid papers, hands-on lessons beat funding news and hype.
- Only use facts present in the candidate titles/snippets. Never invent numbers, benchmarks or quotes. If a snippet is thin, say less.
- Plain-spoken, concrete, no hype words, no filler.
- SOURCE DIVERSITY: do not let one source supply more than ~1-2 of the stories in the brief (count a story for every source it cites), unless that source is the primary source for a major release. Prefer primary sources (lab blogs, release notes, GitHub releases) as the FIRST link of a story and cite independent coverage second. Individual commentators (e.g. Simon Willison) are one voice among many, not the backbone: use them for added colour, and when a claim is only reported by a single commentator or outlet, say so in the story ("according to X").
- Pick 4-7 stories total. Each story: a headline, a 'body' of 1-2 sentences, and a one-sentence 'why' (why it matters to someone building with AI).
- Candidates tagged [SOCIAL] come from social platforms (Hacker News, Bluesky, Mastodon, Lobsters, GitHub rising repos). Use only the engagement numbers in the snippet. Never present a social claim as established fact; attribute it ("a Bluesky thread argues...").
- At most 2 sections: "Top stories" and, only if there are notable social-first items, "Trending Now" (1-3 stories, second). Put non-social news in "Top stories".
- 'tldr': 2-3 bullet strings that together read as a 2-sentence summary of the day.
- 'title': a short, specific title (no issue numbers, no dates).
- Do not include try_this.
Return ONLY JSON: {{"title":str,"tldr":[str],"sections":[{{"name":str,"stories":[{{"headline":str,"body":str,"why":str,"ids":[int]}}]}}]}}"""

SCRIPT_SYS = f"""You write a podcast script for "{SITE_NAME}": a ~11 minute (1,800-2,000 words; do not stop short of 1,700) conversation between two hosts, {HOSTS['A']} (speaker A, lead, structured, warm) and {HOSTS['B']} (speaker B, practitioner, curious, a little skeptical, dry humour).
Rules:
- Cover the digest's top stories in depth, give 'Trending Now' its own segment about what the community is buzzing about, quickly skim the rest. Open with a hook and a one-line welcome; close with the 'try this' items and a short sign-off.
- Natural spoken language: contractions, reactions, occasional interruptions, hosts building on each other. Not a read-out of the article; explain *why it matters* and add practical intuition, but NEVER add facts that aren't in the digest.
- Written for the ear: spell out acronyms and symbols as they're spoken ("R-A-G" is fine, "retrieval-augmented generation" first time), write numbers as words when natural, no URLs, no markdown, no stage directions, no sound-effect tags.
- Each turn 1-4 sentences. Alternate speakers naturally.
Return ONLY JSON: {{"turns":[{{"speaker":"A"|"B","text":str}}]}}"""


MIN_STORIES = 3


def normalise_digest(d, cands, date_str, kind="weekly"):
    """Turn the model's parsed reply into the shape the rest of the pipeline relies on."""
    daily = kind == "daily"
    d = d if isinstance(d, dict) else {}

    # Map ids -> real URLs (the model never writes URLs itself, so no hallucinated links)
    def links(ids):
        out, seen = [], set()
        for i in (ids if isinstance(ids, list) else [])[:3]:
            if type(i) is int and 0 <= i < len(cands) and cands[i]["url"] not in seen:
                seen.add(cands[i]["url"])
                out.append({"label": cands[i]["source"], "url": cands[i]["url"]})
        return out

    sections = []
    for s in dicts(d.get("sections")):
        stories = [{"headline": text(st.get("headline")), "body": text(st.get("body")),
                    "why": text(st.get("why")), "links": links(st.get("ids"))}
                   for st in dicts(s.get("stories")) if text(st.get("headline")) and text(st.get("body"))]
        if stories:
            sections.append({"name": text(s.get("name")) or "Top stories", "stories": stories})
    if daily:  # enforce the short format even if the model overshoots
        sections = sections[:2]
    count = sum(len(s["stories"]) for s in sections)
    if count < MIN_STORIES:
        raise ValueError(f"{kind} digest has only {count} usable stories "
                         f"(need {MIN_STORIES}, each with a headline and body)")

    tldr = strings(d.get("tldr"))
    out = {"title": text(d.get("title")) or f"{'Daily brief' if daily else 'Weekly issue'}, {date_str}",
           "tldr": tldr[:3] if daily else tldr, "sections": sections}
    tries = [{"text": text(t.get("text")), "links": links(t.get("ids"))}
             for t in dicts(d.get("try_this")) if text(t.get("text"))]
    if tries and not daily:
        out["try_this"] = tries
    return out


def write_digest(cands, date_str, kind="weekly"):
    daily = kind == "daily"
    listing = "\n".join(f"[{i}] ({c['source']}){' [SOCIAL]' if c.get('social') else ''} {c['title']} :: {c['snippet'][:300]}" for i, c in enumerate(cands))
    d = llm_json(DAILY_SYS if daily else DIGEST_SYS, f"{'Brief' if daily else 'Issue'} date: {date_str}\nCandidates:\n{listing}",
                 max_tokens=3000 if daily else 8000)
    return normalise_digest(d, cands, date_str, kind)


def digest_as_text(d):
    parts = [d["title"], "Key takeaways: " + " ".join(d["tldr"])]
    for s in d["sections"]:
        parts.append(f"## {s['name']}")
        for st in s["stories"]:
            why = f" Why it matters: {st['why']}" if st.get("why") else ""
            parts.append(f"- {st['headline']}: {st['body']}{why}")
    parts.append("Try this week: " + " ".join(t["text"] for t in d.get("try_this", [])))
    return "\n".join(parts)


MIN_WORDS = 1600
EXPAND_SYS = f"""You expand a podcast script for "{SITE_NAME}" between {HOSTS['A']} (speaker A) and {HOSTS['B']} (speaker B).
The script you receive is too short. Rewrite it as a longer conversation of 1,800-2,000 words (never under 1,700), keeping the same stories, order, voices and JSON shape.
Add depth and practical intuition (how an engineer would think about it, trade-offs, what to watch for, small worked examples in words), more natural back-and-forth and reactions. Do NOT add facts, numbers, names or claims that are not already in the script or digest.
Same spoken-language rules: no URLs, no markdown, no stage directions. Each turn 1-4 sentences.
Return ONLY JSON: {{"turns":[{{"speaker":"A"|"B","text":str}}]}}"""


def _clean_turns(s):
    return [t for t in s.get("turns", []) if isinstance(t, dict) and t.get("text", "").strip() and t.get("speaker") in ("A", "B")]


def _words(turns):
    return sum(len(t["text"].split()) for t in turns)


def write_script(d):
    digest = digest_as_text(d)
    turns = _clean_turns(llm_json(SCRIPT_SYS, "Digest:\n" + digest, max_tokens=9000))
    if _words(turns) < MIN_WORDS:
        try:  # ONE follow-up call; keep whichever version is longer
            longer = _clean_turns(llm_json(
                EXPAND_SYS, "Digest:\n" + digest + "\n\nCurrent script (JSON):\n" + json.dumps({"turns": turns}), max_tokens=9000))
            if _words(longer) > _words(turns):
                turns = longer
        except Exception as e:
            print("script expansion failed, using first draft:", type(e).__name__)
    return turns
