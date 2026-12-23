"""Play 6, the real requirement: a live post with its description.

Same finder as play 4 but newest first, any age inside max_stale_days, description required
(hirebase rows carry it at no extra cost). Sonnet names the one skill the hire depends on; the opener
names it. Candidates come from the talent map, never invented.
"""
from datetime import date

from .. import llm
from . import p4_stale_opening as p4

NAME = "real requirement"
HELP = "live posts with full descriptions; the opener names the skill the role depends on"


def estimate(cfg: dict) -> float:
    return p4.estimate(cfg)


def describe(cfg: dict) -> str:
    return f"{p4.TOOL} {p4.body(_cfg(cfg))} then Sonnet names the core skill"


def _cfg(cfg: dict) -> dict:
    return {**cfg, "require_description": True, "sort_order": "desc"}  # newest first (Uday, 2026-12-23): the post is fresh when read


def _with_skill(targets: list[dict], cfg: dict) -> list[dict]:
    skills = llm.skills([t.get("description") or t.get("role") or "" for t in targets])
    for t, s in zip(targets, skills):
        t["skill"] = s or t["role"]
        t["signal"] = f"{t['role']} post, core skill: {t['skill']}"
        t.pop("description", None)
    return targets


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    return _with_skill(p4.find(_cfg(cfg), call, budget, today), cfg)


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    t = p4.check(domain, _cfg(cfg), call, budget, today)
    return _with_skill([t], cfg)[0] if t else None
