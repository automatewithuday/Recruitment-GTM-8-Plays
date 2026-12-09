"""campaign.json: everything an agency changes. Code carries no thresholds.

for_play(cfg, n) flattens the file for one play: top level, then the active
function's title sets, then plays[n], then opener = openers[n].
"""
import json
from pathlib import Path

REQUIRED = ["slug", "function", "country", "functions", "plays", "openers", "offer_with_candidates", "offer_without"]


def load(path: str | Path) -> dict:
    cfg = json.loads(Path(path).read_text())
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)}")
    if cfg["function"] not in cfg["functions"]:
        raise SystemExit(f"{path}: function {cfg['function']!r} not in functions")
    return cfg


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
