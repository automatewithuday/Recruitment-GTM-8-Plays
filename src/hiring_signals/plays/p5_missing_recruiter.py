"""Play 5, the missing recruiter: several open roles and nobody on staff to fill them.

Discovery: blitzapi.companies.tam-by-jobs returns distinct companies whose postings
match the function, with min_per_company and the whole blitzapi block of config/icp.yaml
(employee_count, hq, industry, size) plus is_agency filtered server-side ($0.001 a
company). Then drop any with a recruiter or talent-acquisition title on staff (people
search, strict title and employer match). Then confirm the roles are still open: BlitzAPI
lists the company's matched jobs ($0.001 a row) and HarvestAPI's job detail says LISTED or
CLOSED for each ($0.001 a job; a removed job answers 404, free). On 2026-12-27 both probed
companies had zero live roles out of 16 and 4 "posted in the last 60 days". Pitch the founder.
"""
import re
import sys
from datetime import date

from .. import companies, config, log, runner, spine
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "missing recruiter"
HELP = "companies with several open roles and no recruiter; pitch the founder"
TOOL = "blitzapi.companies.tam-by-jobs"
FALLBACK = False  # executive_titles only (CEO, COO, Founder): the general ladder ends in Head of Talent (Uday, 2026-12-27)
JOBS = "blitzapi.jobs.company"
JOB = "harvestapi.linkedin.job.get"
ROW_USD = 0.001
JOB_USD = 0.001
PAGE = 50
LIVE_ROWS = 20
OWN_USD = companies.JOBS_CAP + 2 * spine.PERSON_CAP  # own list: the jobs lookup and the two recruiter-title searches per domain


def estimate(cfg: dict) -> float:
    # every row on the page may need the recruiter check (50 screened for 3 targets on 2026-12-23) and then the
    # liveness check. Measured 2026-12-27: people.search settles to about $0.002 a call against the $0.02 reservation.
    return PAGE * ROW_USD + PAGE * len(cfg["recruiter_titles"]) * spine.PERSON_CAP + PAGE * 2 * LIVE_ROWS * JOB_USD


def job_filter(cfg: dict) -> dict:
    return {"title": {"include": cfg["job_titles"]}, "date_posted": {"last_days": cfg.get("posted_within_days", 60)}}


def body(cfg: dict) -> dict:
    bz = config.provider(cfg, "blitzapi")
    return {"job": {**job_filter(cfg), "min_per_company": cfg["min_open_roles"]},
            "company": {**bz, "is_agency": False},  # industry.include takes exact LinkedIn labels, 422 otherwise (2026-12-27)
            "max_results": PAGE}


def describe(cfg: dict) -> str:
    return f"{TOOL} {body(cfg)} then drop companies with a recruiter on staff, then keep only roles HarvestAPI says are LISTED"


OWN_JOBS = 25  # own list: hirebase rows under JOBS_CAP ($0.045 / $0.00175); 50 did not fit and treg would refuse with 402


def has_recruiter(domain: str, cfg: dict, call, budget, company: str | None = None) -> bool:
    return spine.person(domain, cfg["recruiter_titles"], call, budget, company=company, exclude_titles=False) is not None


def live_roles(linkedin_url: str, cfg: dict, call, budget) -> tuple[int, str | None, str]:
    """Distinct titles among the company's matched jobs that LinkedIn still lists, the first live job's URL and its title
    (the opener names it: "take the {role} off your plate").
    One title posted in several countries counts once (Thunderbird: 16 postings, 8 titles, 2026-12-27)."""
    budget.add(LIVE_ROWS * JOB_USD)
    data, usd = call(JOBS, body={"company_linkedin_url": linkedin_url, "job": job_filter(cfg), "max_results": LIVE_ROWS})
    budget.spent -= LIVE_ROWS * JOB_USD - usd
    seen, live, evidence, first, pat = set(), 0, None, "", config.exclude_text(cfg)
    for j in data.get("results") or []:
        raw = companies.unmangle(j.get("title")).strip()
        title, url = raw.lower(), (j.get("url") or "").split("?")[0]
        m = re.search(r"(\d{6,})/?$", url)
        if not title or title in seen or not m or (pat and pat.search(title)):  # a cleared role is not one the agency fills
            continue
        seen.add(title)
        budget.add(JOB_USD)
        try:
            detail, usd = call(JOB, params={"jobId": m.group(1)})
        except TregError as e:
            if "404" not in str(e) and "not found" not in str(e).lower():
                raise  # 429, 5xx, no balance: unknown, not "gone"; find() skips the company and logs it
            detail, usd = {}, 0.0  # 404: the posting is gone, not charged
        budget.spent -= JOB_USD - usd
        if (detail.get("element") or {}).get("jobState") == "LISTED":
            live += 1
            evidence = evidence or url
            first = first or raw
    return live, evidence, first


def _target(domain: str, company: str, n: int, size: str, industry: str, cfg: dict, evidence=None, role: str = "") -> dict:
    return {"company": company, "domain": domain, "size": size, "industries": industry,
            "signal": f"{n} open roles, nobody in talent acquisition", "signal_date": "", "evidence_url": evidence,
            "role": role, "open_roles": n, "contact_titles": cfg["executive_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    budget.add(PAGE * ROW_USD)
    data, usd = call(TOOL, body=body(cfg))
    budget.spent -= PAGE * ROW_USD - usd
    out = []
    rejected = runner.rejects(5, cfg.get("reject_days"), today)

    def drop(d: str) -> None:
        if cfg.get("reject_days"):
            runner.reject(d, 5, today)
    for r in data.get("results") or []:
        if len(out) >= cfg["max_companies"]:
            break
        c = r.get("company") or {}
        n = r.get("matched_jobs") or 0
        d = companies.domain(c.get("domain") or c.get("website"))
        if n < cfg["min_open_roles"] or not d or companies.is_ats(d) or d in cfg.get("skip", ()) or d in rejected or not c.get("linkedin_url"):
            continue
        emp = c.get("employees_on_linkedin")
        if emp and n > 3 * emp:
            drop(d)
            continue  # more postings than three times the headcount: a board or an agency in disguise
        try:
            if has_recruiter(d, cfg, call, budget, c.get("name")):
                drop(d)
                continue
            live, evidence, first = live_roles(c["linkedin_url"], cfg, call, budget)
        except TregError as e:  # a 429 or 5xx from HarvestAPI or the people finder: unknown, not "no recruiter"
            log.event("discovery_error", domain=d, error=str(e)[:300])
            print(f"{d}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            continue
        except BudgetExceeded:
            budget.mark("budget")
            break  # keep the targets screened so far
        if live < cfg["min_open_roles"]:
            drop(d)
            continue
        out.append(_target(d, c.get("name"), live, str(emp or c.get("size") or ""), c.get("industry") or "", cfg, evidence, role=first))
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    """Own list: the routed jobs endpoint has no LinkedIn company URL to hand HarvestAPI, so the liveness check here
    is play 4's free GET on each post's own URL (404 or 410 means closed)."""
    jobs = [j for j in companies.jobs(domain, cfg, call, budget, limit=OWN_JOBS)
            if companies.title_matches(j.get("title"), cfg["job_titles"]) and not companies.post_gone(j.get("url"))]
    titles = {(j.get("title") or "").strip().lower() for j in jobs}  # distinct titles, the same count discovery uses
    if len(titles) < cfg["min_open_roles"] or has_recruiter(domain, cfg, call, budget, jobs[0].get("company")):
        return None
    return _target(domain, jobs[0].get("company") or domain, len(titles), "", "", cfg, jobs[0].get("url"), role=jobs[0].get("title") or "")
