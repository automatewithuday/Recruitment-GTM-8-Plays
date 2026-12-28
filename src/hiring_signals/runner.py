"""One loop for every play: targets -> person -> email -> opener -> plays.csv.

Each stage is cached under runs/<slug>-p<N>-<date>/ so a rerun is free. Domains already in
any runs/*/plays.csv or in the suppression file are skipped. A play module gives
find() for discovery and check() for one supplied domain; a play with run() (the
talent map) owns its whole loop.
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

from . import companies, log, spine
from .budget import BudgetExceeded
from .treg import TregError
from .cache import RunDir


RETRY_FLAGS = {"error", "budget"}  # rows the run never finished: not pitched, tried again next run
MISS_FLAGS = {"no_contact", "no_email"}  # rows that found nobody: eligible again after campaign.json retry_after_days
REJECTS = Path("runs/rejects.csv")  # domain, play, date: companies a screen rejected, skipped for reject_days so a run moves on to new ones
_FOLDER_DATE = re.compile(r"-(\d{4}-\d{2}-\d{2})")


def retryable(row: dict) -> bool:
    flags = row.get("flags") or []
    return bool(RETRY_FLAGS & set(flags.split(";") if isinstance(flags, str) else flags))


def _missed(row: dict) -> bool:
    flags = row.get("flags") or []
    return bool(MISS_FLAGS & set(flags.split(";") if isinstance(flags, str) else flags))


def pitched_domains(root: Path = Path("runs"), suppression: str | None = None, retry_after_days: int | None = None,
                    today: date | None = None) -> set[str]:
    """Every domain in a plays.csv or the suppression file, except rows a run never finished (retried) and, with
    `retry_after_days`, misses (`no_contact`, `no_email`) in a run folder older than that: finders improve, and a
    company was never pitched by being skipped. Suppressed domains never expire."""
    seen, today = set(), today or date.today()
    for p in root.glob("*/plays.csv"):
        m = _FOLDER_DATE.search(p.parent.name)
        expired = bool(retry_after_days and m and (today - date.fromisoformat(m.group(1))).days > retry_after_days)
        with p.open() as f:
            seen.update((r.get("domain") or "").strip().lower() for r in csv.DictReader(f) if not retryable(r) and not (expired and _missed(r)))
    if suppression and Path(suppression).exists():
        with Path(suppression).open() as f:
            seen.update((r.get("domain") or "").strip().lower() for r in csv.DictReader(f))
    seen.discard("")
    return seen


def reject(domain: str, play: int, today: date) -> None:
    """Record a company a play's screen rejected (posts found, recruiter on staff, roles closed): one line in runs/rejects.csv."""
    new = not REJECTS.exists()
    REJECTS.parent.mkdir(parents=True, exist_ok=True)
    with REJECTS.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["domain", "play", "date"])
        w.writerow([domain, play, today.isoformat()])


def rejects(play: int, days: int | None, today: date) -> set[str]:
    """Domains this play rejected within `days`; empty when the cache is off or the file is missing."""
    if not days or not REJECTS.exists():
        return set()
    with REJECTS.open() as f:
        return {r["domain"] for r in csv.DictReader(f)
                if str(r.get("play")) == str(play) and (today - date.fromisoformat(r["date"])).days <= days}


def read_companies(path: str) -> list[str]:
    """One domain per line, or a CSV with a domain column."""
    p = Path(path)
    text = p.read_text()
    if "," in text.splitlines()[0] and "domain" in text.splitlines()[0].lower():
        with p.open() as f:
            return [r["domain"].strip().lower() for r in csv.DictReader(f) if r.get("domain")]
    return [ln.strip().lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").rstrip("/")
            for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


CANDIDATE_COLUMNS = ["name", "title", "company", "location", "linkedin_url", "role", "years_in_role", "score", "reason", "agreed"]
TIER_SCORE = {"strong fit": "9", "good fit": "7", "possible fit": "5"}  # recruiter-pipeline tiers on play 7's 1-10 scale, so imports sort with the bench


def read_bench(path: Path, strict: bool = True) -> list[dict]:
    """candidates.csv as the agency saved it, Excel's BOM included. With `strict` (every writer: play 7 and
    import-shortlist rewrite the file) a file whose columns changed (semicolons, a renamed header) stops the run,
    since rewriting it would blank every row. A reader passes strict=False: a damaged file simply yields no agreed rows."""
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        rows = list(r)
        missing = set(CANDIDATE_COLUMNS) - set(r.fieldnames or [])
    if missing and strict:
        raise SystemExit(f"{path}: columns {sorted(missing)} missing; save it as comma-separated CSV with the original headers")
    return rows


def import_shortlist(src: str, role: str, dest: str) -> int:
    """Append a recruiter-pipeline shortlist.csv (tier, full_name, current_title, ...) to a hiring-signals
    candidates.csv, `agreed` left empty. Rows already there (same LinkedIn URL) are kept as they are."""
    out = Path(dest)
    have = read_bench(out)
    urls = {companies.linkedin_key(r.get("linkedin_url")) for r in have}
    added = 0
    with Path(src).open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            url = companies.linkedin_key(r.get("linkedin_url"))
            if not url or url in urls:
                continue
            have.append({"name": r.get("full_name", ""), "title": r.get("current_title", ""), "company": r.get("company", ""),
                         "location": r.get("location", ""), "linkedin_url": r.get("linkedin_url", ""), "role": role,
                         "years_in_role": r.get("stack_years", ""), "score": TIER_SCORE.get((r.get("tier") or "").strip().lower(), "5" if r.get("tier") else ""),
                         "reason": r.get("fit_reasoning", ""), "agreed": ""})
            urls.add(url)
            added += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CANDIDATE_COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(have)
    return added


SKIP_WORDS = {"in", "on", "at", "of", "to", "and", "or", "for", "the", "with", "strong", "production", "solutions", "experience",
              "engineering", "development", "systems", "services", "design", "senior", "staff", "lead"}


def _words(text: str | None) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+#.]+", (text or "").lower()) if len(w) > 1 and w not in SKIP_WORDS}  # "Go", "GRC", "AWS" count


def candidates(cfg: dict, role: str | None, skill: str | None = None) -> list[dict]:
    """Agreed rows in candidates.csv that fit the pitch, best score first. When the play named a skill (play 6)
    the match is that skill's words against the candidate's title and reason; otherwise the role."""
    rows = [r for r in read_bench(Path(cfg.get("candidates_file") or ""), strict=False) if (r.get("agreed") or "").strip().lower() in ("y", "yes", "true", "1")]
    if skill:
        want = _words(skill)  # ponytail: word overlap; a Sonnet pick if it over-matches on common words
        rows = [r for r in rows if want & _words(f"{r.get('title')} {r.get('reason')}")]
    else:
        want = (role or "").lower()
        rows = [r for r in rows if not want or (rr := (r.get("role") or "").lower()) and (rr in want or want in rr)]
    return sorted(rows, key=lambda r: -float(r.get("score") or 0) if str(r.get("score") or "").replace(".", "").isdigit() else 0)


def candidates_ready(cfg: dict, role: str | None, skill: str | None = None) -> int:
    """Count of fitting agreed rows. Zero means the offer line changes. Never claimed otherwise."""
    return len(candidates(cfg, role, skill))


def anonymised(r: dict) -> str:
    """years, current title, one line on why: what the agency shows the manager before naming anyone."""
    y = (r.get("years_in_role") or "").strip()
    return " · ".join(x for x in [f"{y}y" if y else "", _redact(r.get("title"), r), _redact(r.get("reason"), r)] if x)


_LEGAL = re.compile(r"[,.]?\s*\b(inc|llc|ltd|limited|corp|corporation|co|company|gmbh|plc|sa|ag)\b\.?", re.I)


def _redact(text: str | None, r: dict) -> str:
    """The candidate's name and employer never reach a manager before the agency names them. Whole words only
    ("Go" must not eat "Google"), the legal suffix stripped first ("Teleport, Inc." hides "Teleport"), and a name
    under four letters only in its own case ("Ed" is not "led")."""
    out = text or ""
    company = _LEGAL.sub("", r.get("company") or "").strip(" ,.")
    name = (r.get("name") or "").strip()
    for secret in [company, name] + name.split():
        if len(secret) > 1:
            out = re.sub(rf"(?<!\w){re.escape(secret)}(?!\w)", "", out, flags=0 if len(secret) < 4 else re.I)
    return re.sub(r"\s+", " ", out).replace(" at since", " since").replace(" at .", ".").replace(" at ;", ";").strip(" ,;")


def run(play, cfg: dict, budget, call, today: date | None = None, companies: list[str] | None = None) -> list[dict]:
    today = today or date.today()
    if hasattr(play, "run"):
        return play.run(cfg, budget, call, today)
    if hasattr(play, "gate"):
        play.gate(cfg)  # play 8: no agreed candidate, no run, cached targets or not
    # dated: a rerun the same day is free, a new day discovers again (last week's rows stay deduped via pitched_domains)
    run_dir = RunDir(f"{cfg['slug']}-p{cfg['play']}-{today:%Y-%m-%d}" + (f"-{cfg['list_name']}" if cfg.get("list_name") else ""))
    seen = pitched_domains(suppression=cfg.get("suppression_file"), retry_after_days=cfg.get("retry_after_days"), today=today)
    targets = run_dir.read("targets")
    if targets is None:
        if companies:
            targets = []
            skipped = [d for d in companies if d in seen]
            if skipped:
                print(f"skipped {len(skipped)} already pitched or suppressed: {', '.join(skipped[:5])}{'...' if len(skipped) > 5 else ''}")
            for d in companies:
                if d in seen:
                    continue
                try:
                    t = play.check(d, cfg, call, budget, today)
                except TregError as e:  # one bad domain does not lose the list
                    log.event("discovery_error", domain=d, error=str(e)[:300])
                    print(f"{d}: {str(e)[:160]}", file=sys.stderr)
                    budget.mark("error")
                    continue
                except BudgetExceeded:
                    budget.mark("budget")
                    break  # the domains checked so far are pitched with what is left
                if t:
                    targets.append(t)
                if len(targets) >= cfg["max_companies"]:
                    break
        else:
            targets = [t for t in play.find({**cfg, "skip": seen}, call, budget, today) if t["domain"] not in seen][: cfg["max_companies"]]
        if budget.incomplete:  # a skipped company or a budget stop: pitch what was found, cache nothing, so a rerun discovers again
            print(f"discovery incomplete ({budget.incomplete}): {len(targets)} target(s) kept, not cached; a rerun discovers again", file=sys.stderr)
            log.event("discovery_incomplete", reason=budget.incomplete, targets=len(targets))
        else:
            run_dir.write("targets", targets)
    rows = [r for r in run_dir.read("rows") or [] if not retryable(r)]  # error and budget rows run again
    done = {r["domain"] for r in rows}
    for t in targets:
        if t["domain"] in done:
            continue
        row = {"play": cfg["play"], "flags": [], **t}
        try:
            if not row.get("contact_name"):
                ladder = list(t.get("contact_titles") or cfg["contact_titles"])
                fb = getattr(play, "FALLBACK", True)  # True: the general ladder; "executives": CEO/Founder only (play 8); False: nobody (plays 3 and 5)
                if fb:
                    extra = cfg.get("executive_titles", []) if fb == "executives" else cfg["contact_titles"] + cfg.get("executive_titles", [])
                    ladder += [x for x in extra if x not in ladder]
                who = spine.person(t["domain"], ladder, call, budget, company=t.get("company"), exclude_name=t.get("left_name"))
                if who:
                    row.update(who)
                else:
                    row["flags"].append("no_contact")
            if row.get("contact_name"):
                row.update(spine.email(t["domain"], row, call, budget))
                if not row.get("email"):
                    row["flags"].append("no_email")
                elif row.get("email_verified") != "valid":  # catch_all, unknown, provider, blank: read before use
                    row["flags"].append(row.get("email_verified") or "unverified")
                elif cfg.get("phones_on_best") and row.get("email_verified") == "valid":
                    try:
                        row.update(spine.phone(t["domain"], row, call, budget))
                    except TregError as e:  # the row is complete without a phone: never retried, never re-pitched
                        row["flags"].append("phone_error")
                        log.event("row_error", domain=t["domain"], error=str(e)[:300])
        except TregError as e:
            row["flags"].append("error")
            print(f"{t['domain']}: {str(e)[:160]}", file=sys.stderr)
            log.event("row_error", domain=t["domain"], error=str(e)[:300])
        except BudgetExceeded as e:
            e.rows = rows  # the caller prints what was finished before the cap
            row["flags"].append("budget")
            log.event("budget", domain=t["domain"], spent=round(budget.spent, 4), error=str(e))
            rows.append(_finish(row, cfg))
            run_dir.write("rows", rows)
            spine.write_csv(run_dir.path / "plays.csv", rows)
            raise
        rows.append(_finish(row, cfg))
        run_dir.write("rows", rows)
    spine.write_csv(run_dir.path / "plays.csv", rows)
    return rows


def _finish(row: dict, cfg: dict) -> dict:
    fit = candidates(cfg, row.get("role") or cfg.get("talent_role"), row.get("skill"))  # a blank role must not match every agreed row
    row["candidates_ready"] = len(fit)
    row["candidates"] = " | ".join(anonymised(r) for r in fit[:3])
    row["candidate"] = anonymised(fit[0]) if fit else ""  # the top agreed fit, for an opener that names one person (play 8)
    if fit and "{candidate}" in cfg.get("opener", ""):  # for the owner's eyes: printed by the run, not a CSV column, never in the opener
        row["candidate_who"] = f"{fit[0].get('name')}, {fit[0].get('company')}, {fit[0].get('linkedin_url')}"
    row["opener"] = spine.opener(row, cfg)
    row["flags"] = ";".join(row["flags"])
    return row
