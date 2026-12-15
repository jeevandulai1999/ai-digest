# Context Window

An AI-engineering news digest and two-host podcast, generated automatically from public sources and published with GitHub Pages: <https://jeevandulai1999.github.io/ai-digest/>

The content is AI-generated and the hosts (Maya and Theo) are AI voices. See the site's About page.

## Two issue types

| | Weekly (Thursdays, UTC) | Daily brief (all other days) |
| --- | --- | --- |
| Look-back | 7 days | 2 days |
| Seen-URL list | ignored (recaps the week's biggest stories) | excluded |
| Content | 14-18 stories, all sections incl. "Trending Now", try-this | 4-7 stories, "Top stories" and optional "Trending Now", 2-3 bullet tl;dr, 1-2 sentence bodies + a "why" |
| Audio / script | two-host podcast (~11 min) | none |
| `kind` in post JSON | `weekly` | `daily` |

If a daily run finds fewer than 5 candidates it prints why, writes nothing and exits 0. Posts without `kind` (old data) are treated as weekly.

## Pipeline (`pipeline/`, Python stdlib only)

| File | Role |
| --- | --- |
| `collect.py` | Gathers ~65 blog/newsletter items (RSS/Atom, HF Daily Papers) and ~45 social-signal items (Hacker News, Bluesky, Mastodon trends, Lobsters, GitHub rising repos). Every source fails soft. |
| `editorial.py` | LLM step 1: ranks and merges candidates into a digest (with a "Trending Now" section). LLM step 2: writes the ~11 min two-host script (1,700+ words; one expansion call if the first draft has under 1,600). |
| `audio.py` | Text-to-speech and MP3 assembly. |
| `sitegen.py` | Builds `index.html`, `archive.html`, `about.html`, `posts/*.html`, `feed.xml` and `podcast.xml` from `data/posts/*.json`. |
| `run.py` | Orchestrates the above. |
| `common.py` | Config, HTTP and OpenRouter helpers. |

Models are called through OpenRouter. The key is read from `OPENROUTER_API_KEY` and is never printed or written.

## Running

```sh
python3 pipeline/run.py                  # --mode auto: weekly on Thursdays (with audio, TTS costs money), else daily brief
python3 pipeline/run.py --mode weekly    # force the weekly issue
python3 pipeline/run.py --mode daily     # force a daily brief (never any audio)
python3 pipeline/run.py --no-audio       # weekly digest and site only
python3 pipeline/run.py --date 2026-01-31 --days 3   # --days overrides the look-back
python3 pipeline/sitegen.py              # rebuild the site from existing data, no network
python3 pipeline/collect.py              # dry run of collection (network, no LLM)
```

## Publishing

```sh
scripts/publish.sh [run.py args]
```

Runs `pipeline/run.py` (arguments pass through), then `git add -A`, commits `Issue YYYY-MM-DD` and pushes to `origin main`. It exits non-zero if any step fails. On a skipped daily there is nothing to commit and it just pushes.

The scheduled job (`/opt/data/scripts/context_window.sh`, outside the repo) clones to a temp dir, runs `run.py` in auto mode, commits and pushes. A skipped daily exits 0 with empty stdout; otherwise its last line is `Weekly issue: <url>` or `Daily brief: <url>`.

## Site

Home shows the latest weekly (with player) and the last 7 daily briefs. The archive lists everything with All/Weekly/Daily filter buttons (vanilla JS; without JS all entries show). `feed.xml` has both kinds; `podcast.xml` has only items with audio.

## Layout

`data/posts/*.json` holds the source of truth for each issue, `data/seen.json` tracks used links, `episodes/*.mp3` the audio, and the generated HTML and feeds live at the repo root for GitHub Pages.
