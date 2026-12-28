"""One append-only JSONL log of every treg call, LLM failure, row error and run: runs/log.jsonl.

Each line: {"ts", "kind", <context: play, slug>, ...fields}. kinds: call, error (a treg or claude -p call failed), free_out (the day's free quota on a routed id is used up; the paid route ran),
row_error (one row's contact, email or skill step failed), discovery_error (one company skipped during discovery),
discovery_incomplete (targets not cached: a rerun discovers again), budget, run.
`hiring-signals tools` reads it back: spend and errors per tool, and the drift check against TOOLS.md.
runs/ is gitignored, so every agency keeps its own log.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

LOG = Path("runs/log.jsonl")
_ctx: dict = {}


def context(**kw) -> None:
    """Set play and slug for every event that follows (cli sets it once per run)."""
    _ctx.update({k: v for k, v in kw.items() if v is not None})


def event(kind: str, **fields) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": kind, **_ctx, **fields}
    with LOG.open("a") as f:
        f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")


def read(since: str | None = None, kinds: tuple[str, ...] | None = None) -> list[dict]:
    """Events from the log, oldest first; `since` is an ISO date, `kinds` filters on kind."""
    if not LOG.exists():
        return []
    out = []
    for raw in LOG.read_text().splitlines():
        try:
            e = json.loads(raw)
        except json.JSONDecodeError:
            continue  # a half-written line: skip, never crash a report
        if since and e.get("ts", "")[:10] < since:
            continue
        if kinds and e.get("kind") not in kinds:
            continue
        out.append(e)
    return out


def now_ms() -> int:
    return int(time.monotonic() * 1000)
