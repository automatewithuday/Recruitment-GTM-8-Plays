"""Play 3, quiet hiring: headcount up, zero job posts.

Discovery: icypeas growth list ($0.0004 a row), then one cheap jobs lookup per
company (hirebase only, no PredictLeads) and keep the ones with nothing; confirm
each keeper with PredictLeads active openings ($0.04), since a company no index
tracks also comes back empty. Own list: CompanyEnrich workforce history for growth.
"""
from datetime import date

from .. import companies

NAME = "quiet hiring"
HELP = "companies that grew headcount with no job posts; pitch the CEO or COO"
CHEAP_JOBS = 0.005   # hirebase only
CONFIRM = 0.04       # one PredictLeads call


def estimate(cfg: dict) -> float:
    return 100 * companies.GROWTH_ROW_USD + cfg["max_companies"] * 4 * (CHEAP_JOBS + CONFIRM)  # SCREEN_PER_TARGET


def describe(cfg: dict) -> str:
    return f"icypeas.companies.search growth>={cfg['growth_pct']}% over {cfg.get('growth_months', 6)} months, {cfg['employees']} people, {cfg['country']}"


def _no_jobs_cheap(domain: str, call, budget) -> bool:
    budget.add(CHEAP_JOBS)
    data, usd = call("treg.companies.jobs", body={"domain": domain, "limit": 3},
                     headers={"X-Treg-Route-Max-Cost": CHEAP_JOBS, "X-Treg-Route-Exclude": "predictleads"})
    budget.spent -= CHEAP_JOBS - usd
    return not (data.get("output") or {}).get("jobs")


def _no_jobs_confirmed(domain: str, call, budget) -> bool:
    budget.add(CONFIRM)
    try:
        data, usd = call("predictleads.companies.job_openings",
                         params={"company_id_or_domain": domain, "active_only": "true", "limit": 1})
    except Exception:  # a 400 on an odd domain still bills $0.04; the company is simply not confirmed
        return False
    budget.spent -= CONFIRM - usd
    return not data.get("data") and bool((data.get("meta") or {}).get("no_active_openings_confirmed", True))


def _target(c: dict, growth: str, cfg: dict) -> dict:
    return {**c, "signal": f"Headcount +{growth}% in {cfg.get('growth_months', 6)} months, zero job posts",
            "signal_date": "", "evidence_url": c.get("linkedin_url"), "role": "", "growth_pct": growth,
            "growth_months": cfg.get("growth_months", 6), "contact_titles": cfg["executive_titles"]}


SCREEN_PER_TARGET = 4  # companies checked per target wanted; the PredictLeads confirm is the cost driver


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out = []
    for c in companies.growth_list(cfg, call, budget)[: SCREEN_PER_TARGET * cfg["max_companies"]]:
        if len(out) >= cfg["max_companies"]:
            break
        if c["domain"] in cfg.get("skip", ()):
            continue
        if not _no_jobs_cheap(c["domain"], call, budget) or not _no_jobs_confirmed(c["domain"], call, budget):
            continue
        g = c.get("growth")
        growth = str(g[-1].get("value") if isinstance(g, list) and g and isinstance(g[-1], dict) else g or cfg["growth_pct"]) + "+"
        out.append(_target(c, growth.rstrip("+") if growth != "+" else str(cfg["growth_pct"]), cfg))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    wf = companies.workforce(domain, call, budget)
    g = companies.growth_pct(wf, cfg.get("growth_months", 6)) if wf else None
    if g is None or g < cfg["growth_pct"]:
        return None
    if not _no_jobs_cheap(domain, call, budget) or not _no_jobs_confirmed(domain, call, budget):
        return None
    c = {"company": domain, "domain": domain, "size": str(wf.get("observedEmployeeCount") or ""), "industries": "", "linkedin_url": None}
    return _target(c, str(g), cfg)
