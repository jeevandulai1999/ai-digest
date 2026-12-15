"""Offline check for common.llm_json (fake replies, no network). Run: python3 scripts/check_llm_json.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import common


def run(replies, reject_rf=False):
    calls = []

    def fake(path, payload, **kw):
        calls.append(payload)
        if reject_rf and "response_format" in payload:
            raise RuntimeError("OpenRouter /chat/completions failed: HTTP 400: b'x'")
        i = min(len(calls) - 1, len(replies) - 1)
        return {"choices": [{"message": {"content": replies[i]}}]}
    common.or_post = fake
    return calls


calls = run(['```json\n{"a": 1}\n```'])
assert common.llm_json("s", "u") == {"a": 1}
assert calls[0]["response_format"] == {"type": "json_object"}

run(['{"a": [1, 2,], "b": "x",}'])
assert common.llm_json("s", "u") == {"a": [1, 2], "b": "x"}

run(['{"a": "line\nbreak"}'])
assert common.llm_json("s", "u")["a"] == "line\nbreak"

calls = run(['{"a": 1}'], reject_rf=True)
assert common.llm_json("s", "u") == {"a": 1}
assert "response_format" not in calls[-1]

bad = '{"a": "he said "hi" ok"}'  # unescaped quotes: unrepairable
calls = run([bad, '{"a": "fixed"}'])
assert common.llm_json("s", "u") == {"a": "fixed"}
assert len(calls) == 2 and "not valid JSON" in calls[1]["messages"][1]["content"]

calls = run([bad])
try:
    common.llm_json("s", "u")
    raise SystemExit("should have failed")
except RuntimeError as e:
    assert "3 attempts" in str(e) and len(calls) == 3
print("all llm_json checks passed")
