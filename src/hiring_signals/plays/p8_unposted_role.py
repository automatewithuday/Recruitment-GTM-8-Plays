"""Play 8, the unposted role: a growing company with no post yet for the role your
best candidate fits. Growth list as play 3, then a jobs search for that one title;
pitch the leader that role would report to, with one agreed candidate in hand.
"""
from datetime import date

from .. import companies, config

NAME = "unposted role"
HELP = "growing companies with no posting for your candidate's role; pitch the team lead"


def estimate(cfg: dict) -> float:
    return 100 * companies.GROWTH_ROW_USD + cfg["max_companies"] * 3 * companies.JOBS_CAP


def describe(cfg: dict) -> str:
    return f"icypeas growth>={cfg['growth_pct']}% {config.provider(cfg, 'icypeas')}, then no posting for {cfg['talent_role']!r}"


def _target(c: dict, growth, cfg: dict) -> dict:
    return {**c, "signal": f"Headcount +{growth}% in {cfg.get('growth_months', 6)} months, no {cfg['talent_role']} posting",
            "signal_date": "", "evidence_url": c.get("linkedin_url"), "role": cfg["talent_role"],
            "growth_pct": growth, "contact_titles": cfg["leader_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out = []
    for c in companies.growth_list(cfg, call, budget):
        if len(out) >= cfg["max_companies"]:
            break
        if c["domain"] in cfg.get("skip", ()):
            continue
        if companies.has_posting_for(c["domain"], cfg["talent_role"], cfg, call, budget):
            continue
        out.append(_target(c, c.get("growth") or cfg["growth_pct"], cfg))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    wf = companies.workforce(domain, call, budget)
    g = companies.growth_pct(wf, cfg.get("growth_months", 6)) if wf else None
    if g is None or g < cfg["growth_pct"] or companies.has_posting_for(domain, cfg["talent_role"], cfg, call, budget):
        return None
    return _target({"company": domain, "domain": domain, "size": str(wf.get("observedEmployeeCount") or ""), "industries": "", "linkedin_url": None}, g, cfg)
