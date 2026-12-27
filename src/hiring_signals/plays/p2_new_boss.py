"""Play 2, new boss, new team: a leader who started in the last few months.

Sources (decided 2026-12-23, after the article's stack was checked on treg):
1. aiark.people.search, $0.0018 a row: leaders whose current job began within
   `started_within_months`; rows carry month-level start dates and the company's size band.
   ContactOut, the earlier source, dated roles by year and fired on side roles; dropped.
2. The departure watch's snapshots (runs/watch/leaders-*.csv, $0): a leader id that appears
   at a watched company between two snapshots, confirmed through apollo.people.enrich ($0.026),
   which also gives the full name, LinkedIn and start month. Needs two snapshots.
The person found is the contact, so the spine skips the people search and goes straight to email.
"""
import sys
from datetime import date

from .. import companies, config, log, watch
from ..budget import BudgetExceeded
from ..treg import TregError

NAME = "new boss, new team"
HELP = "a VP or head of your function who started recently; they are the contact"
TOOL = "aiark.people.search"
ROW_USD = 0.001825   # 0.5 AI Ark credit a returned row; an empty page is free
PAGE = 50            # SMART title matching is loose; our title match keeps the real leaders, so over-fetch cheaply
LADDER = False       # the new leader is the contact: no people search, so no ladder in the worst case
OWN_USD = 5 * ROW_USD  # own list: one 5-row AI Ark page per domain


def _months(cfg: dict) -> int:
    return int(cfg.get("started_within_months") or 2)


def body(cfg: dict, domain: str | None = None) -> dict:
    ai = config.provider(cfg, "aiark")
    m = _months(cfg)
    contact = {"experience": {"current": {"title": {"any": {"include": {"mode": "SMART", "content": cfg["leader_titles"]}}},
                                          "duration": {"currentJob": {"min": {"year": 0, "month": 0}, "max": {"year": m // 12, "month": m % 12}}}}}}
    if ai.get("location"):
        contact["location"] = ai["location"]
    if domain:
        account = {"domain": {"any": {"include": [domain]}}}
    else:
        account = {k: ai[k] for k in ("employeeSize", "industries") if ai.get(k)}
    return {"page": 0, "size": PAGE, "contact": contact, "account": account}


def estimate(cfg: dict) -> float:
    snaps = watch.snapshots()
    pending = len(watch.arrivals(watch.read_csv(snaps[-2]), watch.read_csv(snaps[-1]))) if len(snaps) >= 2 else 0
    return PAGE * ROW_USD + pending * watch.CONFIRM_USD


def describe(cfg: dict) -> str:
    snaps = watch.snapshots()
    tail = f", then new leader ids between {snaps[-2].stem[8:]} and {snaps[-1].stem[8:]} confirmed at ${watch.CONFIRM_USD}" \
        if len(snaps) >= 2 else " (watch arrivals join once two leader snapshots exist)"
    return f"{TOOL} {body(cfg)}{tail}"


def months_ago(ym: str, today: date) -> int | None:
    if not ym or len(ym) < 7:
        return None
    return (today.year - int(ym[:4])) * 12 + (today.month - int(ym[5:7]))


def _band(emp: dict | None) -> str:
    emp = emp or {}
    return f"{emp.get('start') or ''}-{emp.get('end') or ''}".strip("-")


def _size_ok(emp: dict | None, cfg: dict) -> bool:
    """The row's company band overlaps the aiark employeeSize range; AI Ark let 11-50 and a nonprofit through on 2026-12-23."""
    want = ((config.provider(cfg, "aiark").get("employeeSize") or {}).get("range") or [{}])[0]
    if not emp or not want:
        return True
    lo = emp.get("start") or 0
    return (want.get("start") or 0) <= lo <= (want.get("end") or 10 ** 9)  # the band's floor sits inside the range: 11-50 is out, 51-200 in


def parse(r: dict, cfg: dict, today: date) -> dict | None:
    """One AI Ark row to a target, or None: the current position must carry a leader title that began within the window."""
    pr, co, link = r.get("profile") or {}, r.get("company") or {}, r.get("link") or {}
    groups = r.get("position_groups") or []
    cur, pos = {}, None
    for g in groups:  # every open group: a side role listed first must not hide the leader seat
        if (g.get("date") or {}).get("end"):
            continue
        pos = next((p for p in g.get("profile_positions") or [] if not (p.get("date") or {}).get("end")
                    and companies.title_matches(p.get("title") or "", cfg["leader_titles"]) and not companies.title_excluded(p.get("title") or "")), None)
        if pos:
            cur = g
            break
    if not pos or not pr.get("full_name"):
        return None
    started = ((pos.get("date") or {}).get("start") or "")[:7]
    ago = months_ago(started, today)
    if ago is None or ago > _months(cfg):
        return None
    emp = (cur.get("company") or {}).get("employees")
    if not _size_ok(emp, cfg):
        return None
    top, grp = (co.get("summary") or {}).get("name") or "", (cur.get("company") or {}).get("name") or ""
    if top and grp and watch.norm_name(top) != watch.norm_name(grp):
        return None  # the seat is at one company, the row's domain at another: never congratulate the wrong employer
    name = top or grp
    d = companies.domain((co.get("link") or {}).get("domain") or (co.get("link") or {}).get("website"))
    if not name or not d or companies.is_ats(d):
        return None
    industry = ", ".join(co.get("industries") or []) or (co.get("summary") or {}).get("industry") or ""
    return {"company": name, "domain": d, "size": _band(emp), "industries": industry,
            "signal": f"New {pos['title']}, started {started}", "signal_date": started,
            "evidence_url": link.get("linkedin") or "", "role": "", "market": industry,
            "contact_name": pr["full_name"], "contact_title": pos["title"], "linkedin_url": link.get("linkedin")}


def _search(b: dict, call, budget, cfg: dict, today: date) -> list[dict]:
    """One AI Ark page as targets; [] and an incomplete mark on a provider error or a budget stop, so the arrivals
    already confirmed ($0.026 each) are kept."""
    try:
        budget.add(b["size"] * ROW_USD)
        data, usd = call(TOOL, body=b)
    except TregError as e:
        log.event("discovery_error", tool=TOOL, error=str(e)[:300])
        print(f"{TOOL}: {str(e)[:160]}", file=sys.stderr)
        budget.mark("error")
        return []
    except BudgetExceeded:
        budget.mark("budget")
        return []
    budget.spent -= b["size"] * ROW_USD - usd
    return [t for t in (parse(r, cfg, today) for r in data.get("content") or []) if t]


def _arrivals(cfg: dict, call, budget, today: date) -> list[dict]:
    snaps = watch.snapshots()
    if len(snaps) < 2:
        return []
    out = []
    for a in watch.arrivals(watch.read_csv(snaps[-2]), watch.read_csv(snaps[-1])):
        if a["domain"] in cfg.get("skip", ()):
            continue
        try:
            got = watch.arrival_detail(a, call, budget, cfg["leader_titles"])
        except TregError as e:
            log.event("discovery_error", domain=a["domain"], error=str(e)[:300])
            print(f"{a['domain']}: {str(e)[:160]}", file=sys.stderr)
            budget.mark("error")
            continue
        except BudgetExceeded:
            budget.mark("budget")
            break
        if not got or (months_ago(got["started"], today) or 0) > _months(cfg):
            continue
        out.append({"company": a["company"], "domain": a["domain"], "size": "", "industries": "",
                    "signal": f"New {got['title'] or a['title']}, started {got['started'] or 'between ' + snaps[-2].stem[8:] + ' and ' + snaps[-1].stem[8:]}",
                    "signal_date": got["started"], "evidence_url": got["linkedin_url"] or "", "role": "", "market": "",
                    "contact_name": got["name"], "contact_title": got["title"] or a["title"], "linkedin_url": got["linkedin_url"]})
    return out


def _newest_first(targets: list[dict]) -> list[dict]:
    """The freshest start gets the congratulations; 4 of 5 live rows on 2026-12-23 were 8 to 12 weeks in."""
    return sorted(targets, key=lambda t: t.get("signal_date") or "", reverse=True)


def find(cfg: dict, call, budget, today: date) -> list[dict]:
    out: dict[str, dict] = {}
    for t in _arrivals(cfg, call, budget, today) + _search(body(cfg), call, budget, cfg, today):
        out.setdefault(t["domain"], t)
    if len(watch.snapshots()) < 2:
        print("play 2: watch arrivals need two leader snapshots (week mon takes one); AI Ark only this run", file=sys.stderr)
    return _newest_first(list(out.values()))


def check(domain: str, cfg: dict, call, budget, today: date) -> dict | None:
    for t in _search({**body(cfg, domain), "size": 5}, call, budget, cfg, today):
        t["domain"] = domain
        return t
    return None
