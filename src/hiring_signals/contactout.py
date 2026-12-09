"""contactout.people.search through treg: people who recently changed role, $0.02 a row.
Rows carry a work history by year; shapes vary, so every field is read tolerantly."""
import re
from datetime import date

TOOL = "contactout.people.search"
ROW_USD = 0.02
PAGE = 25


def _g(d: dict, *keys, default=None):
    for k in keys:
        v = d.get(k)
        if v not in (None, "", [], {}):
            return v
    return default


def search(body: dict, call, budget, page_size: int = PAGE) -> list[dict]:
    budget.add(page_size * ROW_USD)
    data, usd = call(TOOL, body={**body, "reveal_info": False, "page_size": page_size})
    budget.spent -= page_size * ROW_USD - usd
    rows = _g(data, "profiles", "results", "data", "people", default=[])
    if isinstance(rows, dict):  # ContactOut keys profiles by LinkedIn URL
        rows = [{"linkedin_url": url, **r} for url, r in rows.items()]
    return [parse(r) for r in rows]


_EXP = re.compile(r"^(?P<title>.+?) at (?P<company>.+?)(?: in (?P<start>\d{4})(?: - (?P<end>\d{4}|Present))?)?$")


def _exp_from_string(e: str) -> dict | None:
    m = _EXP.match(e.strip())
    if not m:
        return None
    end = m.group("end") or ""
    return {"title": m.group("title"), "company": m.group("company"), "domain": "", "start": m.group("start") or "",
            "end": "" if end == "Present" else end, "current": end == "Present" or (not end and bool(m.group("start")))}


def parse(r: dict) -> dict:
    """Flatten one profile: name, linkedin, current and previous role with company and year."""
    r = r.get("profile") or r
    company = r.get("company") if isinstance(r.get("company"), dict) else {}
    exp = []
    for e in _g(r, "experience", "experiences", "work_history", "positions", default=[]) or []:
        if isinstance(e, str):
            x = _exp_from_string(e)
            if x:
                exp.append(x)
            continue
        if not isinstance(e, dict):
            continue
        c = e.get("company") if isinstance(e.get("company"), dict) else {}
        exp.append({"title": _g(e, "title", "job_title", "position", default=""),
                    "company": _g(e, "company_name", default=None) or c.get("name") or (e.get("company") if isinstance(e.get("company"), str) else ""),
                    "domain": _g(e, "company_domain", "domain", default=None) or c.get("domain") or "",
                    "start": str(_g(e, "start_date", "start_year", "from", "start", default="") or "")[:7],
                    "end": str(_g(e, "end_date", "end_year", "to", "end", default="") or "")[:7],
                    "current": bool(e.get("is_current") or e.get("current")) or not _g(e, "end_date", "end_year", "to", "end", default=None)})
    exp.sort(key=lambda e: (e["current"], e["start"] or "", e["end"] or ""), reverse=True)
    cur = exp[0] if exp else {}
    # the role before the current one at a different company: the seat that opened
    prev = next((e for e in exp if not e["current"] and e["company"].lower() != (company.get("name") or cur.get("company", "")).lower()), None)
    return {"contact_name": _g(r, "full_name", "name", default=""),
            "linkedin_url": _g(r, "linkedin_url", "url", "li_url", "profile_url", default=None),
            "contact_title": _g(r, "title", "headline", "current_title", default=None) or cur.get("title", ""),
            "company": _g(r, "company_name", default=None) or company.get("name") or cur.get("company", ""),
            "domain": (_g(r, "company_domain", "domain", default=None) or company.get("domain") or cur.get("domain") or "").lower().removeprefix("www."),
            "location": _g(r, "location", "country", default=""),
            "industry": company.get("industry") or _g(r, "industry", default=""),
            "started": cur.get("start", ""),
            "previous": prev,
            "size": str(company.get("size") or ""),
            "experience": exp}


def months_ago(ym: str, today: date) -> int | None:
    if not ym or len(ym) < 4:
        return None
    y, m = int(ym[:4]), int(ym[5:7]) if len(ym) >= 7 and ym[5:7].isdigit() else 6
    return (today.year - y) * 12 + (today.month - m)
