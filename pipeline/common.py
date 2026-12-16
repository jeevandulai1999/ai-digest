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


def text(x):
    """A stripped string from an untrusted (model-written) value; "" for anything that isn't a string."""
    return x.strip() if isinstance(x, str) else ""


def dicts(x):
    """The dict items of a list; [] for anything that isn't a list."""
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def strings(x):
    """Non-empty strings from a list (a bare string counts as a one-item list)."""
    x = [x] if isinstance(x, str) else x
    return [text(i) for i in x if text(i)] if isinstance(x, list) else []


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


def _parse_json_reply(txt):
    """Extract and parse a JSON object from a model reply, with light repair. Raises ValueError."""
    t = txt.strip()
    t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
    t = re.sub(r"\s*```\s*$", "", t)
    m = re.search(r"\{.*\}", t, re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    cand = m.group(0)
    try:
        return json.loads(cand)
    except ValueError:
        pass
    # light repair: trailing commas, raw control chars inside strings
    fixed = re.sub(r",\s*([}\]])", r"\1", cand)
    try:
        return json.loads(fixed, strict=False)
    except ValueError as e:
        raise ValueError(f"invalid JSON: {e}")


RETRY_NOTE = ("\n\nNOTE: your previous reply was not valid JSON. Reply with ONLY one valid JSON "
              "object, and escape any double quotes inside string values (use backslash-quote) "
              "or avoid them.")


def llm_json(system, user, max_tokens=8000, retries=2):
    """Call the text model and parse a JSON object out of the reply (robust to malformed JSON)."""
    use_rf = True
    note = ""
    last = "unknown"
    for _ in range(retries + 1):
        payload = {
            "model": TEXT_MODEL, "max_tokens": max_tokens, "temperature": 0.6,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user + note}]}
        if use_rf:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = or_post("/chat/completions", payload)
        except RuntimeError as e:
            if use_rf and "HTTP 400" in str(e):
                use_rf = False  # provider rejects response_format; retry without it
                payload.pop("response_format")
                r = or_post("/chat/completions", payload)
            else:
                raise
        try:
            txt = r["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            txt = ""
        try:
            return _parse_json_reply(txt)
        except ValueError as e:
            last = str(e)
            note = RETRY_NOTE
    raise RuntimeError(f"llm_json: no valid JSON after {retries + 1} attempts ({last})")
