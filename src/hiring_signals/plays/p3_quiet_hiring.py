"""Play 3, quiet hiring: headcount up, zero job posts.

Discovery: icypeas growth list ($0.0004 a row), then one cheap jobs lookup per
company (hirebase only, no PredictLeads) and keep the ones with nothing; confirm
each keeper with PredictLeads active openings ($0.04), since a company no index
tracks also comes back empty. Own list: CompanyEnrich workforce history for growth.
"""
import sys
from datetime import date

from .. import companies, config, log, runner
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "quiet hiring"
HELP = "companies that grew headcount with no job posts; pitch the CEO or COO"
CHEAP_JOBS = 0.005   # hirebase bills $0.00175 a row (2026-12-27): limit 1 fits, limit 3 ($0.00525) made treg refuse every call with 402 route_max_cost
CONFIRM = 0.04       # one PredictLeads call
SCREEN_PER_TARGET = 7  # companies checked per target wanted: about 14% pass, so 4 filled 3 of 5 (Uday, 2026-12-27)
FALLBACK = False     # the opener is a CEO question: executives or nobody, never Head of Talent (Uday, 2026-12-27)
OWN_USD = 0.0098 + CHEAP_JOBS + CONFIRM  # own list: workforce history, the jobs gate and the confirm per domain


def estimate(cfg: dict) -> float:
    return 100 * companies.GROWTH_ROW_USD + cfg["max_companies"] * SCREEN_PER_TARGET * (CHEAP_JOBS + CONFIRM)


def describe(cfg: dict) -> str:
    return f"icypeas.companies.search growth>={cfg['growth_pct']}% over {cfg.get('growth_months', 6)} months, {config.provider(cfg, 'icypeas')}"


def _no_jobs_cheap(domain: str, call, budget) -> bool:
    budget.add(CHEAP_JOBS)
    data, usd = call("treg.companies.jobs", body={"domain": domain, "limit": 1},
                     headers={"X-Treg-Route-Max-Cost": CHEAP_JOBS, "X-Treg-Route-Exclude": "predictleads"})
    budget.spent -= CHEAP_JOBS - usd
    return not (data.get("output") or {}).get("jobs")


def _no_jobs_confirmed(domain: str, call, budget) -> bool:
    budget.add(CONFIRM)
    try:
        data, usd = call("predictleads.companies.job_openings",
                         params={"company_id_or_domain": domain, "active_only": "true", "limit": 1})
    except TregError as e:
        if " 400 " in f" {e} ":  # an odd domain: still bills $0.04, the company is simply not confirmed
            return False
        raise  # 401, 402, 5xx, a timeout: unknown, not "zero posts"; find() skips the company and logs it
    budget.spent -= CONFIRM - usd
    # fail closed: without PredictLeads' own "no active openings confirmed" the company may simply be untracked (3 of 6 on 2026-12-27)
    return not data.get("data") and (data.get("meta") or {}).get("no_active_openings_confirmed") is True


def _target(c: dict, growth: str, cfg: dict) -> dict:
    return {**c, "signal": f"Headcount +{growth}% in {cfg.get('growth_months', 6)} months, zero job posts",
            "signal_date": "", "evidence_url": c.get("linkedin_url"), "role": "", "growth_pct": growth,
            "growth_months": cfg.get("growth_months", 6), "contact_titles": cfg["executive_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out = []
    skip = set(cfg.get("skip", set())) | runner.rejects(3, cfg.get("reject_days"), today)  # a reject stays rejected for reject_days: the run moves on to new companies
    for c in companies.growth_list(cfg, call, budget, skip=skip)[: SCREEN_PER_TARGET * cfg["max_companies"]]:
        if len(out) >= cfg["max_companies"]:
            break
        try:
            if not _no_jobs_cheap(c["domain"], call, budget) or not _no_jobs_confirmed(c["domain"], call, budget):
                if cfg.get("reject_days"):
                    runner.reject(c["domain"], 3, today)
                continue
        except TregError as e:  # unknown is not "no posts": skip the company, keep the run
            log.event("discovery_error", domain=c["domain"], error=str(e)[:300])
            print(f"{c['domain']}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            continue
        except BudgetExceeded:
            budget.mark("budget")
            break  # the keepers found so far are pitched; the runner caches nothing, so a rerun screens again
        out.append(_target(c, str(c["growth"]), cfg))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    wf = companies.workforce(domain, call, budget)
    g = companies.growth_pct(wf, cfg.get("growth_months", 6)) if wf else None
    if g is None or g < cfg["growth_pct"]:
        return None
    if not _no_jobs_cheap(domain, call, budget) or not _no_jobs_confirmed(domain, call, budget):
        return None
    c = {"company": domain, "domain": domain, "size": str(wf.get("observedEmployeeCount") or ""), "industries": "", "linkedin_url": None}
    return _target(c, f"{g:g}", cfg)  # 20, not 20.0, in the opener
