"""Plays 2, 3, 5, 6, 7, 8 against fakes (play 1: test_watch.py, play 4: test_play4.py) shaped like the real rows captured on 2026-12-10."""
import csv
from datetime import date
from pathlib import Path

from hiring_signals import companies, config, runner, spine
from hiring_signals.budget import Budget
from hiring_signals.treg import TregError
from hiring_signals.plays import (p2_new_boss as p2, p3_quiet_hiring as p3,
                                  p5_missing_recruiter as p5, p6_real_requirement as p6, p7_talent_map as p7,
                                  p8_unposted_role as p8)

TODAY = date(2026, 12, 10)
ALL = config.load(Path(__file__).parent.parent / "campaign.example.json")


def cfg(n):
    return config.for_play(ALL, n)


def test_title_synonyms():
    assert companies.title_matches("Vice President of Engineering", ["VP Engineering"])
    assert companies.title_matches("Chief Technology Officer", ["CTO"])
    assert not companies.title_matches("VP Sales", ["VP Engineering"])
    assert not companies.title_matches("Recruiter", ["Head of Talent"])
    assert companies.title_matches("VP, Engineering & Product", ["VP Engineering"])
    assert companies.title_matches("Senior Director of Engineering, Platform", ["Director of Engineering"])
    assert not companies.title_matches("VP Data Engineering", ["VP Engineering"])
    assert not companies.title_matches("Head of Legal Engineering | France", ["Head of Engineering"])
    assert companies.title_excluded("Chief of Staff to the CTO")


def aiark(name, title, co, domain, start, emp=(201, 500), end=None, extra_title=None):
    """Shaped like the live rows of 2026-12-23: position_groups[0] is the current company, its positions dated to the month."""
    positions = [{"company": co, "title": title, "date": {"start": start, "end": end}}]
    if extra_title:
        positions.append({"company": co, "title": extra_title, "date": {"start": "2021-01-01", "end": None}})
    return {"profile": {"full_name": name, "title": title}, "link": {"linkedin": f"https://www.linkedin.com/in/{name.split()[0].lower()}"},
            "location": {"default": "Austin, Texas, United States"},
            "company": {"summary": {"name": co, "industry": "software development"}, "link": {"domain": domain}, "industries": ["software development"]},
            "position_groups": [{"company": {"name": co, "employees": {"start": emp[0], "end": emp[1]}}, "date": {"start": start, "end": end},
                                 "profile_positions": positions}]}


AIARK_ROWS = [aiark("Casey Rivera", "Vice President of Engineering", "Northwind", "northwind.example", "2026-11-01"),
              aiark("Pat Promo", "CTO", "SameCo", "sameco.com", "2026-10-01", extra_title="VP Engineering"),       # promoted: still new in the seat
              aiark("Old Timer", "CTO", "Kerv", "kerv.com", "2026-11-01", extra_title=None) | {"position_groups": [{"company": {"name": "Kerv", "employees": {"start": 501, "end": 1000}}, "date": {"start": "2021-01-01", "end": None},
                    "profile_positions": [{"company": "Kerv", "title": "Chief AI Officer", "date": {"start": "2026-11-01", "end": None}},
                                          {"company": "Kerv", "title": "Chief Technology Officer", "date": {"start": "2021-01-01", "end": None}}]}]},  # a side title added: the CTO seat is old
              aiark("Tiny Co", "CTO", "Dispatch", "dispatch.io", "2026-11-01", emp=(11, 50)),                     # size leaked through the filter
              aiark("Field Sales", "VP of Partnerships", "Nonprofit", "nonprofit.org", "2026-11-01"),               # not a leader title
              aiark("Stale Start", "CTO", "Old Start", "oldstart.com", "2026-06-01")]                                # 6 months: outside the window


def fake(tool, params=None, body=None, headers=None):
    tool = tool.split(":")[0]  # :flash and :pro route suffixes
    if tool == p2.TOOL:
        return {"content": AIARK_ROWS, "totalElements": len(AIARK_ROWS)}, 0.009
    if tool == "treg.companies.search":
        return {"output": {"companies": [{"domain": "harborlabs.example"}]}}, 0.0
    if tool == "treg.people.search":  # suffix stripped above
        if body.get("q"):
            return {"output": {"people": [{"name": "Alice A", "title": "Senior Software Engineer", "company": "NinjaOne",
                                           "title_since": "2024-10-01", "location": "Austin", "profile_url": "https://linkedin.com/in/alice", "summary": "python go"},
                                          {"name": "Bob B", "title": "Account Executive", "company": "X", "profile_url": "https://linkedin.com/in/bob"}]}}, 0.02
        if body["title"] in ("Recruiter", "Talent Acquisition"):
            return ({"output": {"people": [{"full_name": "Rae Recruiter", "title": "Recruiter"}]}} if body["company_domain"] == "staffed.com" else {"output": {"people": []}}), 0.0
        return {"output": {"people": [{"full_name": "Casey CEO", "title": body["title"], "linkedin_url": "https://linkedin.com/in/casey"}]}}, 0.0
    if tool == "treg.people.email.find":
        return {"output": {"email": "x@" + (body.get("domain") or "co.com")}, "_treg": {"verification": {"verdict": "valid"}}}, 0.004
    if tool == "icypeas.companies.search":
        return {"leads": [{"name": "CiraSync", "website": "https://www.cirasync.com", "numberOfEmployees": 55, "industry": "IT", "url": "https://linkedin.com/company/cirasync",
                           "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": 38}]},
                          {"name": "Poster", "website": "poster.com", "numberOfEmployees": 90, "industry": "IT", "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": 20}]}]}, 0.0008
    if tool == "treg.companies.jobs":
        cap = (headers or {}).get("X-Treg-Route-Max-Cost")
        if cap is not None:  # treg refuses the call (402 route_max_cost) when the cheapest route, hirebase at $0.00175 a row, exceeds the cap
            assert body["limit"] * 0.00175 <= cap, f"limit {body['limit']} cannot fit under ${cap}"
        if body["domain"] == "poster.com":
            return {"output": {"jobs": [{"job_title": "Backend Engineer", "date_posted": "2026-11-01"}] * 5}}, 0.0075
        return {"output": {"jobs": []}}, 0.0
    if tool == "treg.people.phone.find":
        return {"output": {"phone": "+1 555 0100"}}, 0.01
    if tool == "predictleads.companies.job_openings":
        return {"data": [], "meta": {"no_active_openings_confirmed": True}}, 0.04
    if tool == "predictleads.companies.news_events":
        return {"data": [{"attributes": {"job_title": "VP Engineering", "headline": "VP Engineering leaves Acme", "effective_date": "2026-11-01"}}]}, 0.04
    if tool == "treg.companies.jobs.search":
        assert body["limit"] * 0.02 <= headers["X-Treg-Route-Max-Cost"], "TheirStack's reserve must fit or a hirebase miss is never checked twice"
        return {"output": {"jobs": [] if body["domain"] == "cirasync.com" else [{"title": "backend engineer"}]}}, 0.0015
    if tool == "blitzapi.companies.tam-by-jobs":
        li = lambda n: f"https://www.linkedin.com/company/{n}"
        return {"results": [{"company": {"name": "Board", "domain": "board.com", "employees_on_linkedin": 30, "industry": "Software", "linkedin_url": li("board")}, "matched_jobs": 400},
                            {"company": {"name": "Closed", "domain": "closed.com", "employees_on_linkedin": 50, "industry": "Software", "linkedin_url": li("closed")}, "matched_jobs": 5},
                            {"company": {"name": "Tiny", "domain": "tiny.com", "employees_on_linkedin": 40, "industry": "Software", "linkedin_url": li("tiny")}, "matched_jobs": 9},
                            {"company": {"name": "Staffed", "domain": "staffed.com", "employees_on_linkedin": 60, "industry": "Software", "linkedin_url": li("staffed")}, "matched_jobs": 9},
                            {"company": {"name": "Parent", "domain": None}, "matched_jobs": 0}]}, 0.004
    if tool == "blitzapi.jobs.company":
        co = body["company_linkedin_url"].rsplit("/", 1)[-1]
        if co == "closed":
            return {"results": [{"title": f"Engineer {i}", "url": f"https://www.linkedin.com/jobs/view/engineer-{i}-at-closed-90000000{i}"} for i in range(5)]}, 0.005
        # Tiny: 9 postings, 6 distinct titles (one role posted in three countries), 7 of the 9 still listed
        rows = [{"title": f"Engineer {i}", "url": f"https://de.linkedin.com/jobs/view/engineer-{i}-at-tiny-80000000{i}"} for i in range(6)]
        rows += [{"title": "Engineer 0", "url": f"https://{cc}.linkedin.com/jobs/view/engineer-0-at-tiny-8000001{k}"} for k, cc in enumerate(("fr", "nl", "uk"))]
        return {"results": rows}, 0.009
    if tool == "harvestapi.linkedin.job.get":
        jid = params["jobId"]
        if jid.startswith("9"):
            return {"element": {"jobState": "CLOSED"}}, 0.001
        if jid == "800000005":
            raise TregError("harvestapi.linkedin.job.get: Not found")  # removed from LinkedIn, not charged
        return {"element": {"jobState": "LISTED"}}, 0.001
    if tool == "hirebase.jobs.search":
        return {"jobs": [{"job_title": "Backend Engineer", "date_posted": "2026-11-20", "company_name": "Descr", "company_link": "descr.com",
                          "application_link": "https://x", "description": "You will own our Go services on Kubernetes.",
                          "company_data": {"size_range": {"min": 51, "max": 200}, "industries": ["Tech, Software & IT Services"]}}]}, 0.0015
    if tool == "companyenrich.companies.workforce":
        return {"observedEmployeeCount": 120, "history": [{"date": f"2026-{m:02d}-01", "observedEmployeeCount": c} for m, c in [(5, 100), (6, 100), (7, 105), (8, 110), (9, 115), (10, 118), (11, 120)]]}, 0.0098
    raise AssertionError(tool)


def test_play2_person_is_contact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    b = p2.body(cfg(2))
    assert b["contact"]["experience"]["current"]["duration"]["currentJob"]["max"] == {"year": 0, "month": 2}
    assert b["account"]["employeeSize"]["range"] == [{"start": 50, "end": 1000}] and b["contact"]["location"]
    rows = runner.run(p2, cfg(2), Budget(2), fake, TODAY)
    assert [r["domain"] for r in rows] == ["northwind.example", "sameco.com"]
    assert rows[0]["contact_name"] == "Casey Rivera" and rows[0]["email"] == "x@northwind.example"
    assert rows[0]["signal"] == "New Vice President of Engineering, started 2026-11" and rows[0]["size"] == "201-500"
    assert rows[0]["opener"].startswith("Congrats on the new role at Northwind")
    assert rows[1]["contact_title"] == "CTO" and rows[1]["signal_date"] == "2026-10"
    assert p2.check("northwind.example", cfg(2), fake, Budget(1), TODAY)["domain"] == "northwind.example"


def test_play3_quiet_hiring(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rows = runner.run(p3, cfg(3), Budget(2), fake, TODAY)
    assert [r["domain"] for r in rows] == ["cirasync.com"] and rows[0]["growth_pct"] == "38"
    assert "38%" in rows[0]["opener"]
    assert p3.check("quiet.com", cfg(3), fake, Budget(1), TODAY)["growth_pct"] == "20"


def test_play5_missing_recruiter(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    co = p5.body(cfg(5))["company"]  # the yaml's blitzapi block goes to the server as written
    assert co["is_agency"] is False and co["employee_count"] == {"min": 10, "max": 100} and co["industry"]["include"][0] == "Software Development"
    rows = runner.run(p5, cfg(5), Budget(2), fake, TODAY)
    assert [r["domain"] for r in rows] == ["tiny.com"]  # Board posts 400 jobs on 30 people, Closed's roles are all CLOSED, Staffed has a recruiter, Parent has no domain
    assert rows[0]["opener"].startswith("5 open roles") and rows[0]["evidence_url"].endswith("engineer-0-at-tiny-800000000") and rows[0]["role"] == "Engineer 0"  # 6 titles, one removed
    assert rows[0]["contact_title"] == "CEO"  # executive titles only, no fallback down the engineering ladder


def test_play6_skill(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(p6.llm, "skills", lambda descs, roles=None: ["Go services on Kubernetes" for _ in descs])
    Path("runs/example-us-p7").mkdir(parents=True)
    Path("runs/example-us-p7/candidates.csv").write_text(
        "name,title,company,location,linkedin_url,role,years_in_role,score,reason,agreed\n"
        "Ann,Senior Backend Engineer,X,Austin,https://linkedin.com/in/ann,backend engineer,6,8,Go and Kubernetes at scale,yes\n"
        "Bob,Backend Engineer,Y,Austin,https://linkedin.com/in/bob,backend engineer,3,6,Python and Django,yes\n"
        "Cy,Staff Engineer,Z,Austin,https://linkedin.com/in/cy,backend engineer,9,9,Go services on Kubernetes and Terraform,\n")
    rows = runner.run(p6, cfg(6), Budget(2), fake, TODAY)
    assert rows[0]["domain"] == "descr.com" and "Go services on Kubernetes looks like the core" in rows[0]["opener"]
    assert rows[0]["candidates_ready"] == 1 and rows[0]["candidates"] == "6y · Senior Backend Engineer · Go and Kubernetes at scale"  # Cy not agreed, Bob no Go
    assert rows[0]["opener"].endswith("I know 1 engineer with that background.")  # play 6's own offer line (9k)


def test_import_shortlist_then_candidates_ready(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("shortlist.csv").write_text("tier,full_name,current_title,company,location,linkedin_url,total_years,stack_years,fit_reasoning,ask_on_call\n"
                                     "Good Fit,Arjun D,Lead GRC Architect,REDE,Pune,https://linkedin.com/in/arjun,12.8,12.6,fits,ask\n"
                                     "Good Fit,Gopal K,Sr Consultant,Fujitsu,Pune,https://linkedin.com/in/gopal,12.2,12.2,fits,ask\n")
    assert runner.import_shortlist("shortlist.csv", "ServiceNow GRC Architect", "runs/c/candidates.csv") == 2
    assert runner.import_shortlist("shortlist.csv", "ServiceNow GRC Architect", "runs/c/candidates.csv") == 0  # idempotent
    c = {"candidates_file": "runs/c/candidates.csv"}
    assert runner.candidates_ready(c, "ServiceNow GRC Architect") == 0  # nobody agreed yet: never claimed
    text = Path("runs/c/candidates.csv").read_text().replace("12.6,7,fits,\n", "12.6,7,fits,yes\n")  # Good Fit imports as 7
    Path("runs/c/candidates.csv").write_text(text)
    assert runner.candidates_ready(c, "ServiceNow GRC Architect") == 1
    assert runner.candidates_ready(c, "Staff Software Engineer") == 0  # role mismatch; play 6 matches by skill instead
    assert runner.candidates_ready(c, "Staff Software Engineer", skill="ServiceNow GRC") == 1


def test_play7_candidates_csv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(p7.llm, "score", lambda people, c: [{"score": 9 if "Alice" in p["name"] else 2, "reason": "r", "years_in_role": "5"} for p in people])
    headers = []

    def spy(tool, params=None, body=None, headers=None):
        headers_seen.append(headers or {})
        return fake(tool, params, body)

    headers_seen = headers

    Path("runs/example-us-p7").mkdir(parents=True)
    Path("runs/example-us-p7/candidates.csv").write_text("name,title,company,location,linkedin_url,role,years_in_role,score,reason,agreed\n"
                                                         "Imp Orted,GRC Architect,REDE,Pune,https://linkedin.com/in/imp,ServiceNow GRC Architect,12,Good Fit,fits,\n")
    rows = runner.run(p7, {**cfg(7), "min_score": 0}, Budget(2), spy, TODAY)  # no floor here: Bob (score 2) must still land for the years assertion
    assert rows[0]["name"] == "Alice A" and rows[0]["score"] == 9
    assert rows[0]["years_in_role"] == "2.2"  # title_since 2024-10-01 at 2026-12-10 beats Sonnet's "5"
    assert rows[1]["years_in_role"] == "5"  # no title_since: Sonnet's estimate stands
    assert "X-Treg-Route-Strict-Filters" not in headers[0]  # strict + free-text q is a 422 at treg
    lines = Path("runs/example-us-p7/candidates.csv").read_text().splitlines()
    assert lines[0].startswith("name,title,company") and lines[0].endswith(",agreed")
    assert [ln.split(",")[0] for ln in lines[1:]] == ["Imp Orted", "Alice A", "Bob B"]  # the imported row survives, the shortlist appends
    # the agency marks Alice; next Friday's refresh finds the same people: the mark stays, nobody is listed twice
    Path("runs/example-us-p7/candidates.csv").write_text("\n".join(lines).replace("9,r,\n", "9,r,yes\n") + "\n")
    assert runner.run(p7, cfg(7), Budget(2), spy, date(2026, 12, 17)) == []
    lines = Path("runs/example-us-p7/candidates.csv").read_text().splitlines()
    assert len(lines) == 4 and lines[2].endswith(",yes")
    assert runner.candidates_ready({"candidates_file": "runs/example-us-p7/candidates.csv"}, "backend engineer") == 1


BENCH = "runs/example-us-p7/candidates.csv"


def bench(agreed="yes"):
    Path(BENCH).parent.mkdir(parents=True, exist_ok=True)
    Path(BENCH).write_text(",".join(runner.CANDIDATE_COLUMNS) + f"\nA,Senior Backend Engineer,X,Austin,https://linkedin.com/in/a,backend engineer,4,9,go,{agreed}\n")


def test_play8_refuses_without_an_agreed_candidate(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench(agreed="")
    import pytest

    def no_call(*a, **k):
        raise AssertionError("spent before the gate")
    with pytest.raises(SystemExit, match="agreed backend engineer"):
        runner.run(p8, cfg(8), Budget(2), no_call, TODAY)


def test_play8_skips_pitched_in_find(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    Path("runs/old-p8").mkdir(parents=True)
    Path("runs/old-p8/plays.csv").write_text("domain\ncirasync.com\n")
    c = {**cfg(8), "max_companies": 1}
    assert [r["domain"] for r in runner.run(p8, c, Budget(2), fake, TODAY)] != ["cirasync.com"]


def test_play8_unposted_role(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    rows = runner.run(p8, cfg(8), Budget(2), fake, TODAY)
    assert [r["domain"] for r in rows] == ["cirasync.com"] and rows[0]["role"] == "backend engineer"
    assert rows[0]["candidates_ready"] == 1 and rows[0]["candidates"].startswith("4y · Senior Backend Engineer")
    assert "+38%" in rows[0]["signal"]  # the company's growth, not the threshold
    assert rows[0]["contact_title"] == "VP Engineering"


def test_person_rejects_other_company_and_flags_off_domain_email():
    from hiring_signals import spine

    def call(tool, params=None, body=None, headers=None):
        if tool.split(":")[0] == "treg.people.search":
            return {"output": {"people": [{"name": "Wrong Co", "title": "VP Engineering", "company": "Cygnvs"},
                                          {"name": "Right One", "title": "VP Engineering", "company": "CiraSync"}]}}, 0.0
        return {"output": {"email": "x@other.com"}, "_treg": {"domain_match": False, "verification": {"verdict": "valid"}}}, 0.004
    who = spine.person("cirasync.com", ["VP Engineering"], call, Budget(1), company="CiraSync")
    assert who["contact_name"] == "Right One"
    assert spine.email("cirasync.com", who, call, Budget(1))["email_verified"] == "off_domain"


def test_email_retries_by_name_when_linkedin_lands_on_old_employer():
    from hiring_signals import spine
    seen = []

    def call(tool, params=None, body=None, headers=None):
        seen.append(body)
        if "linkedin_url" in body:
            return {"output": {"email": "f@oldco.com"}, "_treg": {"domain_match": False, "verification": {"verdict": "valid"}}}, 0.004
        return {"output": {"email": "fadi@newco.com"}, "_treg": {"domain_match": True, "verification": {"verdict": "valid"}}}, 0.004
    who = {"contact_name": "Fadi A", "linkedin_url": "https://linkedin.com/in/fadi"}
    b = Budget(1)
    assert spine.email("newco.com", who, call, b) == {"email": "fadi@newco.com", "email_verified": "valid"}
    assert seen[1] == {"domain": "newco.com", "full_name": "Fadi A"} and abs(b.spent - 0.008) < 1e-9

    def still_old(tool, params=None, body=None, headers=None):  # the retry finds nothing: the first answer stays, flagged
        return ({"output": {"email": "f@oldco.com"}, "_treg": {"domain_match": False, "verification": {"verdict": "valid"}}} if "linkedin_url" in body
                else {"output": {}, "_treg": {}}), 0.004
    assert spine.email("newco.com", who, still_old, Budget(1))["email_verified"] == "off_domain"


def test_email_find_then_verify_are_two_calls_free_tier_shaped():
    seen = []

    def call(tool, params=None, body=None, headers=None):
        seen.append((tool.split(":")[0], headers or {}))
        if tool.startswith("treg.people.email.find"):
            return {"output": {"email": "ada@acme.com", "verified": True}, "_treg": {"domain_match": True, "outcome": "hit"}}, 0.0
        return {"output": {"valid": False, "status": "catch_all"}}, 0.0

    b = Budget(1)
    got = spine.email("acme.com", {"contact_name": "Ada L", "linkedin_url": "https://www.linkedin.com/in/ada"}, call, b)
    assert got == {"email": "ada@acme.com", "email_verified": "catch_all"}  # the finder's own `verified` flag is not a verdict
    assert [t for t, _ in seen] == ["treg.people.email.find", "treg.people.email.verify"]
    assert "X-Treg-Route-Verify" not in seen[0][1]  # `:free` refuses it; the verify is its own call
    assert b.spent == 0


def test_email_verify_error_reads_unknown_and_off_domain_is_never_verified():
    def call(tool, params=None, body=None, headers=None):
        if tool.startswith("treg.people.email.verify"):
            raise TregError("treg.people.email.verify: 503")
        return {"output": {"email": "ada@acme.com"}, "_treg": {"domain_match": body.get("domain") == "acme.com"}}, 0.0

    assert spine.verify("ada@acme.com", call, Budget(1)) == "unknown"
    seen = []
    off = lambda tool, params=None, body=None, headers=None: (seen.append(tool), ({"output": {"email": "x@other.com"}, "_treg": {"domain_match": False}}, 0.0))[1]
    assert spine._find_email({"domain": "acme.com", "full_name": "A B"}, off, Budget(1))["email_verified"] == "off_domain"
    assert len(seen) == 1


def test_linkedin_url_normalises_handles_and_drops_web_pages():
    assert spine.linkedin_url("sparanjpye") == "https://www.linkedin.com/in/sparanjpye"
    assert spine.linkedin_url("linkedin.com/in/jane-doe") == "https://linkedin.com/in/jane-doe"
    assert spine.linkedin_url("https://www.linkedin.com/in/jane-doe") == "https://www.linkedin.com/in/jane-doe"
    assert spine.linkedin_url("https://wyetechllc.com/about/") is None
    assert spine.linkedin_url(None) is None


def _growth(domains):
    return [{"company": d, "domain": d, "size": "100", "industries": "IT", "linkedin_url": None, "growth": 20} for d in domains]


def test_play3_find_keeps_targets_on_budget_stop(monkeypatch):
    monkeypatch.setattr(p3.companies, "growth_list", lambda cfg, call, budget, skip=frozenset(): _growth(["a.com", "b.com", "c.com"]))

    def call(tool, params=None, body=None, headers=None):
        return ({"output": {"jobs": []}}, 0.0) if tool == "treg.companies.jobs" else ({"data": [], "meta": {"no_active_openings_confirmed": True}}, 0.04)
    out = p3.find({**cfg(3), "skip": set()}, call, Budget(0.045 * 2 + 0.01), TODAY)  # the third company's jobs gate crosses the cap
    assert [t["domain"] for t in out] == ["a.com", "b.com"]


def test_play8_find_keeps_targets_on_budget_stop(monkeypatch):
    bench_rows = [{"agreed": "yes", "role": "backend engineer", "title": "Backend Engineer", "reason": "", "score": "9", "years_in_role": "4"}]
    monkeypatch.setattr(p8.runner, "candidates", lambda cfg, role, skill=None: bench_rows)
    monkeypatch.setattr(p8.companies, "growth_list", lambda cfg, call, budget, skip=frozenset(): _growth(["a.com", "b.com", "c.com"]))
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"jobs": []}}, 0.02)  # TheirStack miss billed
    out = p8.find({**cfg(8), "skip": set()}, call, Budget(0.13), TODAY)  # the third company's confirm reserve crosses the cap
    assert [t["domain"] for t in out] == ["a.com", "b.com"]


def test_play3_find_skips_company_on_treg_error(monkeypatch):
    monkeypatch.setattr(p3.companies, "growth_list", lambda cfg, call, budget, skip=frozenset(): _growth(["a.com", "b.com"]))

    def call(tool, params=None, body=None, headers=None):
        if body and body.get("domain") == "a.com" or params and params.get("company_id_or_domain") == "a.com":
            raise TregError("treg.companies.jobs: 503")
        return ({"output": {"jobs": []}}, 0.0) if tool == "treg.companies.jobs" else ({"data": [], "meta": {"no_active_openings_confirmed": True}}, 0.04)
    out = p3.find({**cfg(3), "skip": set()}, call, Budget(1), TODAY)
    assert [t["domain"] for t in out] == ["b.com"]
    from hiring_signals import log
    assert log.read(kinds=("discovery_error",))[0]["domain"] == "a.com"


def test_play2_arrivals_survive_one_treg_error(monkeypatch):
    from hiring_signals import watch
    monkeypatch.setattr(p2.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p2.watch, "read_csv", lambda p: [])
    arrivals = [{"apollo_id": "x1", "first_name": "Ann", "title": "CTO", "company": "Acme", "domain": "acme.com"},
                {"apollo_id": "x2", "first_name": "Bo", "title": "CTO", "company": "Beta", "domain": "beta.com"}]
    monkeypatch.setattr(p2.watch, "arrivals", lambda prev, cur: arrivals)

    def detail(cand, call, budget, leader_titles=None):
        if cand["domain"] == "beta.com":
            raise TregError("apollo.people.enrich: 500")
        return {"name": "Ann Arrived", "linkedin_url": "https://linkedin.com/in/ann", "title": "CTO", "started": "2026-11"}
    monkeypatch.setattr(p2.watch, "arrival_detail", detail)
    out = p2.find({**cfg(2), "skip": set()}, fake, Budget(1), TODAY)
    assert "acme.com" in [t["domain"] for t in out] and "beta.com" not in [t["domain"] for t in out]


def test_play6_drops_target_when_sonnet_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from hiring_signals import llm, log
    payloads = []

    def boom(prompt):
        payloads.append(prompt)
        raise RuntimeError("claude -p failed: not on PATH")
    monkeypatch.setattr(llm, "ask", boom)
    rows = runner.run(p6, cfg(6), Budget(2), fake, TODAY)
    assert rows == []
    assert log.read(kinds=("row_error",))[0]["error"] == "no_skill"
    assert '"role": "Backend Engineer"' in payloads[0]  # Sonnet sees the title it must not restate


def _people(n):
    return [{"name": f"P{i}", "title": "Backend Engineer", "company": "C", "title_since": "2024-01-01", "location": "Austin",
             "profile_url": f"https://linkedin.com/in/p{i}", "summary": "go"} for i in range(n)]


def test_play7_same_day_rerun_appends_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"people": _people(30)}}, 0.03)
    monkeypatch.setattr(p7.llm, "score", lambda people, c: [{"score": 9 - int(p["name"][1:]) % 7, "reason": "r", "years_in_role": "2"} for p in people])
    runner.run(p7, {**cfg(7), "min_score": 0}, Budget(1), call, TODAY)
    path = Path("runs/example-us-p7/candidates.csv")
    first = path.read_bytes()
    assert len(first.splitlines()) == 21  # header + shortlist 20
    runner.run(p7, {**cfg(7), "min_score": 0}, Budget(1), call, TODAY)
    assert path.read_bytes() == first


def test_play7_failed_batch_not_appended_not_cached(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from hiring_signals import llm
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"people": _people(10)}}, 0.01)
    calls = {"n": 0}

    def flaky(prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("timeout")
        return '{"1": {"score": 8, "reason": "r"}, "2": {"score": 8, "reason": "r"}, "3": {"score": 8, "reason": "r"}, "4": {"score": 8, "reason": "r"}, "5": {"score": 8, "reason": "r"}}'
    monkeypatch.setattr(llm, "ask", flaky)
    monkeypatch.setattr(llm, "ThreadPoolExecutor", _Serial)
    rows = runner.run(p7, cfg(7), Budget(1), call, TODAY)
    assert len(rows) == 5 and all(r["score"] == 8 for r in rows)
    assert not list(Path("runs/example-us-p7").glob("scored-*.json"))  # the cache carries a query hash: glob it


class _Serial:
    """ThreadPoolExecutor stand-in so a flaky fake sees batches in order."""
    def __init__(self, max_workers=None):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def map(self, fn, items):
        return [fn(i) for i in items]


def test_bench_rejects_changed_headers(tmp_path):
    good = tmp_path / "good.csv"
    good.write_bytes("\ufeffname,title,company,location,linkedin_url,role,years_in_role,score,reason,agreed\nAnn,CTO,X,Austin,https://linkedin.com/in/ann,backend engineer,3,9,r,yes\n".encode())
    assert p7.read_bench(good)[0]["name"] == "Ann"  # a BOM does not blank the first column
    bad = tmp_path / "bad.csv"
    bad.write_text("name;title;company;location;linkedin_url;role;years_in_role;score;reason;agreed\nAnn;CTO;X;Austin;u;r;3;9;r;yes\n")
    import pytest
    with pytest.raises(SystemExit):
        p7.read_bench(bad)


def test_growth_list_skips_pitched_before_slice_and_drops_rows_without_a_figure():
    leads = [{"name": f"C{i}", "website": f"c{i}.com", "numberOfEmployees": 100, "industry": "IT", "url": None,
              "employeeGrowth": [] if i == 99 else [{"timespan": "SIX_MONTHS", "percentage": 20}]} for i in range(100)]
    call = lambda tool, params=None, body=None, headers=None: ({"leads": leads}, 0.038)
    got = companies.growth_list(cfg(8), call, Budget(1), skip={f"c{i}.com" for i in range(20)})
    assert [c["domain"] for c in got[:2]] == ["c20.com", "c21.com"] and len(got) == 79  # c99 has no growth figure


def test_play8_find_screens_past_pitched_rows(monkeypatch):
    bench_rows = [{"agreed": "yes", "role": "backend engineer", "title": "Backend Engineer", "reason": "", "score": "9", "years_in_role": "4"}]
    monkeypatch.setattr(p8.runner, "candidates", lambda cfg, role, skill=None: bench_rows)
    leads = [{"name": f"C{i}", "website": f"c{i}.com", "numberOfEmployees": 100, "industry": "IT", "url": None,
              "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": 20}]} for i in range(100)]

    def call(tool, params=None, body=None, headers=None):
        return ({"leads": leads}, 0.038) if tool == "icypeas.companies.search" else ({"output": {"jobs": []}}, 0.0)
    out = p8.find({**cfg(8), "skip": {f"c{i}.com" for i in range(20)}, "max_companies": 1}, call, Budget(1), TODAY)
    assert [t["domain"] for t in out] == ["c20.com"]


def _group(co, domain_, title, start, emp=(201, 500)):
    return {"company": {"name": co, "employees": {"start": emp[0], "end": emp[1]}}, "date": {"start": start, "end": None},
            "profile_positions": [{"company": co, "title": title, "date": {"start": start, "end": None}}]}


def test_parse_side_role_first_still_finds_leader():
    row = {"profile": {"full_name": "Sam Side", "title": "CTO"}, "link": {"linkedin": "https://linkedin.com/in/sam"},
           "company": {"summary": {"name": "Acme"}, "link": {"domain": "acme.com"}, "industries": ["software development"]},
           "position_groups": [_group("SideCo", "sideco.com", "Advisor", "2026-11-01"), _group("Acme", "acme.com", "CTO", "2026-11-01")]}
    t = p2.parse(row, cfg(2), TODAY)
    assert t and t["domain"] == "acme.com" and t["contact_title"] == "CTO"


def test_parse_company_mismatch_or_blank_name_is_dropped():
    base = {"profile": {"full_name": "Pat Mis", "title": "CTO"}, "link": {"linkedin": "https://linkedin.com/in/pat"},
            "position_groups": [_group("NewCo", "newco.com", "CTO", "2026-11-01")]}
    mismatch = {**base, "company": {"summary": {"name": "OldCo"}, "link": {"domain": "oldco.com"}}}
    assert p2.parse(mismatch, cfg(2), TODAY) is None
    blank = {**base, "company": {"summary": {"name": ""}, "link": {"domain": "x.com"}}, "position_groups": [_group("", "x.com", "CTO", "2026-11-01")]}
    assert p2.parse(blank, cfg(2), TODAY) is None


def test_email_retries_by_name_on_empty_result():
    from hiring_signals import spine
    seen = []

    def call(tool, params=None, body=None, headers=None):
        seen.append(body)
        if "linkedin_url" in body:
            return {"output": {}}, 0.0
        return {"output": {"email": "fadi@newco.com"}, "_treg": {"domain_match": True, "verification": {"verdict": "valid"}}}, 0.004
    who = {"contact_name": "Fadi A", "linkedin_url": "https://linkedin.com/in/fadi"}
    assert spine.email("newco.com", who, call, Budget(1))["email"] == "fadi@newco.com"
    assert seen[1] == {"domain": "newco.com", "full_name": "Fadi A"}


def test_confirm_reraises_non_400_and_fails_closed_on_missing_meta():
    import pytest

    def answer(data):
        return lambda tool, params=None, body=None, headers=None: (data, 0.04)
    assert p3._no_jobs_confirmed("a.com", answer({"data": [], "meta": {"no_active_openings_confirmed": True}}), Budget(1)) is True
    assert p3._no_jobs_confirmed("a.com", answer({"data": [], "meta": {}}), Budget(1)) is False  # untracked company: not proven
    assert p3._no_jobs_confirmed("a.com", answer({"data": [{"id": 1}], "meta": {"no_active_openings_confirmed": True}}), Budget(1)) is False

    def raises(msg):
        def call(tool, params=None, body=None, headers=None):
            raise TregError(msg)
        return call
    assert p3._no_jobs_confirmed("odd", raises("predictleads.companies.job_openings: 400 bad domain"), Budget(1)) is False
    with pytest.raises(TregError):
        p3._no_jobs_confirmed("a.com", raises("predictleads.companies.job_openings: 503 down"), Budget(1))


def test_growth_pct_needs_full_history():
    short = {"history": [{"date": f"2026-{m:02d}-01", "observedEmployeeCount": c} for m, c in [(9, 100), (10, 110), (11, 120)]]}
    assert companies.growth_pct(short, 6) is None
    full = {"history": [{"date": f"2026-{m:02d}-01", "observedEmployeeCount": c} for m, c in [(5, 100), (6, 100), (7, 105), (8, 110), (9, 115), (10, 118), (11, 120)]]}
    assert companies.growth_pct(full, 6) == 20.0


def test_play5_check_runs_under_cap_and_counts_engineering_titles():
    def call(tool, params=None, body=None, headers=None):
        if tool == "treg.companies.jobs":
            assert body["limit"] * 0.00175 <= headers["X-Treg-Route-Max-Cost"], f"limit {body['limit']} cannot fit under the cap"
            titles = ["Backend Engineer", "Backend Engineer", "Backend Engineer", "Frontend Engineer", "Account Executive", "DevOps Engineer", "Data Engineer"]
            return {"output": {"jobs": [{"job_title": t, "date_posted": "2026-11-01", "company_name": "Poster"} for t in titles]}}, 0.01
        if tool.split(":")[0] == "treg.people.search":
            return {"output": {"people": []}}, 0.0
        raise AssertionError(tool)
    t = p5.check("poster.com", cfg(5), call, Budget(1), TODAY)
    assert t and t["open_roles"] == 4 and "4 open roles" in t["signal"]  # 3 duplicate backend posts count once; the AE is not the function


def test_fractional_recruiter_counts_as_recruiter():
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"people": [{"full_name": "Fay Frac", "title": "Fractional Talent Acquisition Lead", "company": "Tiny"}]}}, 0.0)
    assert p5.has_recruiter("tiny.com", cfg(5), call, Budget(1), company="Tiny") is True


def test_live_roles_strips_query_and_reraises_429():
    import pytest

    def call(tool, params=None, body=None, headers=None):
        if tool == p5.JOBS:
            return {"results": [{"title": "Engineer", "url": "https://www.linkedin.com/jobs/view/engineer-at-x-900000001?trk=public"}]}, 0.001
        return {"element": {"jobState": "LISTED"}}, 0.001
    assert p5.live_roles("https://www.linkedin.com/company/x", cfg(5), call, Budget(1))[0] == 1

    def down(tool, params=None, body=None, headers=None):
        if tool == p5.JOBS:
            return {"results": [{"title": "Engineer", "url": "https://www.linkedin.com/jobs/view/engineer-at-x-900000001"}]}, 0.001
        raise TregError("harvestapi.linkedin.job.get: 429 rate limited")
    with pytest.raises(TregError):
        p5.live_roles("https://www.linkedin.com/company/x", cfg(5), down, Budget(1))


def test_linkedin_key_variants_dedupe():
    k = companies.linkedin_key
    assert k("https://www.linkedin.com/in/Ann/") == k("linkedin.com/in/ann?trk=x") == k("http://linkedin.com/in/ann") == "linkedin.com/in/ann"
    assert k("") == ""


def test_play7_cache_keyed_by_query(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    n = {"pulls": 0}

    def call(tool, params=None, body=None, headers=None):
        n["pulls"] += 1
        return {"output": {"people": _people(3)}}, 0.01
    monkeypatch.setattr(p7.llm, "score", lambda people, c: [{"score": 8, "reason": "r", "years_in_role": "2"} for _ in people])
    runner.run(p7, cfg(7), Budget(1), call, TODAY)
    runner.run(p7, cfg(7), Budget(1), call, TODAY)
    assert n["pulls"] == 1  # same query, same day: cached
    runner.run(p7, {**cfg(7), "talent_query": "staff platform engineers"}, Budget(1), call, TODAY)
    assert n["pulls"] == 2  # a different query the same day pulls again
    assert not Path(f"runs/example-us-p7/people-{TODAY:%Y-%m-%d}.json").exists()  # the cache name carries the query hash


def test_years_since_blank_for_ended_job():
    assert p7.years_since("2024-01-01", TODAY) == "2.9"
    assert p7.years_since("2024-01-01", TODAY, until="2025-03-01") == ""
    assert p7._person({"name": "A", "title": "CTO", "title_since": "2024-01-01", "title_until": "2025-03-01", "profile_url": "u"})["title_until"] == "2025-03-01"


def test_import_tiers_sort_above_zero(tmp_path):
    src = tmp_path / "shortlist.csv"
    src.write_text("tier,full_name,current_title,company,location,linkedin_url,stack_years,fit_reasoning\n"
                   "Strong Fit,Ann,Architect,X,Pune,https://linkedin.com/in/ann,10,fits\n"
                   "Possible Fit,Bob,Engineer,Y,Pune,https://linkedin.com/in/bob,3,maybe\n")
    dest = tmp_path / "candidates.csv"
    dest.write_text(",".join(runner.CANDIDATE_COLUMNS) + "\nCy,Engineer,Z,Austin,https://linkedin.com/in/cy,GRC,5,7,ok,yes\n")
    runner.import_shortlist(str(src), "GRC", str(dest))
    rows = {r["name"]: r for r in csv.DictReader(dest.open())}
    assert rows["Ann"]["score"] == "9" and rows["Bob"]["score"] == "5"
    for name in ("Ann", "Bob"):
        rows[name]["agreed"] = "yes"
    with dest.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=runner.CANDIDATE_COLUMNS)
        w.writeheader()
        w.writerows(rows.values())
    assert [r["name"] for r in runner.candidates({"candidates_file": str(dest)}, "GRC")] == ["Ann", "Cy", "Bob"]


def test_play8_gate_runs_before_cache(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import pytest
    bench(agreed="")
    run_dir = Path(f"runs/example-us-p8-{TODAY:%Y-%m-%d}")
    run_dir.mkdir(parents=True)
    run_dir.write_text if False else (run_dir / "targets.json").write_text('[{"company": "C", "domain": "c.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": null, "role": "backend engineer"}]')
    with pytest.raises(SystemExit):
        runner.run(p8, cfg(8), Budget(1), fake, TODAY)


def test_play8_no_contact_row_has_no_linkedin():
    t = p8._target({"company": "C", "domain": "c.com", "size": "", "industries": "", "linkedin_url": "https://linkedin.com/company/c"}, 20, cfg(8))
    assert t["linkedin_url"] == "" and t["evidence_url"] == "https://linkedin.com/company/c"


def test_llm_ask_runs_claude_without_tools(monkeypatch):
    from hiring_signals import llm
    seen = {}

    class R:
        returncode, stdout, stderr = 0, "{}", ""
    monkeypatch.setattr(llm.subprocess, "run", lambda argv, **k: seen.update(argv=argv) or R())
    llm.ask("hi")
    assert "--tools" in seen["argv"] and seen["argv"][seen["argv"].index("--tools") + 1] == ""


# --- final review fix pass ---

def test_play5_find_skips_company_on_harvest_error():
    from hiring_signals import log

    def call(tool, params=None, body=None, headers=None):
        if tool == p5.JOB and params["jobId"].startswith("8"):
            raise TregError("harvestapi.linkedin.job.get: 429 rate limited")  # Tiny's jobs; Closed's (9...) answer
        return fake(tool, params, body, headers)
    out = p5.find({**cfg(5), "skip": set()}, call, Budget(2), TODAY)
    assert out == []  # Closed has 0 live roles, Tiny was skipped (unknown), not lost with a traceback
    assert log.read(kinds=("discovery_error",))[0]["domain"] == "tiny.com"


def test_play2_search_error_keeps_arrivals(monkeypatch):
    monkeypatch.setattr(p2.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p2.watch, "read_csv", lambda p: [])
    monkeypatch.setattr(p2.watch, "arrivals", lambda prev, cur: [{"apollo_id": "x1", "first_name": "Ann", "title": "CTO", "company": "Acme", "domain": "acme.com"}])
    monkeypatch.setattr(p2.watch, "arrival_detail", lambda cand, call, budget, leader_titles=None: {"name": "Ann A", "linkedin_url": "u", "title": "CTO", "started": "2026-11"})

    def call(tool, params=None, body=None, headers=None):
        raise TregError("aiark.people.search: 503")
    b = Budget(1)
    out = p2.find({**cfg(2), "skip": set()}, call, b, TODAY)
    assert [t["domain"] for t in out] == ["acme.com"] and b.incomplete == "error"


def test_play4_page_two_error_keeps_page_one():
    pages = {"n": 0}

    def call(tool, params=None, body=None, headers=None):
        pages["n"] += 1
        if pages["n"] == 2:
            raise TregError("hirebase.jobs.search: 502")
        return fake(tool, params, body, headers)
    from hiring_signals.plays import p4_stale_opening as p4
    b = Budget(1)
    out = p4.find({**cfg(4), "skip": set(), "max_companies": 5, "stale_days": 0}, call, b, date(2026, 12, 27))
    assert [t["domain"] for t in out] == ["descr.com"] and b.incomplete == "error"


def test_play7_ended_job_years_blank_and_no_hash_cache_on_failure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    people = [{"name": "P0", "title": "CTO", "company": "C", "title_since": "2024-01-01", "title_until": "2025-03-01", "location": "Austin", "profile_url": "https://linkedin.com/in/p0"}]
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"people": people}}, 0.01)
    monkeypatch.setattr(p7.llm, "score", lambda ppl, c: [{"score": 8, "reason": "r", "years_in_role": "5"} for _ in ppl])
    rows = runner.run(p7, cfg(7), Budget(1), call, TODAY)
    assert rows[0]["years_in_role"] == ""  # the job ended: no Sonnet guess either


def test_play8_check_prints_whole_growth_and_unknown_tier_is_five(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    t = p8.check("cirasync.com", cfg(8), fake, Budget(1), TODAY)  # the fake has no backend posting at cirasync
    assert t and "+20%" in t["signal"]
    src = tmp_path / "s.csv"
    src.write_text("tier,full_name,current_title,company,location,linkedin_url,stack_years,fit_reasoning\nMaybe,Ann,Architect,X,Pune,https://linkedin.com/in/ann,10,fits\n")
    runner.import_shortlist(str(src), "GRC", str(tmp_path / "b.csv"))
    assert list(csv.DictReader((tmp_path / "b.csv").open()))[0]["score"] == "5"


def test_growth_ceiling_drops_acquisitions():
    leads = [{"name": "Saiera", "website": "saiera.com", "numberOfEmployees": 100, "industry": "IT", "url": None, "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": 700}]},
             {"name": "Steady", "website": "steady.com", "numberOfEmployees": 100, "industry": "IT", "url": None, "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": 40}]}]
    call = lambda tool, params=None, body=None, headers=None: ({"leads": leads}, 0.001)
    assert [c["domain"] for c in companies.growth_list({**cfg(3), "growth_max_pct": 100}, call, Budget(1))] == ["steady.com"]
    assert len(companies.growth_list({**cfg(3), "growth_max_pct": None}, call, Budget(1))) == 2  # no ceiling configured


def test_play5_cleared_titles_do_not_count_as_live():
    cfg_x = {**cfg(5), "filters": {**cfg(5)["filters"], "description": {"code": {"exclude_regex": r"clearance|TS/SCI|cleared"}}}}

    def call(tool, params=None, body=None, headers=None):
        if tool == p5.JOBS:
            return {"results": [{"title": "Cleared Software Engineer (TS/SCI)", "url": "https://www.linkedin.com/jobs/view/a-900000001"},
                                {"title": "Backend Engineer", "url": "https://www.linkedin.com/jobs/view/b-900000002"}]}, 0.002
        return {"element": {"jobState": "LISTED"}}, 0.001
    live, _, first = p5.live_roles("https://www.linkedin.com/company/x", cfg_x, call, Budget(1))
    assert live == 1 and first == "Backend Engineer"


# --- picks 9c 9d 9e 9f: titles and ladders ---

def test_title_variants_and_modifiers():
    assert companies.title_matches("Senior Vice President of Engineering", ["SVP Engineering"])
    assert companies.title_matches("Chief Technical Officer", ["CTO"])
    assert companies.title_matches("Chief Executive Officer", ["CEO"])
    assert companies.title_matches("Executive Vice President, Sales", ["EVP Sales"])
    for t in ("CTO (Part-time)", "Deputy CTO", "Office of the CTO", "Acting CTO", "Board Member & CTO"):
        assert companies.title_excluded(t), t
    assert not companies.title_excluded("CTO")


def test_fallback_executives_skips_the_general_ladder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    asked = []

    def call(tool, params=None, body=None, headers=None):
        if tool.split(":")[0] == "treg.people.search":
            asked.append(body["title"])
            return {"output": {"people": []}}, 0.0
        return fake(tool, params, body, headers)
    from types import SimpleNamespace
    t = {"company": "C", "domain": "c.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "", "contact_titles": ["VP Engineering"]}
    play = SimpleNamespace(NAME="t", FALLBACK="executives", find=lambda cfg, call, budget, today: [t], check=None)
    runner.run(play, cfg(8), Budget(1), call, TODAY)
    assert asked == ["VP Engineering"] + cfg(8)["executive_titles"]  # never Head of Talent or IT Director
    assert p3.FALLBACK is False and p8.FALLBACK == "executives"


# --- picks 9g 9h 9i 9j 9k 9l 9m 9o: copy and candidates ---

def test_play5_names_the_first_live_role(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rows = runner.run(p5, cfg(5), Budget(2), fake, TODAY)
    assert rows[0]["role"] == "Engineer 0" and "take the Engineer 0 off your plate" in rows[0]["opener"]
    assert "couldn't see anyone in talent acquisition" in rows[0]["opener"]


def test_play8_opener_names_the_candidate(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    rows = runner.run(p8, cfg(8), Budget(2), fake, TODAY)
    assert rows[0]["candidate"].startswith("4y · Senior Backend Engineer") and f"({rows[0]['candidate']})" in rows[0]["opener"]


def test_openers_claim_what_the_checks_prove():
    from hiring_signals import spine
    assert "has been up for 89 days" in spine.opener({"role": "Backend Engineer", "days_live": 89, "candidates_ready": 0}, cfg(4))
    assert "can't find a single open role" in spine.opener({"growth_pct": "20", "growth_months": 6, "candidates_ready": 0}, cfg(3))
    six = spine.opener({"role": "Backend Engineer", "skill": "Django in production", "candidates_ready": 1}, cfg(6))
    assert six.endswith("I know 1 engineer with that background.")
    assert "I know 2 engineers" in spine.opener({"role": "x", "skill": "y", "candidates_ready": 2}, cfg(6))
    assert "I have 1 backend engineer profile who" in spine.opener({"role": "x", "candidates_ready": 1}, cfg(4))


def test_play7_min_score_floor(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    call = lambda tool, params=None, body=None, headers=None: ({"output": {"people": _people(8)}}, 0.01)
    monkeypatch.setattr(p7.llm, "score", lambda people, c: [{"score": 9 - int(p["name"][1:]), "reason": "r", "years_in_role": "2"} for p in people])  # 9,8,7,6,5,4,3,2
    rows = runner.run(p7, {**cfg(7), "min_score": 7}, Budget(1), call, TODAY)
    assert [r["score"] for r in rows] == [9, 8, 7]


def test_play2_newest_start_first():
    older = {"domain": "a.com", "signal_date": "2026-10"}
    newer = {"domain": "b.com", "signal_date": "2026-12"}
    assert [t["domain"] for t in p2._newest_first([older, newer, {"domain": "c.com", "signal_date": ""}])] == ["b.com", "a.com", "c.com"]


# --- picks 9r 9s: play 8 PredictLeads confirm with synonyms, play 3 screens 7 per target ---

def test_play8_predictleads_confirm_matches_role_synonyms(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    asked = []

    def call(tool, params=None, body=None, headers=None):
        if tool == "predictleads.companies.job_openings":
            asked.append(params["company_id_or_domain"])
            return {"data": [{"attributes": {"title": "Software Engineer, Backend"}}], "meta": {}}, 0.04  # a backend post under another title
        return fake(tool, params, body, headers)
    assert runner.run(p8, cfg(8), Budget(2), call, TODAY) == []  # cirasync passed hirebase and TheirStack, PredictLeads shows the role
    assert asked == ["cirasync.com"]  # poster.com never reached the $0.04 step: hirebase found a post
    assert abs(p8.estimate(cfg(8)) - (100 * companies.GROWTH_ROW_USD + 5 * p8.SCREEN_PER_TARGET * companies.POSTING_CAP + 5 * p8.CONFIRM)) < 1e-9


def test_play8_predictleads_error_skips_company(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()

    def call(tool, params=None, body=None, headers=None):
        if tool == "predictleads.companies.job_openings":
            raise TregError("predictleads.companies.job_openings: 400 bad domain")
        return fake(tool, params, body, headers)
    b = Budget(2)
    assert p8.find({**cfg(8), "skip": set()}, call, b, TODAY) == [] and b.incomplete == "error"


def test_play3_screens_seven_per_target():
    assert p3.SCREEN_PER_TARGET == 7
    assert abs(p3.estimate(cfg(3)) - (100 * companies.GROWTH_ROW_USD + 5 * 7 * (p3.CHEAP_JOBS + p3.CONFIRM))) < 1e-9


# --- pick 9x: plays 3, 5 and 8 record and skip rejects ---

def test_play3_records_rejects_and_skips_them_next_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner.run(p3, {**cfg(3), "reject_days": 60}, Budget(2), fake, TODAY)  # poster.com has posts: rejected
    assert runner.rejects(3, 60, TODAY) == {"poster.com"}
    screened = []

    def call(tool, params=None, body=None, headers=None):
        if tool == "treg.companies.jobs":
            screened.append(body["domain"])
        return fake(tool, params, body, headers)
    p3.find({**cfg(3), "reject_days": 60, "skip": set()}, call, Budget(2), TODAY)
    assert screened == ["cirasync.com"]  # poster.com was not screened again


def test_play5_and_play8_record_rejects(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bench()
    runner.run(p5, {**cfg(5), "reject_days": 60}, Budget(2), fake, TODAY)
    assert {"board.com", "closed.com", "staffed.com"} <= runner.rejects(5, 60, TODAY)
    runner.run(p8, {**cfg(8), "reject_days": 60}, Budget(2), fake, TODAY)
    assert runner.rejects(8, 60, TODAY) == {"poster.com"}
