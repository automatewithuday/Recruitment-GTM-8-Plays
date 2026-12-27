"""Play 8, the unposted role: a growing company with no post yet for the role your
best candidate fits. Growth list as play 3, then a jobs search for that one title;
pitch the leader that role would report to, with one agreed candidate in hand.
"""
import sys
from datetime import date

from .. import companies, config, log, runner
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "unposted role"
HELP = "growing companies with no posting for your candidate's role; pitch the team lead"
SCREEN_PER_TARGET = 4  # growth companies checked per target wanted: 3 of 3 passed on 2026-12-27, so 4 is generous
FALLBACK = "executives"  # the team's leader, else the CEO or founder; never Head of Talent or IT Director (Uday, 2026-12-27)
OWN_USD = 0.0098 + companies.POSTING_CAP  # own list: workforce history and the posting check per domain


def estimate(cfg: dict) -> float:
    return 100 * companies.GROWTH_ROW_USD + cfg["max_companies"] * SCREEN_PER_TARGET * companies.POSTING_CAP


def describe(cfg: dict) -> str:
    return (f"icypeas growth>={cfg['growth_pct']}% {config.provider(cfg, 'icypeas')}, then no posting for {cfg['talent_role']!r}"
            f" · {runner.candidates_ready(cfg, cfg['talent_role'])} agreed {cfg['talent_role']} on the bench")


def _needs_candidate(cfg: dict) -> None:
    """The opener says "I'm working with a {role}": with nobody agreed for that role the play has nothing to send."""
    if not runner.candidates_ready(cfg, cfg["talent_role"]):
        raise SystemExit(f"play 8 needs an agreed {cfg['talent_role']} in {cfg.get('candidates_file')}: mark agreed=yes there, "
                         f"or import-shortlist --role {cfg['talent_role']!r}")


gate = _needs_candidate  # the runner calls it before reading any cache


def _target(c: dict, growth, cfg: dict) -> dict:
    return {**c, "signal": f"Headcount +{growth}% in {cfg.get('growth_months', 6)} months, no {cfg['talent_role']} posting",
            "signal_date": "", "evidence_url": c.get("linkedin_url"), "linkedin_url": "", "role": cfg["talent_role"],  # the company page is evidence, not the contact's profile
            "growth_pct": growth, "contact_titles": cfg["leader_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    _needs_candidate(cfg)
    out = []
    for c in companies.growth_list(cfg, call, budget, skip=cfg.get("skip", set()))[: SCREEN_PER_TARGET * cfg["max_companies"]]:
        if len(out) >= cfg["max_companies"]:
            break
        try:
            if companies.has_posting_for(c["domain"], cfg["talent_role"], cfg, call, budget):
                continue
        except TregError as e:  # unknown is not "no posting"
            log.event("discovery_error", domain=c["domain"], error=str(e)[:300])
            print(f"{c['domain']}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            continue
        except BudgetExceeded:
            budget.mark("budget")
            break
        out.append(_target(c, c["growth"], cfg))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    _needs_candidate(cfg)
    wf = companies.workforce(domain, call, budget)
    g = companies.growth_pct(wf, cfg.get("growth_months", 6)) if wf else None
    if g is None or g < cfg["growth_pct"] or companies.has_posting_for(domain, cfg["talent_role"], cfg, call, budget):
        return None
    return _target({"company": domain, "domain": domain, "size": str(wf.get("observedEmployeeCount") or ""), "industries": "", "linkedin_url": None}, f"{g:g}", cfg)
