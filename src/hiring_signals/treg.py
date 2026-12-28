"""Thin wrapper over the authenticated `treg` CLI, through `treg --json call`.

Stdout is one line: {"result": <provider body>, "_treg": {"http_status", "call_id", "charged_micro"}}.
Routed ids (treg.<capability>) run Treg Router Pro by default; `:flash` picks the cheaper route.
Every call carries an Idempotency-Key from its inputs and today's date: the timeout retry and a same-day rerun replay
free, and a new day gets fresh data (treg keeps keys 24 hours, so without the date a daily run got yesterday's answer).
"""
import hashlib
import json
import subprocess
import sys
from datetime import date

from . import log

last_call_id: str | None = None  # ponytail: the latest call id, for `treg mark`/`feedback` by hand; no plumbing


class TregError(RuntimeError):
    pass


def _key(tool: str, params: dict | None, body: dict | None) -> str:
    raw = json.dumps([date.today().isoformat(), tool, params or {}, body or {}], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def call(tool: str, params: dict | None = None, body: dict | None = None,
         headers: dict | None = None, method: str | None = None) -> tuple[dict, float]:
    """GET with params, or POST with a JSON body; `method` forces one (a POST that takes query params). Returns (json, usd charged)."""
    global last_call_id
    argv = ["treg", "--json", "call", tool] + (["--method", method] if method else [])
    for k, v in (params or {}).items():
        argv += ["-p", f"{k}={v}"]
    if body is not None:
        argv += ["--data", json.dumps(body)]
    for k, v in {"Idempotency-Key": _key(tool, params, body), **(headers or {})}.items():  # a caller's key wins (routes salts its own)
        argv += ["-H", f"{k}: {v}"]
    t0 = log.now_ms()
    r = subprocess.run(argv, capture_output=True, text=True)
    if r.returncode != 0 and "Timeout" in r.stderr:
        r = subprocess.run(argv, capture_output=True, text=True)  # same key: a replay, not a second charge
    out = r.stdout.strip()
    try:
        return _parse(tool, out, r, t0)
    except TregError as e:
        log.event("error", tool=tool, call_id=last_call_id, ms=log.now_ms() - t0, error=str(e)[:300])
        raise


def _parse(tool: str, out: str, r, t0: int) -> tuple[dict, float]:
    global last_call_id
    if not out.startswith('{"result"'):
        if r.returncode != 0 and not out:
            raise TregError(r.stderr.strip()[-500:])
        raise TregError(f"treg CLI too old for --json (run `treg update`): {out[:200] or r.stderr.strip()[-200:]}")
    j = json.loads(out)
    tr = j.get("_treg") or {}
    last_call_id = tr.get("call_id")
    data = j.get("result")
    status = tr.get("http_status") or 200
    usd = (tr.get("charged_micro") or 0) / 1e6
    if status >= 400:
        msg = data.get("message") or data.get("detail") or data.get("error") if isinstance(data, dict) else data
        raise TregError(f"{tool}: {status} {msg}")
    if isinstance(data, dict) and data.get("error"):  # provider 4xx arrives inside a 200
        raise TregError(f"{tool}: {data['error']}")
    inner = (data.get("_treg") or {}) if isinstance(data, dict) else {}  # route variant rides in a header only, not here
    notes = {k: inner[k] for k in ("incomplete", "ignored_filters", "strict_filtered") if inner.get(k)}
    if set(notes) - {"strict_filtered"} or (notes.get("strict_filtered") or {}).get("removed"):  # "removed 0" is no news; the log keeps every note
        print(f"treg {tool}: " + " ".join(f"{k}={v}" for k, v in notes.items()), file=sys.stderr)
    log.event("call", tool=tool, status=status, usd=usd, call_id=last_call_id, ms=log.now_ms() - t0, **({"notes": notes} if notes else {}))
    return data, usd
