"""Play 4, the stale opening: a career-page post still live after `stale_days`.

Discovery: hirebase.jobs.search through treg, ROW_USD per row returned (ledger 2026-12-27: 1 credit,
$0.00175 a row; the 2026-12-23 ledger read $0.396 for 100 rows). `days_ago` caps the window and oldest-first sort puts the stale band on
page 1. Country goes to hirebase; size band, industries and subindustries (config/icp.yaml,
hirebase block) are applied to company_data after the call, since hirebase has no server-side
company filter. Agencies and job-system domains are dropped, and a post whose own URL answers 404 or 410 (closed); one row per company.
Own list: hirebase scoped to the domain, oldest posting; the agency chose the company, so only
staleness and description apply.
"""
from datetime import date, datetime

import sys

from .. import companies, config, log
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "stale opening"
HELP = "career-page posts for your function still live past stale_days"
TOOL = "hirebase.jobs.search"
PAGE = 50  # rows per call; the whole price dial. 50 rows gave 8 companies in the 50-1000 band on 2026-12-23
PAGES = 2  # second page only when the first did not fill max_companies
ROW_USD = 0.00175  # ledger 2026-12-27 (play 3 fix): hirebase is 1 credit a row, $0.00175; was $0.00396 on 2026-12-23
OWN_ROWS = 5  # own list: oldest few postings at one domain
OWN_USD = OWN_ROWS * ROW_USD  # per own-list domain
GONE = companies.post_gone  # free liveness check on the post itself; tests swap it out
PAGE_SAYS = companies.post_page  # the date and hiring limits on the post's page, same free GET


def estimate(cfg: dict) -> float:
    return PAGES * PAGE * ROW_USD


def describe(cfg: dict) -> str:
    hb = config.provider(cfg, "hirebase")
    return f"{TOOL} {body(cfg)} then keep size_range in {hb.get('size_range')}, industries {hb.get('industries')}, drop subindustries {(hb.get('subindustries') or {}).get('exclude')}"


def body(cfg: dict, page: int = 1) -> dict:
    return {"job_titles": cfg["job_titles"], "geo_locations": config.provider(cfg, "hirebase")["geo_locations"],
            "exclude_job_board": ["linkedin"], "days_ago": cfg["max_stale_days"],
            "sort_by": "date_posted", "sort_order": cfg.get("sort_order", "asc"), "limit": PAGE, "page": page}


def _age(posted: str, today: date) -> int:
    return (today - datetime.strptime(posted[:10], "%Y-%m-%d").date()).days


def qualifies(job: dict, cfg: dict, today: date) -> str | None:
    """None when the row is a target, else the reason it is dropped."""
    cd = job.get("company_data") or {}
    hb = config.provider(cfg, "hirebase")
    if cd.get("is_recruiting_agency") or cd.get("is_3rd_party_agency"):
        return "agency"
    # the post itself first: an own-list check accepts size and industry rejects, never a fresh or undated post
    if not job.get("date_posted"):
        return "no_date"
    if _age(job["date_posted"], today) < cfg["stale_days"]:
        return "fresh"
    if cfg.get("require_description") and not (job.get("description") or "").strip():
        return "no_description"
    pat = config.exclude_text(cfg)
    if pat and pat.search(f"{job.get('job_title') or ''} {job.get('description') or ''}"):
        return "cleared"  # the ICP's turn-down words (clearance, TS/SCI): 4 of 12 live rows on 2026-12-27
    inc = (hb.get("industries") or {}).get("include")
    if inc and not any(i in inc for i in cd.get("industries") or []):
        return "industry"
    exc = (hb.get("subindustries") or {}).get("exclude") or []
    if any(s in exc for s in cd.get("subindustries") or []):
        return "industry"
    size = cd.get("size_range") or {}
    if hb.get("size_range") and f"{size.get('min')}-{size.get('max')}" not in hb["size_range"]:
        return "size"
    d = companies.domain(job.get("company_link"))
    if not d:
        return "no_domain"
    if companies.is_ats(d):
        return "ats_domain"
    return None


def target(job: dict, today: date) -> dict:
    cd = job.get("company_data") or {}
    size = cd.get("size_range") or {}
    days = _age(job["date_posted"], today)
    return {"company": job.get("company_name"), "domain": companies.domain(job["company_link"]),
            "size": f"{size.get('min')}-{size.get('max')}", "industries": ", ".join(cd.get("industries") or []),
            "signal": f"{job.get('job_title')} post live {days} days", "signal_date": job["date_posted"][:10],
            "days_live": days, "role": job.get("job_title"),
            "evidence_url": job.get("application_link") or job.get("job_board_link"),
            "description": (job.get("description") or "")[:6000]}


def pick(jobs: list[dict], cfg: dict, today: date) -> list[dict]:
    """Oldest qualifying posting per company, capped at max_companies."""
    out: dict[str, dict] = {}
    for j in jobs:
        if qualifies(j, cfg, today):
            continue
        t = target(j, today)
        if t["domain"] in out or t["domain"] in cfg.get("skip", ()) or GONE(t["evidence_url"]):
            continue
        t["shown_date"], t["limits"], t["page_read"] = PAGE_SAYS(t["evidence_url"])  # never a filter: a republished post is still an old opening
        out[t["domain"]] = t
        if len(out) >= cfg["max_companies"]:
            break
    return list(out.values())


def _search(call, budget, body_: dict, rows: int) -> list[dict]:
    budget.add(rows * ROW_USD)
    data, usd = call(TOOL, body=body_)
    budget.spent -= rows * ROW_USD - usd  # settle the reservation to what was charged
    return data.get("jobs") or []


def find(cfg: dict, call, budget, today: date, pages: int = PAGES) -> list[dict]:
    jobs: list[dict] = []
    for p in range(1, pages + 1):
        try:
            got = _search(call, budget, body(cfg, p), PAGE)
        except BudgetExceeded:
            budget.mark("budget")
            break  # page 1 is paid for: pick from it
        except TregError as e:
            if p == 1:
                raise  # nothing paid for yet: the runner reports it
            log.event("discovery_error", tool=TOOL, error=str(e)[:300])
            print(f"{TOOL} page {p}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            break
        jobs += got
        if len(pick(jobs, cfg, today)) >= cfg["max_companies"] or not got:
            break
    return pick(jobs, cfg, today)


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    """Own list: hirebase search scoped to the domain, oldest first, titles filtered server-side."""
    jobs = _search(call, budget, {"company_domain": domain, "job_titles": cfg["job_titles"], "exclude_job_board": ["linkedin"], "days_ago": cfg["max_stale_days"],
                                  "sort_by": "date_posted", "sort_order": cfg.get("sort_order", "asc"), "limit": OWN_ROWS, "page": 1}, OWN_ROWS)
    for j in jobs:
        if companies.domain(j.get("company_link")) != domain:
            j = {**j, "company_link": domain}
        if qualifies(j, cfg, today) in (None, "ats_domain", "size", "industry"):  # the agency chose this company
            t = target(j, today)
            if GONE(t["evidence_url"]):
                continue
            t["domain"] = domain
            t["shown_date"], t["limits"], t["page_read"] = PAGE_SAYS(t["evidence_url"])
            return t
    return None
