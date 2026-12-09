"""Play 2, new boss, new team: a leader who started in the last few months.

Source: contactout.people.search with the function's leader titles and
recently_changed_jobs (ContactOut's window is about 3 months). The person found
is the contact, so the spine skips the people search and goes straight to email.
"""
from datetime import date

from .. import companies, contactout

NAME = "new boss, new team"
HELP = "a VP or head of your function who started recently; they are the contact"


def estimate(cfg: dict) -> float:
    return contactout.PAGE * contactout.ROW_USD


def body(cfg: dict, domain: str | None = None) -> dict:
    b = {"job_title": cfg["leader_titles"], "recently_changed_jobs": True, "current_titles_only": True}
    if domain:
        b["domain"] = [domain]
    else:
        if cfg.get("company_size"):
            b["company_size"] = cfg["company_size"]
        if cfg.get("country"):
            b["current_work_location"] = [cfg["country"]]
    return b


def describe(cfg: dict) -> str:
    return f"{contactout.TOOL} {body(cfg)}"


def _target(p: dict, cfg: dict, call, budget) -> dict | None:
    if not p["contact_name"] or not companies.title_matches(p["contact_title"], cfg["leader_titles"]) \
            or companies.title_excluded(p["contact_title"]):
        return None
    inc = [i.lower() for i in cfg.get("industry_include") or []]
    if p["industry"] and inc and not any(i in p["industry"].lower() or p["industry"].lower() in i for i in inc):
        return None  # a yacht broker with a new CTO is not an engineering ICP
    d = p["domain"] or _lookup_domain(p["company"], call, budget)
    if not d or companies.is_ats(d):
        return None
    return {"company": p["company"], "domain": d, "size": p.get("size", ""), "industries": p["industry"],
            "signal": f"New {p['contact_title']}, started {p['started'] or 'recently'}", "signal_date": p["started"],
            "evidence_url": p["linkedin_url"], "role": "", "market": p["industry"],
            "contact_name": p["contact_name"], "contact_title": p["contact_title"], "linkedin_url": p["linkedin_url"]}


def _lookup_domain(name: str, call, budget) -> str:
    """Company name to domain through the routed search; free tiers answer first."""
    if not name:
        return ""
    budget.add(0.01)
    try:
        data, usd = call("treg.companies.search", body={"name": name, "limit": 1}, headers={"X-Treg-Route-Max-Cost": 0.01})
    except Exception:
        budget.spent -= 0.01
        return ""
    budget.spent -= 0.01 - usd
    first = name.lower().split()[0]
    for c in (data.get("output") or {}).get("companies") or []:
        flat = {**(c.get("company_data") or {}), **c}  # leadocean nests under company_data
        got = str(flat.get("company_name") or flat.get("name") or "").lower()
        if got and first not in got:
            continue  # a different company with a similar name
        d = companies.domain(flat.get("domain") or flat.get("company_domain") or flat.get("website") or flat.get("primary_domain")
                             or (flat.get("company_web_address") or {}).get("url"))
        if d:
            return d
    return ""


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out, seen = [], set()
    for p in contactout.search(body(cfg), call, budget):
        t = _target(p, cfg, call, budget)
        if t and t["domain"] not in seen:
            seen.add(t["domain"])
            out.append(t)
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    for p in contactout.search(body(cfg, domain), call, budget, page_size=5):
        t = _target(p, cfg, call, budget)
        if t:
            t["domain"] = domain
            return t
    return None
