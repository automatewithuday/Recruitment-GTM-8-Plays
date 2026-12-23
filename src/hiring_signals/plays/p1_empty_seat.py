"""Play 1, the empty seat: a leader of your function just left a company.

Source: contactout.people.search for people whose PREVIOUS title was a leader title
and who recently changed jobs. The company they left is the target; a move inside
the same company is a promotion and is dropped. Own list: PredictLeads "leaves"
events for that domain.
"""
from datetime import date, timedelta

from .. import companies, config, contactout
from .p2_new_boss import _lookup_domain

NAME = "empty seat"
HELP = "a leader of your function just left; pitch the company they left"


def estimate(cfg: dict) -> float:
    return contactout.PAGE * contactout.ROW_USD


def body(cfg: dict) -> dict:
    co = config.provider(cfg, "contactout")
    b = {"past_job_title": cfg["leader_titles"], "recently_changed_jobs": True}
    if co.get("company_size"):
        b["company_size"] = co["company_size"]
    if co.get("work_location"):
        b["past_work_location"] = co["work_location"]
    return b


def describe(cfg: dict) -> str:
    return f"{contactout.TOOL} {body(cfg)}"


def _target(p: dict, cfg: dict, call, budget) -> dict | None:
    prev = p.get("previous")
    if not prev or not companies.title_matches(prev["title"], cfg["leader_titles"]) or companies.title_excluded(prev["title"]):
        return None
    if prev["company"] and p["company"] and prev["company"].lower() == p["company"].lower():
        return None  # promotion, the seat is not empty
    d = prev["domain"] or _lookup_domain(prev["company"], call, budget)
    if not d or companies.is_ats(d):
        return None
    when = prev["end"] or p["started"]
    return {"company": prev["company"], "domain": d, "size": "", "industries": "",
            "signal": f"{prev['title']} left for {p['company'] or 'a new role'} ({when or 'recently'})", "signal_date": when,
            "evidence_url": p["linkedin_url"], "role": prev["title"], "left_title": prev["title"],
            "contact_titles": cfg["leader_titles"] + cfg["executive_titles"]}


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out, seen = [], set()
    for p in contactout.search(body(cfg), call, budget):
        t = _target(p, cfg, call, budget)
        if t and t["domain"] not in seen:
            seen.add(t["domain"])
            out.append(t)
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    """PredictLeads classified 'leaves' events found in the last 90 days, $0.04 a call."""
    budget.add(0.04)
    data, usd = call("predictleads.companies.news_events",
                     params={"company_id_or_domain": domain, "categories": "leaves", "limit": 20,
                             "found_at_from": (today - timedelta(days=90)).isoformat()})
    budget.spent -= 0.04 - usd
    for ev in data.get("data") or []:
        a = ev.get("attributes") or {}
        title = a.get("job_title") or ""
        if not companies.title_matches(title, cfg["leader_titles"]):
            continue
        return {"company": domain, "domain": domain, "size": "", "industries": "",
                "signal": a.get("headline") or f"{title} left", "signal_date": (a.get("effective_date") or a.get("found_at") or "")[:10],
                "evidence_url": None, "role": title, "left_title": title,
                "contact_titles": cfg["leader_titles"] + cfg["executive_titles"]}
    return None
