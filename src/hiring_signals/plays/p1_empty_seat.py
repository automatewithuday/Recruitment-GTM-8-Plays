"""Play 1, the empty seat: a leader of your function just left a company.

Two discovery sources, as in the article this play follows (Signalbase + PredictLeads there):
1. contactout.people.search for people whose PREVIOUS title was a leader title and who
   recently changed jobs (~3-month window, roles dated by year). The company they left is
   the target; a move inside the same company is a promotion and is dropped.
2. predictleads.news.discover, category `leaves`: classified "X leaves Y" events from news
   and PR across all companies, filtered by country and size, with a real effective_date.
   Only events inside `leaves_within_days` count. Runs when ContactOut did not fill the quota.
Under `ceo_under_employees` people the ladder starts at the executives, as the article says.
Own list: PredictLeads `leaves` events for that domain.
"""
from datetime import date, datetime, timedelta

from .. import companies, config, contactout
from .p2_new_boss import _lookup_domain

NAME = "empty seat"
HELP = "a leader of your function just left; pitch the company they left"
LEAVES_TOOL = "predictleads.news.discover"
LEAVES_ROW_USD = 0.04   # one credit per event returned; an empty page is free
LEAVES_LIMIT = 25       # the price dial on the market feed: $1.00 worst case


def estimate(cfg: dict) -> float:
    return contactout.PAGE * contactout.ROW_USD + LEAVES_LIMIT * LEAVES_ROW_USD + cfg["max_companies"] * companies.HEADCOUNT_CAP


def body(cfg: dict) -> dict:
    co = config.provider(cfg, "contactout")
    b = {"past_job_title": cfg["leader_titles"], "recently_changed_jobs": True}
    if co.get("company_size"):
        b["company_size"] = co["company_size"]
    if co.get("work_location"):
        b["past_work_location"] = co["work_location"]
    return b


def leaves_params(cfg: dict) -> dict:
    pl = config.provider(cfg, "predictleads")
    p = {"categories": "leaves", "limit": LEAVES_LIMIT}
    if pl.get("company_location"):
        p["company_location"] = pl["company_location"]
    if pl.get("company_sizes"):
        p["company_sizes"] = ",".join(pl["company_sizes"])
    return p


def describe(cfg: dict) -> str:
    return f"{contactout.TOOL} {body(cfg)}, then {LEAVES_TOOL} {leaves_params(cfg)} within {cfg.get('leaves_within_days', 30)} days"


def _ladder(domain: str, cfg: dict, call, budget) -> tuple[list[str], str]:
    """Leaders first, or executives first when the company is under ceo_under_employees. Returns (titles, size)."""
    titles = cfg["leader_titles"] + cfg["executive_titles"]
    limit = cfg.get("ceo_under_employees")
    if not limit:
        return titles, ""
    n = companies.headcount(domain, call, budget)
    if n is not None and n < limit:
        titles = cfg["executive_titles"] + cfg["leader_titles"]
    return titles, str(n or "")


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
    titles, size = _ladder(d, cfg, call, budget)
    return {"company": prev["company"], "domain": d, "size": size, "industries": "",
            "signal": f"{prev['title']} left for {p['company'] or 'a new role'} ({when or 'recently'})", "signal_date": when,
            "evidence_url": p["linkedin_url"], "role": prev["title"], "left_title": prev["title"],
            "contact_titles": titles}


def _leaves(cfg: dict, call, budget, today: date) -> list[dict]:
    """Targets from PredictLeads' market-wide leaves feed, newest found first."""
    budget.add(LEAVES_LIMIT * LEAVES_ROW_USD)
    data, usd = call(LEAVES_TOOL, params=leaves_params(cfg))
    budget.spent -= LEAVES_LIMIT * LEAVES_ROW_USD - usd
    cos = {c["id"]: (c.get("attributes") or {}) for c in data.get("included") or [] if c.get("type") == "company"}
    since = today - timedelta(days=cfg.get("leaves_within_days", 30))
    out = []
    for ev in data.get("data") or []:
        a = ev.get("attributes") or {}
        title = a.get("job_title") or ""
        if not companies.title_matches(title, cfg["leader_titles"]) or companies.title_excluded(title):
            continue
        when = (a.get("effective_date") or a.get("found_at") or "")[:10]
        try:
            if datetime.strptime(when, "%Y-%m-%d").date() < since:
                continue
        except ValueError:
            continue
        rels = ev.get("relationships") or {}  # live feed 2026-12-23: leaves events link the company as company2, some as company1
        co = next((cos[r["data"]["id"]] for k in ("company1", "company2") for r in [rels.get(k) or {}] if (r.get("data") or {}).get("id") in cos), {})
        d = companies.domain(co.get("domain"))
        if not d or companies.is_ats(d):
            continue
        titles, size = _ladder(d, cfg, call, budget)
        out.append({"company": co.get("company_name") or d, "domain": d, "size": size, "industries": "",
                    "signal": a.get("summary") or a.get("headline") or f"{title} left", "signal_date": when,
                    "evidence_url": a.get("article_url") or None, "role": title, "left_title": title, "contact_titles": titles})
    return out


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out, seen = [], set(cfg.get("skip", ()))
    for p in contactout.search(body(cfg), call, budget):
        t = _target(p, cfg, call, budget)
        if t and t["domain"] not in seen:
            seen.add(t["domain"])
            out.append(t)
    if len(out) < cfg["max_companies"]:
        for t in _leaves(cfg, call, budget, today):
            if t["domain"] not in seen:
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
        titles, size = _ladder(domain, cfg, call, budget)
        return {"company": domain, "domain": domain, "size": size, "industries": "",
                "signal": a.get("headline") or f"{title} left", "signal_date": (a.get("effective_date") or a.get("found_at") or "")[:10],
                "evidence_url": None, "role": title, "left_title": title, "contact_titles": titles}
    return None
