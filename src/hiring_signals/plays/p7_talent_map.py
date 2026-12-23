"""Play 7, the talent map: the bench plays 1 to 6 send from.

treg.people.search with the function's talent query, location and keywords, then
Sonnet scores each profile 1 to 10 on time in role and listed skills. The top
`shortlist` land in candidates.csv with an empty `agreed` column the agency fills
in by hand after speaking to each person. Only agreed rows ever reach an email.
"""
import csv
import re
from datetime import date

from .. import llm
from ..cache import RunDir

NAME = "talent map"
HELP = "pull and score candidates for one role and place; fills candidates.csv"
ROW_CAP = 0.02
PAGE = 100
COLUMNS = ["name", "title", "company", "location", "linkedin_url", "role", "years_in_role", "score", "reason", "agreed"]


def estimate(cfg: dict) -> float:
    return cfg["limit"] * ROW_CAP


def describe(cfg: dict) -> str:
    return f"treg.people.search:flash q={cfg['talent_query']!r} location={cfg['talent_location']!r} keywords={cfg['talent_keywords']} limit={cfg['limit']}"


def _person(p: dict) -> dict:
    g = lambda *ks: next((p[k] for k in ks if p.get(k)), "")
    row = {"name": g("full_name", "name"), "title": g("title", "job_title", "headline"), "company": g("company", "company_name", "organization"),
            "location": g("location", "country"), "linkedin_url": g("linkedin_url", "profile_url", "linkedin", "url"), "title_since": g("title_since"),
            "summary": str(g("summary", "description", "snippet"))[:600]}
    if not row["title"]:
        m = re.search(r"Title: ([^|]+)", row["summary"])
        row["title"] = m.group(1).strip() if m else ""
    return row


def run(cfg: dict, budget, call, today: date) -> list[dict]:
    run_dir = RunDir(f"{cfg['slug']}-p7")
    people = run_dir.read("people")
    if people is None:
        people, cursor, want = [], None, cfg["limit"]
        while want > 0:  # exa, the one provider with structured rows, takes at most 100 rows a call
            page = min(want, PAGE)
            cap = min(page * ROW_CAP, budget.cap - budget.spent)  # reserve what is left, treg caps the call to it
            budget.add(cap)
            body = {"q": f"{cfg['talent_query']} in {cfg['talent_location']}", "location": cfg["talent_location"],
                    "keywords": cfg["talent_keywords"], "limit": page, **({"cursor": cursor} if cursor else {})}
            # Flash: cheaper providers first, no contact check. Nobody is emailed from this list; Sonnet scores it
            # and the agency speaks to each person. Strict filters drop rows from another state or country.
            data, usd = call("treg.people.search:flash", body=body, headers={"X-Treg-Route-Max-Cost": cap, "X-Treg-Route-Strict-Filters": 1})
            budget.spent -= cap - usd
            out = data.get("output") or {}
            got = [_person(p) for p in out.get("people") or []]
            people += [p for p in got if p["name"]]
            cursor, want = out.get("next_cursor"), want - page
            if not got or not cursor:
                break
        run_dir.write("people", people)
    scored = run_dir.read("scored")
    if scored is None:
        scores = llm.score(people, cfg)
        scored = [{**p, "role": cfg["talent_role"], **s, "agreed": ""} for p, s in zip(people, scores)]
        scored.sort(key=lambda r: -(r.get("score") or 0))
        run_dir.write("scored", scored)
    top = scored[: cfg["shortlist"]]
    with (run_dir.path / "candidates.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(top)
    return top
