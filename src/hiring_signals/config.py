"""campaign.json: everything an agency changes. Code carries no thresholds.

for_play(cfg, n) flattens the file for one play: top level, then the active
function's title sets, then plays[n], then opener = openers[n].
"""
import json
from pathlib import Path

REQUIRED = ["slug", "function", "country", "functions", "plays", "openers", "offer_with_candidates", "offer_without", "icp"]
SETUP_HINT = "run /setup in Claude Code (or fill the icp block by hand)"


def load(path: str | Path) -> dict:
    cfg = json.loads(Path(path).read_text())
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)} → {SETUP_HINT}")
    if cfg["function"] not in cfg["functions"]:
        raise SystemExit(f"{path}: function {cfg['function']!r} not in functions")
    if not str((cfg["icp"] or {}).get("who_we_place") or "").strip():
        raise SystemExit(f"{path}: icp.who_we_place is empty → {SETUP_HINT}")
    return cfg


def icp_line(cfg: dict) -> str:
    i = cfg["icp"]
    return f"places {i['who_we_place']} for {i.get('for_whom') or '?'} · {i.get('geos') or cfg['country']}"


def for_play(cfg: dict, n: int) -> dict:
    flat = {**cfg, **cfg["functions"][cfg["function"]], **cfg["plays"].get(str(n), {})}
    flat["play"] = n
    flat["opener"] = cfg["openers"].get(str(n), "")
    flat.setdefault("max_companies", 5)
    flat.setdefault("employees", [1, 100000])
    flat.setdefault("industries_out", [])
    flat.setdefault("suppression_file", "runs/suppression.csv")
    flat.setdefault("candidates_file", "runs/talent-map/candidates.csv")
    return flat
