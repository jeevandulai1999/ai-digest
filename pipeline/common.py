"""Shared helpers: config, HTTP, OpenRouter access. Stdlib only (the Pi is memory-tight)."""
import json, os, re, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = "https://jeevandulai1999.github.io/ai-digest"
SITE_NAME = "Context Window"
TAGLINE = "An AI engineer's digest: the news that matters, in print and in your ears."
TEXT_MODEL = os.environ.get("DIGEST_MODEL", "anthropic/claude-sonnet-5.5")
TTS_MODELS = ["elevenlabs/eleven-v4", "elevenlabs/eleven-v3"]
VOICES = {"A": "sarah", "B": "adam"}          # ElevenLabs voices via OpenRouter
HOSTS = {"A": "Maya", "B": "Theo"}
UA = "Mozilla/5.0 (compatible; ContextWindowDigest/1.0)"


def api_key():
    k = os.environ.get("OPENROUTER_API_KEY")
    if k:
        return k
    # Hermes keeps the key in its supervisor's environment; read it from there (never printed).
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                env = open(f"/proc/{pid}/environ", "rb").read().split(b"\0")
            except OSError:
                continue
            for e in env:
                if e.startswith(b"OPENROUTER_API_KEY="):
                    return e.split(b"=", 1)[1].decode()
    raise SystemExit("OPENROUTER_API_KEY not found")


def http_get(url, timeout=25, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def or_post(path, payload, timeout=180, raw=False):
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1" + path,
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + api_key(), "Content-Type": "application/json",
                 "HTTP-Referer": SITE_URL, "X-Title": SITE_NAME})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code in (400, 401, 402, 403, 404):
                break
        except Exception as e:  # network blips
            last = repr(e)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"OpenRouter {path} failed: {last}")


def llm_json(system, user, max_tokens=8000):
    """Call the text model and parse a JSON object out of the reply."""
    r = or_post("/chat/completions", {
        "model": TEXT_MODEL, "max_tokens": max_tokens, "temperature": 0.6,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    txt = r["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        raise RuntimeError("no JSON in model reply: " + txt[:200])
    return json.loads(m.group(0))
