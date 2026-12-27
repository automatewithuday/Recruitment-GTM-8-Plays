"""Play 7, the talent map: the bench plays 1 to 6 send from.

treg.people.search with the function's talent query, location and keywords, then
Sonnet scores each profile 1 to 10 on time in role and listed skills. The top
`shortlist` land in candidates.csv with an empty `agreed` column the agency fills
in by hand after speaking to each person. Only agreed rows ever reach an email.

candidates.csv is the bench, not a run log: a run appends this week's shortlist and
never touches a row already there (its `agreed` mark included), so imported shortlists
and last month's agreed people survive the Friday refresh.
"""
import csv
import hashlib
import json
import re
import sys
from datetime import date

from .. import companies, llm
from ..cache import RunDir

NAME = "talent map"
HELP = "pull and score candidates for one role and place; fills candidates.csv"
ROW_CAP = 0.002  # exa (Flash's pick for a free-text q): $0.007 a call plus $0.001 a row past 10, so 100 rows settle at $0.097 (ledger 2026-12-27)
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
            "title_until": g("title_until", "end_date"),
            "summary": str(g("summary", "description", "snippet"))[:600]}
    if not row["title"]:
        m = re.search(r"Title: ([^|]+)", row["summary"])
        row["title"] = m.group(1).strip() if m else ""
    return row


def years_since(since: str, today: date, until: str = "") -> str:
    """'2024-09-01' -> '2.3' at 2026-12-27; '' when the provider gave no date or the job has ended."""
    m = re.match(r"(\d{4})-(\d{2})(?:-(\d{2}))?", since or "")
    if not m or until:
        return ""
    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 1))
    return f"{max((today - d).days, 0) / 365.25:.1f}"


def read_bench(path) -> list[dict]:
    """The agency's bench as saved, Excel's BOM included. A file whose columns changed (semicolons, a renamed header)
    stops the run: rewriting it would blank every row."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        rows = list(r)
        missing = set(COLUMNS) - set(r.fieldnames or [])
    if missing:
        raise SystemExit(f"{path}: columns {sorted(missing)} missing; save it as comma-separated CSV with the original headers")
    return rows


def run(cfg: dict, budget, call, today: date) -> list[dict]:
    run_dir = RunDir(f"{cfg['slug']}-p7")
    bench_path = run_dir.path / "candidates.csv"
    bench = read_bench(bench_path)
    known = {companies.linkedin_key(r.get("linkedin_url")) for r in bench} - {""}
    tag = f"{today:%Y-%m-%d}-" + hashlib.sha1(json.dumps([cfg["talent_query"], cfg["talent_location"], cfg["talent_keywords"], cfg["limit"]]).encode()).hexdigest()[:8]
    people = run_dir.read(f"people-{tag}")  # dated and keyed by the query: a rerun the same day is free, a changed query pulls again
    if people is None:
        people, cursor, want = [], None, cfg["limit"]
        while want > 0:  # exa does not page, so one run brings at most PAGE new profiles; the loop is for a provider that does
            page = min(want, PAGE)
            cap = min(page * ROW_CAP, budget.cap - budget.spent)  # reserve what is left, treg caps the call to it
            budget.add(cap)
            body = {"q": f"{cfg['talent_query']} in {cfg['talent_location']}", "location": cfg["talent_location"],
                    "keywords": cfg["talent_keywords"], "limit": page, **({"cursor": cursor} if cursor else {})}
            # Flash: cheaper providers first, no contact check. Nobody is emailed from this list; Sonnet scores it
            # and the agency speaks to each person. No X-Treg-Route-Strict-Filters: with a free-text q no provider
            # can apply location and keywords as filters, so the header is a 422 (2026-12-27). exa reads them from q
            # and returns each row's location; the score prompt marks a profile outside the place down to 1.
            data, usd = call("treg.people.search:flash", body=body, headers={"X-Treg-Route-Max-Cost": cap})
            budget.spent -= cap - usd
            out = data.get("output") or {}
            got = [_person(p) for p in out.get("people") or []]
            people += [p for p in got if p["name"] and companies.linkedin_key(p["linkedin_url"]) not in known]
            cursor, want = out.get("next_cursor"), want - page
            if not got or not cursor:
                break
        run_dir.write(f"people-{tag}", people)
    scored = run_dir.read(f"scored-{tag}")
    if scored is None:
        scores = llm.score(people, cfg)
        failed = sum(1 for s in scores if not s["score"] and not s["reason"])  # a batch Sonnet never answered
        scored = [{**p, "role": cfg["talent_role"], **s, "agreed": ""} for p, s in zip(people, scores)]
        for r in scored:
            r["years_in_role"] = years_since(r.get("title_since"), today, r.get("title_until") or "") or r["years_in_role"]  # the provider's date beats Sonnet's guess
        scored.sort(key=lambda r: -(r.get("score") or 0))
        if failed:
            print(f"play 7: {failed} of {len(scored)} profiles not scored (claude -p failed); they are left out and scored again on a rerun", file=sys.stderr)
        else:
            run_dir.write(f"scored-{tag}", scored)
    # the shortlist is the top N of this pull; people already on the bench are left out of it, never replaced by the next N
    top = [r for r in scored[: cfg["shortlist"]] if companies.linkedin_key(r["linkedin_url"]) not in known and r.get("score")]
    with bench_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(bench + top)
    return top
