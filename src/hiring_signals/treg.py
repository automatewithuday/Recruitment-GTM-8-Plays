"""Thin wrapper over the authenticated `treg` CLI, through `treg --json call`.

Stdout is one line: {"result": <provider body>, "_treg": {"http_status", "call_id", "charged_micro"}}.
Routed ids (treg.<capability>) run Treg Router Pro by default; `:flash` picks the cheaper route.
Free tier (treg.to/free, read 2026-12-28): 350 free calls a day a team, 50 an hour, and 30 a day (900 a month) on each id in
FREE. A routed id in FREE runs as `<id>:free` first; when the day's quota is out (429 `sponsored_refused`, $0) the id the
caller named runs, paid. `:free` takes the max-cost and strict-filter headers but refuses X-Treg-Route-Verify (422, nothing
counted), so a verified email find stays paid, and it covers $0.01 of provider cost a call, so a body asking more than
FREE_ROWS rows (play 7's 100) goes straight to the paid route.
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
FREE = frozenset({"treg.people.search", "treg.people.email.find", "treg.people.email.verify", "treg.companies.enrich",  # 30 a day each
                  "harvestapi.linkedin.job.get"})  # 200 a day; `daily_free` in the catalog, 2026-12-28
FREE_ROWS = 10  # a free call covers $0.01; row-priced providers charge about $0.001 a row
FREE_FIRST = True


class TregError(RuntimeError):
    pass


def _key(tool: str, params: dict | None, body: dict | None) -> str:
    raw = json.dumps([date.today().isoformat(), tool, params or {}, body or {}], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def call(tool: str, params: dict | None = None, body: dict | None = None,
         headers: dict | None = None, method: str | None = None) -> tuple[dict, float]:
    """GET with params, or POST with a JSON body; `method` forces one (a POST that takes query params). Returns (json, usd charged).
    A routed id in FREE tries the free tier first (see the module docstring) and falls back to the id named."""
    base = tool.split(":")[0]
    if FREE_FIRST and base in FREE and "X-Treg-Route-Verify" not in (headers or {}) and ((body or {}).get("limit") or 0) <= FREE_ROWS:
        try:
            return _call(base + ":free", params, body, headers, method)
        except TregError as e:
            if "sponsored" not in str(e):
                raise
            log.event("free_out", tool=base, error=str(e)[:200])  # today's free quota is used up: the paid route runs
    return _call(tool, params, body, headers, method)


def _call(tool: str, params: dict | None, body: dict | None, headers: dict | None, method: str | None) -> tuple[dict, float]:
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
        if "sponsored" not in str(e):  # a free quota that is out is not an error: `call` logs it as free_out and pays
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
