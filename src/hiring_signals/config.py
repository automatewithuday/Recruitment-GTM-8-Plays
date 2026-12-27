"""campaign.json + config/icp.yaml: everything an agency changes. Code carries no thresholds.

campaign.json holds the copy and the per-play thresholds: function title sets, openers, offer
lines, stale_days, growth_pct. config/icp.yaml holds who to target, written in each provider's
own filter vocabulary (hirebase, icypeas, blitzapi, aiark).

for_play(cfg, n) flattens both for one play: top level, the active function's title sets,
plays[n], opener = openers[n], and filters = the ICP's filters with plays[n] overrides applied.
provider(cfg, name) is one provider's filters merged across dimensions, ready to spread into a call.
"""
import json
import re
from copy import deepcopy
from pathlib import Path

import yaml

REQUIRED = ["slug", "function", "functions", "plays", "openers", "offer_with_candidates", "offer_without"]
SETUP_HINT = "run /setup in Claude Code (or write config/icp.yaml from config/icp.example.yaml)"


def load(path: str | Path) -> dict:
    path = Path(path)
    cfg = json.loads(path.read_text())
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)}")
    if cfg["function"] not in cfg["functions"]:
        raise SystemExit(f"{path}: function {cfg['function']!r} not in functions")
    icp_path = path.parent / cfg.get("icp_file", "config/icp.yaml")
    if not icp_path.exists():
        raise SystemExit(f"{icp_path}: missing → {SETUP_HINT}")
    icp = yaml.safe_load(icp_path.read_text()) or {}
    if not str((icp.get("statement") or {}).get("who_we_place") or "").strip():
        raise SystemExit(f"{icp_path}: statement.who_we_place is empty → {SETUP_HINT}")
    if not icp.get("filters"):
        raise SystemExit(f"{icp_path}: no filters → {SETUP_HINT}")
    cfg["icp"] = icp
    cfg["icp_path"] = str(icp_path)
    return cfg


def filters(icp: dict, n: int) -> dict:
    """filters[dimension][provider] for play n: the ICP's filters with plays[n] overrides, provider block by provider block."""
    out = deepcopy(icp["filters"])
    for dim, provs in ((icp.get("plays") or {}).get(str(n)) or {}).items():
        out.setdefault(dim, {}).update(deepcopy(provs))
    return out


def provider(cfg: dict, name: str) -> dict:
    """One provider's filters merged across dimensions, e.g. provider(cfg, "icypeas") -> {location, headcount, industry}."""
    out: dict = {}
    for dim in cfg["filters"].values():
        out.update(dim.get(name) or {})
    return out


def exclude_text(cfg: dict) -> re.Pattern | None:
    """The ICP's `filters.description.code.exclude_regex`: words in a post that mean the agency turns the work down
    (cleared and defense work by default). Applied by the code, so it sits under the `code` provider."""
    pat = provider(cfg, "code").get("exclude_regex")
    return re.compile(pat, re.I) if pat else None


def for_play(cfg: dict, n: int) -> dict:
    flat = {**cfg, **cfg["functions"][cfg["function"]], **cfg["plays"].get(str(n), {})}
    flat["play"] = n
    flat["opener"] = cfg["openers"].get(str(n), "")
    flat["filters"] = filters(cfg["icp"], n)
    flat.setdefault("max_companies", 5)
    flat.setdefault("suppression_file", "runs/suppression.csv")
    flat.setdefault("candidates_file", "runs/talent-map/candidates.csv")
    return flat


def icp_line(cfg: dict) -> str:
    s = cfg["icp"]["statement"]
    return f"places {s['who_we_place']} for {s.get('for_whom') or '?'}"


def in_list(value: str | None, wanted: list[str] | None) -> bool:
    """Case-insensitive substring match either way; an empty wanted list passes everything."""
    if not wanted:
        return True
    v = (value or "").lower()
    return any(w.lower() in v or v in w.lower() for w in wanted if w)
