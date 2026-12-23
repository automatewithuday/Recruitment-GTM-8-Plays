"""Play 5, the missing recruiter: several open roles and nobody on staff to fill them.

Discovery: blitzapi.companies.tam-by-jobs returns distinct companies whose postings
match the function, with min_per_company, size band, HQ country and is_agency
filtered server-side ($0.001 a company). Then drop any with a recruiter or
talent-acquisition title on staff (people search, strict title and employer match).
Pitch the founder.
"""
from datetime import date

from .. import companies, config, spine

NAME = "missing recruiter"
HELP = "companies with several open roles and no recruiter; pitch the founder"
TOOL = "blitzapi.companies.tam-by-jobs"
ROW_USD = 0.001
PAGE = 50


def estimate(cfg: dict) -> float:
    return PAGE * ROW_USD + cfg["max_companies"] * 3 * len(cfg["recruiter_titles"]) * spine.PERSON_CAP


def body(cfg: dict) -> dict:
    bz = config.provider(cfg, "blitzapi")
    return {"job": {"title": {"include": cfg["job_titles"]}, "min_per_company": cfg["min_open_roles"],
                    "date_posted": {"last_days": cfg.get("posted_within_days", 60)}},
            "company": {"employee_count": bz["employee_count"], "is_agency": False, "hq": bz["hq"]},
            "max_results": PAGE}


def describe(cfg: dict) -> str:
    return f"{TOOL} {body(cfg)} then drop companies with a recruiter on staff"


def has_recruiter(domain: str, cfg: dict, call, budget, company: str | None = None) -> bool:
    return spine.person(domain, cfg["recruiter_titles"], call, budget, company=company) is not None


def _target(domain: str, company: str, n: int, size: str, industry: str, cfg: dict, evidence=None) -> dict:
    return {"company": company, "domain": domain, "size": size, "industries": industry,
            "signal": f"{n} open roles, nobody in talent acquisition", "signal_date": "", "evidence_url": evidence,
            "role": "", "open_roles": n, "contact_titles": cfg["executive_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    budget.add(PAGE * ROW_USD)
    data, usd = call(TOOL, body=body(cfg))
    budget.spent -= PAGE * ROW_USD - usd
    out = []
    for r in data.get("results") or []:
        if len(out) >= cfg["max_companies"]:
            break
        c = r.get("company") or {}
        n = r.get("matched_jobs") or 0
        d = companies.domain(c.get("domain") or c.get("website"))
        if n < cfg["min_open_roles"] or not d or companies.is_ats(d) or d in cfg.get("skip", ()):
            continue
        if not config.in_list(c.get("industry"), (config.provider(cfg, "blitzapi").get("industry") or {}).get("include")):  # BlitzAPI has no documented industry filter
            continue
        emp = c.get("employees_on_linkedin")
        if emp and n > 3 * emp:
            continue  # more postings than three times the headcount: a board or an agency in disguise
        if has_recruiter(d, cfg, call, budget, c.get("name")):
            continue
        out.append(_target(d, c.get("name"), n, str(emp or c.get("size") or ""), c.get("industry") or "", cfg, c.get("linkedin_url")))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    jobs = companies.jobs(domain, cfg, call, budget, limit=50)
    if len(jobs) < cfg["min_open_roles"] or has_recruiter(domain, cfg, call, budget, jobs[0].get("company")):
        return None
    return _target(domain, jobs[0].get("company") or domain, len(jobs), "", "", cfg, jobs[0].get("url"))
