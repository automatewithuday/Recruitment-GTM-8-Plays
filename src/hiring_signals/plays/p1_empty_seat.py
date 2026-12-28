"""Play 1, the empty seat: a leader of your function left a watched company this week.

Discovery is our own detector (watch.py): the two newest runs/watch/leaders-<date>.csv
snapshots are diffed, every disappeared leader is confirmed through apollo.people.enrich
($0.026, which also gives the name), and the company they left is the target. Signal age is
at most one snapshot interval. ContactOut and the PredictLeads feed were dropped on
2026-12-23 after a live probe: year-level dates, 1 usable row in 5.
Under `ceo_under_employees` people the ladder starts at the executives, as the article says.
Own list: PredictLeads `leaves` events for that domain.
"""
import sys
from datetime import date, datetime, timedelta

from .. import companies, log, watch
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "empty seat"
HELP = "a leader of your function just left a watched company; pitch the company they left"
CANDIDATES_PER_TARGET = 3  # confirms bought per target kept, for the worst case
OWN_USD = 0.04 + companies.HEADCOUNT_CAP  # own list: one PredictLeads leaves call and a headcount lookup per domain


def estimate(cfg: dict) -> float:
    return cfg["max_companies"] * (CANDIDATES_PER_TARGET * watch.CONFIRM_USD + companies.HEADCOUNT_CAP)


def describe(cfg: dict) -> str:
    snaps = watch.snapshots()
    names = ", ".join(p.name for p in snaps[-2:]) or "none yet"
    return f"diff of the two newest runs/watch/leaders-*.csv ({names}), each departure confirmed by {watch.APOLLO_ENRICH} (${watch.CONFIRM_USD})"


def _ladder(domain: str, cfg: dict, call, budget, known=None, left_title: str | None = None) -> tuple[list[str], str]:
    """Leaders first; executives first when a C-level left (the CTO's seat is empty: pitch the CEO, not a report) or
    when the company is under ceo_under_employees. Returns (titles, size)."""
    titles = cfg["leader_titles"] + cfg["executive_titles"]
    if left_title and companies.is_c_level(left_title):
        return cfg["executive_titles"] + cfg["leader_titles"], str(known or "")
    limit = cfg.get("ceo_under_employees")
    if not limit:
        return titles, str(known or "")
    try:
        n = int(str(known).replace(",", "")) if known not in (None, "") else companies.headcount(domain, call, budget)
    except ValueError:
        n = companies.headcount(domain, call, budget)
    if n is not None and n < limit:
        titles = cfg["executive_titles"] + cfg["leader_titles"]
    return titles, str(n or "")


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    snaps = watch.snapshots()
    if len(snaps) < 2:
        print(f"play 1: {len(snaps)} snapshot(s) in {watch.DIR}; the diff needs two. Run `hiring-signals watch snapshot` again next week.", file=sys.stderr)
        return []
    prev, cur = watch.read_csv(snaps[-2]), watch.read_csv(snaps[-1])
    since, until = snaps[-2].stem.removeprefix("leaders-"), snaps[-1].stem.removeprefix("leaders-")
    cos = {c["domain"]: c for c in watch.read_csv(watch.companies_path())}
    out, done, confirms, still, old = [], set(), 0, [], 0
    gone = [c for c in watch.departures(prev, cur, watched=set(cos) or None) if c["domain"] not in cfg.get("skip", ())]
    for c in gone:
        if c["domain"] in cfg.get("skip", ()) or c["domain"] in done:
            continue
        if confirms >= CANDIDATES_PER_TARGET * cfg["max_companies"]:
            break  # the estimate's ceiling; the rest wait for next week's diff
        try:
            confirms += 1
            got = watch.confirm(c, call, budget)
            if not got:
                still.append(f"{c['company']}: {c.get('answer') or 'not confirmed as gone'} (in the older snapshot: {c['first_name']}, {c['title']})")
                continue
            co = cos.get(c["domain"], {})
            titles, size = _ladder(c["domain"], cfg, call, budget, known=co.get("headcount"), left_title=c["title"])
        except TregError as e:
            log.event("discovery_error", domain=c["domain"], error=str(e)[:300])
            print(f"{c['domain']}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            continue
        except BudgetExceeded:
            budget.mark("budget")
            break  # keep the departures confirmed so far
        title = companies.matched_title(c["title"], cfg["leader_titles"]) or c["title"]  # the list's spelling, not Apollo's "CTO | Head of ..."
        left = got.get("left_date") or ""
        limit = cfg.get("max_departure_days")
        if left and limit and (today - datetime.strptime(left, "%Y-%m-%d").date()).days > limit:
            old += 1
            continue  # Apollo noticed it this week; the person left months ago (41 of 249 rows last refreshed before December)
        done.add(c["domain"])
        when = f"left on {left}" if left else f"left between {since} and {until}"
        out.append({"company": c["company"] or co.get("name") or c["domain"], "domain": c["domain"], "size": size, "industries": co.get("industry", ""),
                    "signal": f"{title} ({got['left_name']}) {when}" + (f", now at {got['now_company']}" if got["now_company"] else ""),
                    "signal_date": left or until, "evidence_url": got.get("linkedin_url"), "role": title, "left_title": title,
                    "left_name": got["left_name"], "contact_titles": titles})
        if len(out) >= cfg["max_companies"]:
            break
    print(f"{len(gone)} leaders are in the {since} snapshot and missing from {until}; {confirms} looked up on Apollo ({CANDIDATES_PER_TARGET} per company asked for), {len(out)} left recently" + (f", {old} left more than {limit} days ago" if old else ""))
    if still:
        print("  not a departure, so nobody to pitch there:\n" + "\n".join(f"  - {x}" for x in still))
    if left := len(gone) - confirms:
        print(f"  {left} not looked up. The next snapshot is compared with {until}, so they drop out of view. To check more today, delete this run's targets.json and "
              f"rerun with a higher --max: ${watch.CONFIRM_USD} each, the ones above replay free")
    return out


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    """Own list: PredictLeads classified 'leaves' events found in the last 90 days, $0.04 a call."""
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
        titles, size = _ladder(domain, cfg, call, budget, left_title=title)
        return {"company": domain, "domain": domain, "size": size, "industries": "",
                "signal": a.get("headline") or f"{title} left", "signal_date": (a.get("effective_date") or a.get("found_at") or "")[:10],
                "evidence_url": None, "role": title, "left_title": title, "contact_titles": titles,
                "flags": ["unconfirmed"]}  # PredictLeads dates by year and nobody checked the person's employer today
    return None
