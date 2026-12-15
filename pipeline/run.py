"""Entry point.  python pipeline/run.py [--no-audio] [--date YYYY-MM-DD] [--days N]
Collect -> write digest -> write podcast script -> TTS -> rebuild site. Caller commits & pushes."""
import argparse, json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT
import collect, editorial, audio, sitegen

ap = argparse.ArgumentParser()
ap.add_argument("--no-audio", action="store_true")
ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
ap.add_argument("--days", type=int, default=5)
a = ap.parse_args()

os.makedirs(f"{ROOT}/data/posts", exist_ok=True)
seen_path = f"{ROOT}/data/seen.json"
seen = json.load(open(seen_path)) if os.path.exists(seen_path) else []
cands, errs = collect.collect(a.days, seen)
print(f"candidates: {len(cands)}; feed errors: {errs}")
if len(cands) < 8:
    sys.exit("too few candidates; aborting")

digest = editorial.write_digest(cands, a.date)
used = {l["url"] for s in digest["sections"] for st in s["stories"] for l in st["links"]}
post = {"date": a.date, **digest}
print("title:", post["title"], "| stories:", sum(len(s["stories"]) for s in digest["sections"]))

if not a.no_audio:
    turns = editorial.write_script(digest)
    words = sum(len(t["text"].split()) for t in turns)
    chars = sum(len(t["text"]) for t in turns)
    print(f"script: {len(turns)} turns, {words} words, {chars} chars")
    post["script"] = turns
    rel = f"episodes/{a.date}.mp3"
    os.makedirs(f"{ROOT}/episodes", exist_ok=True)
    dur = audio.make_audio(turns, f"{ROOT}/{rel}")
    post["audio"] = {"file": rel, "bytes": os.path.getsize(f"{ROOT}/{rel}"), "duration": dur}
    print(f"audio: {dur/60:.1f} min, {post['audio']['bytes']/1e6:.1f} MB")

json.dump(post, open(f"{ROOT}/data/posts/{a.date}.json", "w"), indent=1)
json.dump(sorted(set(seen) | used)[-1500:], open(seen_path, "w"))
sitegen.build()
print("site built")
