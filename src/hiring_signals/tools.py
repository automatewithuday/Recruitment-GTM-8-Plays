"""hiring-signals tools: what the plays called, what it cost, what failed. Reads runs/log.jsonl (log.py), free.

The directory of tools, caps and limits is TOOLS.md, written by hand; the drift check here names any
tool the log saw that TOOLS.md does not mention, and any TOOLS.md tool not called in the window.
"""
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

from . import log

DIRECTORY = Path("TOOLS.md")
_ID = re.compile(r"`([a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*){2,}(?::[a-z]+)?)`")  # `hirebase.jobs.search`, `treg.people.search:flash`; two dots at least and every segment starts with a letter, so `companies.jobs` in prose and `plays.1.max_departure_days` are not tools


def base(tool: str) -> str:
    return tool.split(":")[0]


def directory_ids(path: Path | None = None) -> set[str]:
    path = path or DIRECTORY  # read at call time so a test can point it elsewhere
    return {base(m) for m in _ID.findall(path.read_text())} if path.exists() else set()


def summary(since: str | None = None) -> str:
    events = log.read(since, kinds=("call", "error"))
    if not events:
        ids = sorted(directory_ids())
        return "no treg calls logged yet" + (f"; {DIRECTORY} lists {len(ids)} tools" if ids else "")
    per: dict[str, dict] = defaultdict(lambda: {"calls": 0, "errors": 0, "usd": 0.0, "ms": [], "plays": set()})
    for e in events:
        t = per[e.get("tool") or "?"]
        t["calls" if e["kind"] == "call" else "errors"] += 1
        t["usd"] += e.get("usd") or 0
        if e.get("ms") is not None:
            t["ms"].append(e["ms"])
        if e.get("play") is not None:
            t["plays"].add(str(e["play"]))
    rows = sorted(per.items(), key=lambda kv: -kv[1]["usd"])
    w = max(len(k) for k, _ in rows)
    out = [f"{'tool':{w}}  calls  errors    spend  med ms  plays"]
    for k, t in rows:
        ms = f"{int(median(t['ms']))}" if t["ms"] else "-"
        out.append(f"{k:{w}}  {t['calls']:5}  {t['errors']:6}  ${t['usd']:7.4f}  {ms:>6}  {','.join(sorted(t['plays'], key=lambda p: (len(p), p)))}")
    out.append(f"{'total':{w}}  {sum(t['calls'] for _, t in rows):5}  {sum(t['errors'] for _, t in rows):6}  ${sum(t['usd'] for _, t in rows):7.4f}")
    known = directory_ids()
    if known:
        seen = {base(k) for k, _ in rows if k != "?" and not k.startswith("claude ")}
        if missing := sorted(seen - known):
            out.append(f"not in {DIRECTORY}: {', '.join(missing)}  → add a row")
        if idle := sorted(known - seen):
            out.append(f"in {DIRECTORY}, not called{' since ' + since if since else ''}: {', '.join(idle)}")
    return "\n".join(out)


def errors(since: str | None = None) -> str:
    events = log.read(since, kinds=("error", "row_error", "discovery_error", "discovery_incomplete", "budget"))
    if not events:
        return "no errors logged" + (f" since {since}" if since else "")
    return "\n".join(f"{e['ts'][:16]}  p{e.get('play', '?')}  {e['kind']:20}  {e.get('tool') or e.get('domain') or ''}  {e.get('error') or e.get('reason') or ''}"[:220]
                     for e in reversed(events))
