"""Offline check for digest normalisation and defensive rendering (fake dicts, no network).
Run: python3 scripts/check_digest.py"""
import glob, json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import editorial, sitegen

CANDS = [{"source": f"Src{i}", "url": f"https://example.com/{i}", "title": "t", "snippet": "s"} for i in range(4)]
OK = {"headline": "H", "body": "B", "why": "W", "ids": [0]}


def digest(reply, kind="weekly"):
    editorial.llm_json = lambda *a, **k: json.loads(json.dumps(reply))
    return editorial.write_digest(CANDS, "2026-01-01", kind)


def fails(reply, kind):
    try:
        digest(reply, kind)
    except ValueError as e:
        assert "usable stories" in str(e), e
    else:
        raise AssertionError(f"should have failed: {kind} {reply}")


messy = {
    "tldr": "one takeaway",
    "sections": ["junk", None, {"name": "Empty"}, {"stories": "junk"}, {"stories": [
        {"headline": "no why", "body": "B"},  # the production crash
        {"headline": "null fields", "body": "B", "why": None, "ids": None},
        {"headline": "odd types", "body": "B", "why": 7, "ids": 2},
        {"headline": "odd ids", "body": "B", "ids": ["1", True, 99]},
        {"headline": "no body"}, {"body": "no headline"}, {"headline": " ", "body": "B"},
        {"headline": ["x"], "body": "B"}, "junk", OK]}],
    "try_this": ["junk", {"ids": [1]}, {"text": "do it"}],
}
for kind in ("weekly", "daily"):
    d = digest(messy, kind)
    [sec] = d["sections"]
    assert sec["name"] == "Top stories" and len(sec["stories"]) == 5
    assert [s["why"] for s in sec["stories"]] == ["", "", "", "", "W"]
    assert [s["links"] for s in sec["stories"][:4]] == [[], [], [], []]
    assert sec["stories"][-1]["links"] == [{"label": "Src0", "url": "https://example.com/0"}]
    assert d["tldr"] == ["one takeaway"] and d["title"]
    assert d.get("try_this") == (None if kind == "daily" else [{"text": "do it", "links": []}])
    assert "Why it matters: W" in editorial.digest_as_text(d)
    assert editorial.digest_as_text(d).count("Why it matters") == 1

# too few usable stories: a clear error, including when whole fields are missing or the wrong type
for kind in ("weekly", "daily"):
    for bad in ({}, {"sections": None}, {"sections": {"name": "x"}}, {"sections": [{"stories": [OK, OK, {"headline": "x"}]}]}):
        fails(bad, kind)
# daily: stories beyond the two-section cap don't count towards the minimum
fails({"sections": [{"stories": [OK]}] * 3}, "daily")

# rendering raw, un-normalised data
for why in ({}, {"why": ""}, {"why": "  "}, {"why": None}, {"why": 3}):
    assert "Why it matters" not in sitegen.story_html({"headline": "H", "body": "B", **why})
assert "Why it matters" in sitegen.story_html(OK)
for bad in (None, "x", {}, {"headline": "H"}, {"body": "B"}, {"headline": 1, "body": "B"}):
    assert sitegen.story_html(bad) == "", bad
assert "Sources" not in sitegen.story_html({"headline": "H", "body": "B", "links": ["x", {}, {"url": 5}]})

# full site build over broken saved posts, in a temp dir
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(f"{tmp}/data/posts")
    posts = [
        {"date": "2026-01-01"},
        {"date": "2026-01-02", "title": None, "tldr": None, "sections": "junk", "audio": {}, "script": [{}], "try_this": [{}]},
        {"date": "2026-01-03", "audio": {"file": "a.mp3"}, "script": [{"speaker": "Z", "text": "x"}],
         "sections": [None, {"stories": [None, {}]}, {"name": None, "stories": [{"headline": "Kept", "body": "B"}]}]},
    ]
    for p in posts:
        with open(f"{tmp}/data/posts/{p['date']}.json", "w") as f:
            json.dump(p, f)
    sitegen.ROOT = tmp
    sitegen.build()
    assert len(glob.glob(f"{tmp}/posts/*.html")) == 3
    with open(f"{tmp}/posts/2026-01-03.html") as f:
        page = f.read()
    assert "Kept" in page and "Top story" in page and "Why it matters" not in page
print("all digest checks passed")
