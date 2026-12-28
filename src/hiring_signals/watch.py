"""The departure detector behind play 1: a watchlist of growing ICP companies, a weekly $0
snapshot of their leaders from Apollo, the diff that names where a leader disappeared, and a
$0.026 confirm that also yields the departed person's name.

Why: no treg source dates a leader's departure to the week (ContactOut dates by year,
PredictLeads' feed has no title filter; measured 2026-12-23). apollo.people.search is free on
treg because it returns no contact data, takes 1,000 domains and the titles in one call, and
its person ids are stable: two snapshots a week apart are the signal.

Files under runs/watch/: companies.csv (the watchlist), leaders-<date>.csv (one a snapshot).
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

from . import companies, config

DIR = Path("runs/watch")
COMPANY_COLUMNS = ["domain", "name", "headcount", "industry", "growth", "linkedin_url"]
LEADER_COLUMNS = ["apollo_id", "first_name", "title", "company", "domain", "last_refreshed_at"]
APOLLO_SEARCH = "apollo.people.search"   # $0 on treg: no contact data comes back
APOLLO_ENRICH = "apollo.people.enrich"   # $0.026 a success: the confirm step, and the departed person's name
CONFIRM_USD = 0.026
CHUNK = 1000        # domains per Apollo call, its cap
PAGE = 100          # rows per Apollo page, its cap
ICYPEAS_PAGE = 200  # rows per icypeas page, its cap


def companies_path() -> Path:
    return DIR / "companies.csv"


def leaders_path(today: date) -> Path:
    return DIR / f"leaders-{today:%Y-%m-%d}.csv"


def snapshots() -> list[Path]:
    return sorted(DIR.glob("leaders-*.csv")) if DIR.exists() else []


def read_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open())) if p.exists() else []


def _write(p: Path, rows: list[dict], cols: list[str]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _suppressed(cfg: dict) -> set[str]:
    p = Path(cfg.get("suppression_file") or "")
    return {(r.get("domain") or "").strip().lower() for r in read_csv(p)} if p.exists() else set()


def build(cfg: dict, call, budget) -> list[dict]:
    """watch_companies growing ICP companies from icypeas (its own vocabulary from config/icp.yaml), paged by token."""
    want, months = cfg["watch_companies"], cfg.get("growth_months", 6)
    q = {**config.provider(cfg, "icypeas"),
         "headcountGrowth": {"min": cfg["watch_growth_pct"], "timespan": f"{months}months"},
         "type": {"exclude": ["Government Agency", "Nonprofit", "Educational", "Self-Employed", "Self-Owned"]}}
    out, seen, token, skip = [], set(), None, _suppressed(cfg)
    while len(out) < want:
        size = min(ICYPEAS_PAGE, want - len(out))
        budget.add(size * companies.GROWTH_ROW_USD)
        data, usd = call("icypeas.companies.search", body={"query": q, "pagination": {"size": size, **({"token": token} if token else {})}})
        budget.spent -= size * companies.GROWTH_ROW_USD - usd
        leads = data.get("leads") or []
        for c in leads:
            d = companies.domain(c.get("website"))
            if not d or companies.is_ats(d) or d in seen or d in skip:
                continue
            seen.add(d)
            out.append({"domain": d, "name": c.get("name") or "", "headcount": c.get("numberOfEmployees") or "",
                        "industry": c.get("industry") or "", "growth": companies.growth_of(c, months) or "", "linkedin_url": c.get("url") or ""})
        token = (data.get("pagination") or {}).get("token")
        if not leads or not token:
            break
    _write(companies_path(), out[:want], COMPANY_COLUMNS)
    return out[:want]


_SUFFIX = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|gmbh|plc|sa|ag)\b")


def norm_name(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", _SUFFIX.sub("", (name or "").lower()))


def snapshot(cfg: dict, call, budget, today: date) -> list[dict]:
    """Every leader at the watchlist companies, from Apollo, $0. Apollo returns no domain, so the row's
    organization name is mapped back through companies.csv. A same-day snapshot is read, not retaken."""
    p = leaders_path(today)
    if p.exists():
        return read_csv(p)
    cos = read_csv(companies_path())
    if not cos:
        raise SystemExit("no watchlist: run `hiring-signals watch build campaign.json --budget 1` first")
    by_name = {norm_name(c["name"]): c["domain"] for c in cos if c.get("name")}
    ap = config.provider(cfg, "apollo")
    rows: list[dict] = []
    domains = [c["domain"] for c in cos]
    for i in range(0, len(domains), CHUNK):
        chunk, page = domains[i:i + CHUNK], 1
        while True:
            data, _ = call(APOLLO_SEARCH, body={**ap, "person_titles": cfg["leader_titles"], "q_organization_domains_list": chunk,
                                                 "per_page": PAGE, "page": page})
            people = data.get("people") or []
            for q in people:
                title = q.get("title") or ""
                if not companies.title_matches(title, cfg["leader_titles"]) or companies.title_excluded(title):
                    continue  # Apollo matches titles loosely: "Head of Legal Engineering" for "Head of Engineering"
                org = (q.get("organization") or {}).get("name") or ""
                rows.append({"apollo_id": q.get("id"), "first_name": q.get("first_name") or "", "title": title, "company": org,
                             "domain": by_name.get(norm_name(org), ""), "last_refreshed_at": (q.get("last_refreshed_at") or "")[:10]})
            if not people or page * PAGE >= (data.get("total_entries") or 0) or page >= 500:
                break
            page += 1
    rows = list({r["apollo_id"]: r for r in rows}.values())  # Apollo repeats a person across pages (seen live 2026-12-23)
    last = snapshots()
    if not rows or (last and len(rows) < len(read_csv(last[-1])) / 2):
        raise SystemExit(f"watch: Apollo answered {len(rows)} leaders" + (f" against {len(read_csv(last[-1]))} in {last[-1].name}" if last else "")
                         + "; not saved, a diff against it would read every leader as departed. If the watchlist was rebuilt smaller on purpose, "
                           "move the older leaders-*.csv out of runs/watch/ and take the snapshot again")
    unmapped = sum(1 for r in rows if not r["domain"])
    if unmapped:
        print(f"watch: {unmapped} of {len(rows)} leader rows name a company not in companies.csv; they cannot be pitched", file=sys.stderr)
    _write(p, rows, LEADER_COLUMNS)
    return rows


def departures(prev: list[dict], cur: list[dict], watched: set[str] | None = None) -> list[dict]:
    """Leaders in prev whose Apollo id is gone from cur, or now sits under another company. A company with two or
    more leaders in prev and none in cur was dropped by the index: unknown, not departed. A company no longer in
    `watched` (the current companies.csv) left the list, not the person. Every departed leader is returned; the
    caller confirms them in order and stops per company after the first real one."""
    prev = list({r["apollo_id"]: r for r in prev}.values())  # counts are of distinct people
    cur = list({r["apollo_id"]: r for r in cur}.values())
    cur_by_id = {r["apollo_id"]: r for r in cur}
    cur_count = {}
    for r in cur:
        cur_count[norm_name(r["company"])] = cur_count.get(norm_name(r["company"]), 0) + 1
    prev_count = {}
    for r in prev:
        prev_count[norm_name(r["company"])] = prev_count.get(norm_name(r["company"]), 0) + 1
    out: list[dict] = []
    for r in prev:
        key = norm_name(r["company"])
        if not r.get("domain") or (watched is not None and r["domain"] not in watched):
            continue
        now = cur_by_id.get(r["apollo_id"])
        if now and norm_name(now["company"]) == key:
            continue  # still there
        if not now and cur_count.get(key, 0) == 0 and prev_count.get(key, 0) >= 2:
            continue  # the whole company vanished from the index
        out.append({**r, "moved_to": (now or {}).get("company", "")})
    return out


def confirm(cand: dict, call, budget) -> dict | None:
    """apollo.people.enrich by id: the person's employer today, full name and LinkedIn. None when still at the company;
    `cand["answer"]` then says what Apollo answered, for the run's printout."""
    budget.add(CONFIRM_USD)
    data, usd = call(APOLLO_ENRICH, params={"id": cand["apollo_id"]}, method="POST")
    budget.spent -= CONFIRM_USD - usd
    p = data.get("person") or {}
    if not p:
        cand["answer"] = "Apollo has no answer: unknown"
        return None  # an empty answer proves nothing; never a departure
    org = p.get("organization") or {}
    now_domain = companies.domain(org.get("primary_domain") or org.get("website_url"))
    same_domain = bool(now_domain) and now_domain == cand["domain"]
    same_name = bool(org.get("name")) and norm_name(org["name"]) == norm_name(cand["company"])  # alias domains: getacme.com vs acme.com
    if same_domain or same_name:
        cand["answer"] = f"{p.get('name') or cand.get('first_name', '')}, {p.get('title') or 'no title'}: still there today"
        return None
    want = norm_name(cand.get("company"))
    old = next((j for j in p.get("employment_history") or [] if norm_name(j.get("organization_name")) == want and j.get("end_date")), {})
    return {"left_name": p.get("name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x) or cand.get("first_name", ""),
            "linkedin_url": p.get("linkedin_url"), "now_company": org.get("name") or cand.get("moved_to") or "", "now_title": p.get("title") or "",
            "left_date": str(old.get("end_date") or "")[:10]}  # when the old job ended, from the enrich already paid for; '' when Apollo has no date


def arrivals(prev: list[dict], cur: list[dict]) -> list[dict]:
    """Play 2's free signal: leaders in cur whose Apollo id was not in prev, at a company both snapshots list
    (a company new to the index or the watchlist proves nothing). One row per company."""
    prev_ids = {r["apollo_id"] for r in prev}
    prev_cos = {norm_name(r["company"]) for r in prev}
    out: dict[str, dict] = {}
    for r in cur:
        if r.get("domain") and r["apollo_id"] not in prev_ids and norm_name(r["company"]) in prev_cos:
            out.setdefault(r["domain"], r)
    return list(out.values())


def arrival_detail(cand: dict, call, budget, leader_titles: list[str] | None = None) -> dict | None:
    """apollo.people.enrich by id for an arrival: full name, LinkedIn, and the start month of the current role at
    that company (the history entry whose organization is the company, not a side role listed first). None when
    Apollo no longer places them there, or when the title is not a leader title ("Fractional CTO")."""
    budget.add(CONFIRM_USD)
    data, usd = call(APOLLO_ENRICH, params={"id": cand["apollo_id"]}, method="POST")
    budget.spent -= CONFIRM_USD - usd
    p = data.get("person") or {}
    org = p.get("organization") or {}
    now_domain = companies.domain(org.get("primary_domain") or org.get("website_url"))
    if now_domain and now_domain != cand["domain"]:
        return None
    current = [j for j in p.get("employment_history") or [] if j.get("current") and not j.get("end_date")]
    if any("organization_name" in j for j in current):
        want = norm_name(cand.get("company"))
        job = next((j for j in current if norm_name(j.get("organization_name")) == want), {})
    else:
        job = next(iter(current), {})
    title = p.get("title") or job.get("title") or ""
    if leader_titles and (not companies.title_matches(title, leader_titles) or companies.title_excluded(title)):
        return None
    return {"name": p.get("name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x) or cand.get("first_name", ""),
            "linkedin_url": p.get("linkedin_url"), "title": title, "started": str(job.get("start_date") or "")[:7]}
