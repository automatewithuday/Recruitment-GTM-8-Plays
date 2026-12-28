"""Shared company helpers: domain hygiene, one company's jobs, growth lists."""
import html
import re
import urllib.error
import urllib.request
from datetime import date
from functools import lru_cache
from urllib.parse import urlparse

from . import config

# job systems that hirebase sometimes reports as the employer's domain
ATS_DOMAINS = {"icims.com", "greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "smartrecruiters.com",
               "myworkdayjobs.com", "jobvite.com", "bamboohr.com", "breezy.hr", "applytojob.com", "recruitee.com",
               "paylocity.com", "adp.com", "ultipro.com", "successfactors.com", "taleo.net", "manatal.com",
               "linkedin.com", "indeed.com", "glassdoor.com",
               "calendly.com", "linktr.ee", "bit.ly", "jotform.com", "lnk.bio", "beacons.ai"}  # link hosts icypeas reports as a website (2026-12-27)

JOBS_CAP = 0.045  # USD ceiling for one treg.companies.jobs call: free boards, hirebase, then PredictLeads


def domain(link: str | None) -> str:
    link = (link or "").strip().lower()
    host = urlparse(link if "://" in link else f"//{link}").netloc or link
    return host.removeprefix("www.").strip("/")


# who may hold the job: a line in the post that can rule out an agency's candidates. Printed to read, never a filter.
_LIMITS = re.compile(r"\bu\.?s\.? (?:persons?|citizens?)\b|citizenship|clearance|export[- ]control|\bitar\b|sponsorship|no agencies", re.I)
_EEO = re.compile(r"regard|discriminat|equal opportunity|e-verify", re.I)  # every US post lists citizenship in its equal-opportunity line


def limits(text: str | None) -> list[str]:
    text = html.unescape(html.unescape((text or "").replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u0026", "&").replace("\\n", "\n")))
    text = re.sub(r"</?(?:strong|b|em|i|span|a|u)\b[^>]*>", "", text)
    lines = (re.sub(r"\s+", " ", x).strip() for x in re.split(r"<[^>]*>|\n+|(?<=[a-z)][.!?])\s+(?=[A-Z])", text))
    return list(dict.fromkeys(x[:220] for x in lines if 12 < len(x) < 600 and _LIMITS.search(x) and not _EEO.search(x) and x[0] != "{" and "?" not in x[-3:]))[:3]


@lru_cache(maxsize=None)
def _post(url: str | None) -> tuple[bool, str | None, list[str], bool]:
    """One free GET on a post: (closed, the YYYY-MM-DD date the page shows, the lines limiting who can be hired, the page was read). Closed
    only on a 404 or 410 (Lever, Ashby and Greenhouse once a post closes: 1 of 12 play 4 rows on 2026-12-27) or a
    closed-post redirect. A block, a timeout or any other answer counts as live: the check is free and must never drop a real row."""
    if not url:
        return False, None, [], False
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as resp:
            final = (resp.geturl() or "").lower()
            if "error=true" in final or final.rstrip("/").endswith("/oops"):  # Greenhouse and apply.workable.com redirect a closed post with a 200 (2026-12-27)
                return True, None, [], True
            page = resp.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code in (404, 410), None, [], False
    except Exception:
        return False, None, [], False
    dates = set(re.findall(r'"datePosted"\s*:\s*"(\d{4}-\d{2}-\d{2})', page))
    try:  # two dates means a list of jobs, not this post
        shown = date.fromisoformat(dates.pop()).isoformat() if len(dates) == 1 else None
    except ValueError:
        shown = None
    return False, shown, limits(page), True


def post_gone(url: str | None) -> bool:
    return _post(url)[0]


def post_page(url: str | None) -> tuple[str | None, list[str], bool]:
    """(date the page shows, its limits, whether the page was read). The date was later than hirebase's on 5 of the 10 posts that stated one
    (2026-12-28): hirebase keeps the day the job was created, the page the day it was last republished. hirebase's
    description is cut short, so a limit such as "must be a U.S. person" is often only on the page."""
    return _post(url)[1:]


@lru_cache(maxsize=None)
def site(d: str) -> tuple[str, str]:
    """One free GET on a domain's home page: (the domain it lands on, the page's title). ('', '') when it does not answer.
    Says whose domain an off_domain email sits on: a redirect to the company's own site, or another firm."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{d}", headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as resp:
            page = resp.read(300_000).decode("utf-8", "replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
            return domain(resp.geturl()), re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()[:100] if m else ""
    except Exception:
        return "", ""


def unmangle(text: str | None) -> str:
    """UTF-8 that a provider decoded as Windows-1252 ('â€”' for a dash), put back. Anything else comes back unchanged."""
    text = text or ""
    try:
        return text.encode("cp1252").decode("utf-8")
    except UnicodeError:
        return text


def is_ats(d: str) -> bool:
    return d in ATS_DOMAINS or any(d.endswith("." + a) for a in ATS_DOMAINS)


_SYN = [("senior vice president", "svp"), ("executive vice president", "evp"), ("vice president", "vp"),
        ("chief technology officer", "cto"), ("chief technical officer", "cto"), ("chief revenue officer", "cro"),
        ("chief executive officer", "ceo"), ("chief operating officer", "coo"), ("chief financial officer", "cfo"),
        ("chief marketing officer", "cmo"), ("chief product officer", "cpo"), ("chief information officer", "cio"),
        ("chief information security officer", "ciso"), ("chief people officer", "cpeo"), ("chief human resources officer", "chro"),
        ("&", "and"), (",", " "), ("-", " "), ("(", " "), (")", " ")]  # spelled-out titles normalise to the abbreviation an agency writes (2026-12-27)


def norm_title(title: str | None) -> str:
    t = (title or "").lower()
    for a, b in _SYN:
        t = t.replace(a, b)
    return " ".join(w for w in t.split() if w != "of")


def is_c_level(title: str | None) -> bool:
    """CTO, Chief Technology Officer, CRO...: when one leaves, the CEO is the person to pitch, not a report."""
    n = norm_title(title)
    return any(re.fullmatch(r"c[a-z]{1,3}o", w) for w in n.split()) or "chief" in n


EXCLUDE_WORDS = ("fractional", "interim", "former", "advisor", "adviser", "retired", "ex ", "field cto", "assistant",
                 "chief of staff",  # "Chief of Staff to the CTO" matched CTO on 2026-12-23
                 "part-time", "part time", "deputy", "office of the", "acting", "board member")  # reviewers 2026-12-27: none of these owns the hire


def title_excluded(title: str | None) -> bool:
    t = " " + (title or "").lower() + " "
    return any(w in t for w in EXCLUDE_WORDS)


def title_matches(title: str | None, wanted: list[str]) -> bool:
    """The wanted title appears as a contiguous phrase after normalisation: "VP, Engineering & Product" and
    "Vice President of Engineering" match "VP Engineering"; "VP Data Engineering" and "Head of Legal Engineering"
    do not (word-subset matching let both through on 2026-12-23)."""
    t = f" {norm_title(title)} "
    return any(f" {norm_title(want)} " in t for want in wanted if norm_title(want))


def linkedin_key(url: str | None) -> str:
    """One key for the same profile however it was written: no scheme, no www, no query, no trailing slash, lowercase."""
    u = (url or "").strip().lower().split("?")[0].split("#")[0]
    u = u.removeprefix("https://").removeprefix("http://").removeprefix("www.")
    return u.rstrip("/")


def matched_title(title: str | None, wanted: list[str]) -> str | None:
    """The entry of `wanted` that `title` matches, as the list spells it: what an opener may say."""
    return next((w for w in wanted if title_matches(title, [w])), None)


def _job_row(j: dict) -> dict:
    """Flatten a provider-native job row (hirebase, ATS boards, PredictLeads) to title/posted/url/description."""
    a = j.get("attributes") or {}
    return {"title": j.get("job_title") or j.get("title") or j.get("text") or a.get("title"),
            "posted": (j.get("date_posted") or j.get("first_ingested") or j.get("updated_at") or j.get("publishedAt")
                       or a.get("first_seen_at") or (str(j.get("createdAt"))[:10] if j.get("createdAt") else None) or "")[:10] or None,
            "url": j.get("application_link") or j.get("absolute_url") or j.get("hostedUrl") or j.get("jobUrl") or a.get("url"),
            "description": j.get("description") or j.get("content") or j.get("descriptionPlain") or a.get("description") or "",
            "company": j.get("company_name") or (j.get("company_data") or {}).get("name")}


def jobs(domain_: str, cfg: dict, call, budget, limit: int = 50) -> list[dict]:
    """One company's open postings through the routed endpoint, flattened. Misses are []."""
    budget.add(JOBS_CAP)
    data, usd = call("treg.companies.jobs", body={"domain": domain_, "limit": limit},
                     headers={"X-Treg-Route-Max-Cost": JOBS_CAP})
    budget.spent -= JOBS_CAP - usd
    return [_job_row(j) for j in (data.get("output") or {}).get("jobs") or []]


POSTING_CAP = 0.025  # hirebase $0.00175 a row, then TheirStack $0.02 a row on a miss; a miss is free on both (ledger 2026-12-27)


def has_posting_for(domain_: str, title: str, cfg: dict, call, budget) -> bool:
    """One live post with that title at that domain. Limit 1 is enough to know, and keeps TheirStack's reserve
    (limit x $0.02) under the cap so a hirebase miss gets a second index; at limit 5 only hirebase was ever asked."""
    budget.add(POSTING_CAP)
    data, usd = call("treg.companies.jobs.search", body={"domain": domain_, "title": title, "limit": 1},
                     headers={"X-Treg-Route-Max-Cost": POSTING_CAP})
    budget.spent -= POSTING_CAP - usd
    return bool((data.get("output") or {}).get("jobs"))


GROWTH_ROW_USD = 0.00038


def growth_list(cfg: dict, call, budget, size: int = 100, skip=frozenset()) -> list[dict]:
    """Companies that grew headcount, from icypeas ($0.00038 a row). Location, headcount and industry come
    straight from config/icp.yaml's icypeas blocks, in icypeas's own vocabulary. Rows in `skip` (already pitched)
    and rows without a growth figure are left out here, so a caller's slice is of companies it can actually screen."""
    q = {**config.provider(cfg, "icypeas"),
         "headcountGrowth": {"min": cfg["growth_pct"], "timespan": f"{cfg.get('growth_months', 6)}months"},
         "type": {"exclude": ["Government Agency", "Nonprofit", "Educational", "Self-Employed", "Self-Owned"]}}
    budget.add(size * GROWTH_ROW_USD)
    data, usd = call("icypeas.companies.search", body={"query": q, "pagination": {"size": size}})
    budget.spent -= size * GROWTH_ROW_USD - usd  # settle the reservation: a replay is free, a short page costs less
    out = []
    for c in data.get("leads") or []:
        d = domain(c.get("website"))
        growth = growth_of(c, cfg.get("growth_months", 6))
        ceiling = cfg.get("growth_max_pct")
        if not d or is_ats(d) or d in skip or growth is None or (ceiling and growth > ceiling):  # 700% in six months is an acquisition, not referral hiring
            continue
        out.append({"company": c.get("name"), "domain": d, "size": str(c.get("numberOfEmployees") or ""),
                    "industries": c.get("industry") or "", "linkedin_url": c.get("url"), "growth": growth})
    return out


def growth_of(c: dict, months: int = 6):
    """An icypeas lead's headcount growth percentage over the span, or None."""
    span = {6: "SIX_MONTHS", 12: "YEAR", 24: "TWO_YEAR"}.get(months, "SIX_MONTHS")
    return next((g.get("percentage") for g in c.get("employeeGrowth") or [] if isinstance(g, dict) and g.get("timespan") == span), None)


def workforce(domain_: str, call, budget) -> dict | None:
    """Headcount history by department for one domain ($0.0098). None on a miss."""
    budget.add(0.0098)
    try:
        data, usd = call("companyenrich.companies.workforce", params={"domain": domain_})
    except Exception:
        budget.spent -= 0.0098
        return None
    budget.spent -= 0.0098 - usd
    return data if data.get("history") else None


HEADCOUNT_CAP = 0.01  # USD ceiling for one treg.companies.enrich:flash call; free tiers usually answer


def headcount(domain_: str, call, budget) -> int | None:
    """Employee count for one domain through the routed enrich on Flash. None on a miss or an error."""
    budget.add(HEADCOUNT_CAP)
    try:
        data, usd = call("treg.companies.enrich:flash", body={"domain": domain_}, headers={"X-Treg-Route-Max-Cost": HEADCOUNT_CAP})
    except Exception:
        budget.spent -= HEADCOUNT_CAP
        return None
    budget.spent -= HEADCOUNT_CAP - usd
    n = (data.get("output") or {}).get("employees")
    try:
        return int(str(n).replace(",", "").split("-")[0]) if n not in (None, "") else None
    except ValueError:
        return None


def growth_pct(wf: dict, months: int = 6) -> float | None:
    hist = sorted(wf.get("history") or [], key=lambda h: h["date"])
    if len(hist) < months + 1:
        return None  # two months of history is not six months of growth
    now, then = hist[-1], hist[len(hist) - 1 - months]
    a, b = now.get("observedEmployeeCount"), then.get("observedEmployeeCount")
    if not a or not b:
        return None
    return round((a - b) / b * 100, 1)
