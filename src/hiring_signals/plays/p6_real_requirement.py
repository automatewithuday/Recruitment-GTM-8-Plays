"""Play 6, the real requirement: a live post with its description.

Same finder as play 4 but newest first, any age inside max_stale_days, description required
(hirebase rows carry it at no extra cost). Sonnet names the one skill the hire depends on; the opener
names it. Candidates come from the talent map, never invented.
"""
import sys
from datetime import date

from .. import llm, log
from . import p4_stale_opening as p4

NAME = "real requirement"
OWN_USD = p4.OWN_USD
HELP = "live posts with full descriptions; the opener names the skill the role depends on"


def estimate(cfg: dict) -> float:
    return p4.estimate(cfg)


def describe(cfg: dict) -> str:
    return f"{p4.TOOL} {p4.body(_cfg(cfg))} then Sonnet names the core skill"


def _cfg(cfg: dict) -> dict:
    return {**cfg, "require_description": True, "sort_order": "desc"}  # newest first (Uday, 2026-12-23): the post is fresh when read


def _with_skill(targets: list[dict], cfg: dict, budget=None) -> list[dict]:
    """Sonnet names the skill; a target it could not read is dropped (a title standing in for the skill is a false opener)."""
    skills = llm.skills([t.get("description") or t.get("role") or "" for t in targets], roles=[t.get("role") or "" for t in targets])
    out = []
    for t, s in zip(targets, skills):
        t.pop("description", None)
        if not s:
            log.event("row_error", domain=t.get("domain"), error="no_skill")
            print(f"{t.get('domain')}: Sonnet named no skill; dropped", file=sys.stderr)
            if budget is not None:
                budget.mark("error")  # the hirebase rows are paid for: a rerun asks Sonnet again instead of caching the loss
            continue
        t["skill"] = s
        t["signal"] = f"{t['role']} post, core skill: {s}"
        out.append(t)
    return out


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    return _with_skill(p4.find(_cfg(cfg), call, budget, today), cfg, budget)


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    t = p4.check(domain, _cfg(cfg), call, budget, today)
    return next(iter(_with_skill([t], cfg, budget)), None) if t else None
