"""Steps 2 to 4 shared by every play: the person who feels the gap, a verified
email, an opener that names the signal, and the CSV."""
import csv
import re
from pathlib import Path

from . import companies

PERSON_CAP = 0.02   # USD ceiling per people.search call; free tiers usually answer first
EMAIL_CAP = 0.05    # USD ceiling per email find
VERIFY_CAP = 0.01   # USD ceiling per email verify (about $0.0008 a call)
# Flash since 2026-12-23: the routes benchmark found the same people as Pro at a third of the cost per valid email.
# Since 2026-12-28 the find and the verify are two calls, so each runs on treg's free tier first (30 a day each,
# `treg.FREE`): `:free` refuses X-Treg-Route-Verify. Only `valid` verdicts are sent to. `hiring-signals routes` re-measures.
PEOPLE = "treg.people.search:flash"
EMAIL = "treg.people.email.find:flash"
VERIFY = "treg.people.email.verify"
PHONE = "treg.people.phone.find:flash"
PHONE_CAP = 0.06    # USD ceiling per phone find; only rows with a valid email, only when campaign.json phones_on_best is true

COLUMNS = ["play", "company", "domain", "size", "industries", "signal", "signal_date", "role", "evidence_url",
           "contact_name", "contact_title", "linkedin_url", "email", "email_verified", "phone",
           "opener", "candidates_ready", "candidates", "flags"]


def _first(p: dict, *keys):
    for k in keys:
        if p.get(k):
            return p[k]
    return None


def linkedin_url(raw: str | None) -> str | None:
    """A LinkedIn profile URL, or None. The people finders answer with a bare handle ('sparanjpye', baseten.co
    2026-12-27) or a company web page (wyetechllc.com/about, 2026-12-23); the email finder 422s on both, so the
    email step then goes by name and domain instead."""
    u = (raw or "").strip()
    if "linkedin.com/" in u:
        return u if "://" in u else f"https://{u}"
    if re.fullmatch(r"[A-Za-z0-9_-]{3,}", u):
        return f"https://www.linkedin.com/in/{u}"
    return None


def _same_company(row: dict, domain: str, company: str | None) -> bool:
    """A row that names its employer must name ours; a row that names none is trusted."""
    got = str(_first(row, "company", "company_name", "organization", "employer") or "").lower()
    if not got:
        return True
    want = (company or "").lower()
    stem = domain.split(".")[0]
    return stem in got.replace(" ", "") or bool(want) and any(w in got for w in want.split()[:2] if len(w) > 2)


def person(domain: str, titles: list[str], call, budget, company: str | None = None, exclude_name: str | None = None,
           exclude_titles: bool = True) -> dict | None:
    """First hit down the title preference list whose title and employer both match. Each call capped at PERSON_CAP.
    `exclude_name` is the person who just left (play 1): the finders still list them at the old employer. `exclude_titles`
    drops fractional, interim and assistant titles: right for a contact, wrong for a staff check (a fractional recruiter is still a recruiter)."""
    for t in titles:
        budget.add(PERSON_CAP)
        data, usd = call(PEOPLE, body={"company_domain": domain, "title": t, "limit": 3},
                         headers={"X-Treg-Route-Max-Cost": PERSON_CAP, "X-Treg-Route-Strict-Filters": 1})
        budget.spent -= PERSON_CAP - usd  # settle the reservation to what was charged
        for p in (data.get("output") or {}).get("people") or []:
            name = _first(p, "full_name", "name")
            title = _first(p, "title", "job_title", "headline") or ""
            if exclude_name and name and name.strip().lower() == exclude_name.strip().lower():
                continue
            if name and companies.title_matches(title, [t]) and not (exclude_titles and companies.title_excluded(title)) and _same_company(p, domain, company):
                return {"contact_name": name, "contact_title": title,
                        "linkedin_url": linkedin_url(_first(p, "linkedin_url", "linkedin", "profile_url"))}
    return None


def _find_email(body: dict, call, budget) -> dict:
    budget.add(EMAIL_CAP)
    data, usd = call(EMAIL, body=body, headers={"X-Treg-Route-Max-Cost": EMAIL_CAP, "X-Treg-Route-Domain-Match": "strict"})
    budget.spent -= EMAIL_CAP - usd
    out = data.get("output") or {}
    tr = data.get("_treg") or {}
    if out.get("email") and (tr.get("domain_match") is False or tr.get("outcome") == "weak"):
        return {"email": out["email"], "email_verified": "off_domain"}  # the finder's best answer sits on another company's domain: read before sending, never verified
    verdict = (tr.get("verification") or {}).get("verdict")  # a find that came back checked (Pro, or the old verify header) needs no second call
    if out.get("email") and not verdict:
        verdict = verify(out["email"], call, budget)
    return {"email": out.get("email"), "email_verified": verdict or ""}


def verify(address: str, call, budget) -> str:
    """valid, invalid, catch_all or unknown for one address, through the routed verify (free tier first). unknown on an error."""
    budget.add(VERIFY_CAP)
    try:
        data, usd = call(VERIFY, body={"email": address}, headers={"X-Treg-Route-Max-Cost": VERIFY_CAP})
    except Exception:
        budget.spent -= VERIFY_CAP
        return "unknown"
    budget.spent -= VERIFY_CAP - usd
    out = data.get("output") or {}
    return out.get("status") or ("valid" if out.get("valid") else "unknown")


def email(domain: str, who: dict, call, budget) -> dict:
    """By LinkedIn URL first. When that lands on another company's domain (the finders still hold the previous
    employer for someone months into a job: 3 of 5 rows in play 2's first live run, 2026-12-23), one retry by
    name and domain, which cannot answer with the old employer. The retry wins only when it finds a real address."""
    body = {"linkedin_url": who["linkedin_url"], "domain": domain} if who.get("linkedin_url") else {"domain": domain, "full_name": who["contact_name"]}
    got = _find_email(body, call, budget)
    if (got["email_verified"] == "off_domain" or not got.get("email")) and "linkedin_url" in body and who.get("contact_name"):
        again = _find_email({"domain": domain, "full_name": who["contact_name"]}, call, budget)  # also on a plain miss: the profile lookup is not the only way in
        if again.get("email") and again["email_verified"] != "off_domain":
            return again
    return got


def phone(domain: str, who: dict, call, budget) -> dict:
    """The person's own number through the routed waterfall (the article's FullEnrich step). Empty on a miss."""
    budget.add(PHONE_CAP)
    body = {"linkedin_url": who["linkedin_url"]} if who.get("linkedin_url") else {"domain": domain, "full_name": who["contact_name"]}
    data, usd = call(PHONE, body=body, headers={"X-Treg-Route-Max-Cost": PHONE_CAP})
    budget.spent -= PHONE_CAP - usd
    out = data.get("output") or {}
    got = out.get("phone") or out.get("mobile") or next(iter(out.get("phones") or []), None)
    if isinstance(got, dict):
        got = got.get("number") or got.get("phone")
    return {"phone": got or ""}


class _Blank(dict):
    def __missing__(self, k):
        return ""


def opener(row: dict, cfg: dict) -> str:
    n = int(row.get("candidates_ready") or 0)
    s = "" if n == 1 else "s"  # "1 profile", "2 profiles": {s} in any line
    offer = cfg["offer_with_candidates"].format_map(_Blank({**cfg, "n": n, "s": s})) if n > 0 else cfg["offer_without"]
    return cfg["opener"].format_map(_Blank({**row, "offer": offer, "s": s}))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
