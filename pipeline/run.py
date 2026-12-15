"""Entry point.  python pipeline/run.py [--mode weekly|daily|auto] [--no-audio] [--date YYYY-MM-DD] [--days N]
weekly (Thursdays): 7-day recap, ignores the seen-URL list, 14-18 stories, two-host podcast.
daily (other days): 2-day brief, excludes seen URLs, 4-7 stories, text only (no script, no audio).
Collect -> write digest -> (weekly: script -> TTS) -> rebuild site. Caller commits & pushes."""
import argparse, json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

MIN_DAILY = 5
MIN_WEEKLY = 8


def pick_mode(mode, date_str):
    """auto = weekly if the date's weekday is Thursday (UTC), else daily."""
    if mode != "auto":
        return mode
    return "weekly" if datetime.strptime(date_str, "%Y-%m-%d").weekday() == 3 else "daily"


def main():
    import collect, editorial, audio, sitegen
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["weekly", "daily", "auto"], default="auto")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--days", type=int, default=None, help="override look-back (default: 7 weekly, 2 daily)")
    a = ap.parse_args()

    kind = pick_mode(a.mode, a.date)
    days = a.days or (7 if kind == "weekly" else 2)
    print(f"mode: {kind}; look-back: {days} days")

    os.makedirs(f"{ROOT}/data/posts", exist_ok=True)
    seen_path = f"{ROOT}/data/seen.json"
    seen = json.load(open(seen_path)) if os.path.exists(seen_path) else []
    # Weekly recaps the week's biggest stories even if a daily brief already linked them.
    cands, errs = collect.collect(days, [] if kind == "weekly" else seen)
    print(f"candidates: {len(cands)}; feed errors: {errs}")
    if kind == "daily" and len(cands) < MIN_DAILY:
        print(f"skipped, too few candidates ({len(cands)} < {MIN_DAILY}); no daily brief written")
        return
    if kind == "weekly" and len(cands) < MIN_WEEKLY:
        sys.exit("too few candidates; aborting")

    digest = editorial.write_digest(cands, a.date, kind)
    used = {l["url"] for s in digest["sections"] for st in s["stories"] for l in st["links"]}
    post = {"date": a.date, "kind": kind, **digest}
    print("title:", post["title"], "| stories:", sum(len(s["stories"]) for s in digest["sections"]))

    if kind == "weekly" and not a.no_audio:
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


if __name__ == "__main__":
    main()
