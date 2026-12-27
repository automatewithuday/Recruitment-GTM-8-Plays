from datetime import date, timedelta
from pathlib import Path

from hiring_signals import cli, config, runner, spine
from hiring_signals.budget import Budget
from hiring_signals.plays import p4_stale_opening as p4

TODAY = date(2026, 12, 9)
CFG = config.for_play(config.load(Path(__file__).parent.parent / "campaign.example.json"), 4)


def job(company, link, posted, lo=51, hi=200, agency=False, industries=("Tech, Software & IT Services",), sub=()):
    return {"job_title": "Software Engineer", "date_posted": posted, "company_name": company, "company_link": link,
            "application_link": f"https://jobs.example/{company}", "description": "We need Go.",
            "company_data": {"size_range": {"min": lo, "max": hi}, "is_recruiting_agency": agency,
                             "is_3rd_party_agency": False, "industries": list(industries), "subindustries": list(sub)}}


JOBS = [job("Zombie", "zombie.com", "2011-06-06"),                 # kept: old, inside band (days_ago caps server-side)
        job("Agency", "agency.com", "2026-08-01", agency=True),      # dropped: agency
        job("Staffer", "staffer.com", "2026-08-01", industries=("Staffing and Recruiting",)),  # dropped: industry out
        job("Big", "https://www.big.com", "2026-08-01", 10001, None),  # dropped: size
        job("Acme", "https://www.acme.com/", "2026-08-01"),          # kept, domain normalised
        job("Acme", "acme.com", "2026-09-01"),                       # dropped: same company
        job("Fresh", "fresh.com", "2026-11-20"),                      # dropped: under 60 days
        job("Steampunk", "icims.com", "2026-08-01"),                   # dropped: job-system domain, not the employer
        job("Prime", "prime.com", "2026-08-01", sub=("Defense Manufacturing",)),  # dropped: defense subindustry
        job("Small", "small.com", "2026-08-01", 11, 50)]               # dropped: 11-50 is not a band in the ICP


import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(p4, "GONE", lambda url: False)


def test_pick_drops_a_closed_post(monkeypatch):
    monkeypatch.setattr(p4, "GONE", lambda url: url.endswith("/Acme"))
    assert [t["domain"] for t in p4.pick(JOBS, CFG, TODAY)] == ["zombie.com"]


def fake_call(tool, params=None, body=None, headers=None):
    tool = tool.split(":")[0]  # :flash and :pro route suffixes
    if tool == p4.TOOL and not body.get("company_domain"):
        return {"jobs": JOBS}, 0.0015 * len(JOBS)
    if tool == "treg.people.search":
        if body["company_domain"] == "zombie.com":
            return {"output": {"people": []}}, 0.0
        return {"output": {"people": [{"full_name": "Ada Lovelace", "title": body["title"], "linkedin_url": "https://linkedin.com/in/ada"}]}}, 0.0
    if tool == "treg.people.email.find":
        return {"output": {"email": "ada@acme.com"}, "_treg": {"verification": {"verdict": "valid"}}}, 0.004
    if tool == p4.TOOL and body.get("company_domain"):
        return {"jobs": [job("Acme", "acme.com", "2026-08-15")]}, 0.0015
    raise AssertionError(tool)


def test_pick_filters_and_dedupes():
    got = p4.pick(JOBS, CFG, TODAY)
    assert [r["domain"] for r in got] == ["zombie.com", "acme.com"]
    assert {p4.qualifies(j, CFG, TODAY) for j in JOBS[-2:]} == {"industry", "size"}
    assert got[1]["days_live"] == 130 and got[1]["signal_date"] == "2026-08-01"


def test_end_to_end(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    budget = Budget(1.0)
    rows = runner.run(p4, CFG, budget, fake_call, TODAY)
    assert len(rows) == 2
    acme = next(r for r in rows if r["domain"] == "acme.com")
    assert acme["email"] == "ada@acme.com" and acme["email_verified"] == "valid"
    assert acme["opener"] == "Your Software Engineer post has been up for over two months. We can have a shortlist to you within a week."
    zombie = next(r for r in rows if r["domain"] == "zombie.com")
    assert zombie["flags"] == "no_contact"
    assert budget.spent < 0.2
    csv = (tmp_path / "runs" / "example-us-p4-2026-12-09" / "plays.csv").read_text()
    assert "ada@acme.com" in csv and csv.startswith("play,company,domain")


def test_rerun_is_free_and_dedups_across_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner.run(p4, CFG, Budget(1.0), fake_call, TODAY)
    calls = []

    def counting(tool, **kw):
        calls.append(tool)
        return fake_call(tool, **kw)
    runner.run(p4, CFG, Budget(1.0), counting, TODAY)
    assert calls == []
    other = {**CFG, "slug": "second"}
    assert runner.run(p4, other, Budget(1.0), counting, TODAY) == []  # both domains already pitched
    calls.clear()
    assert runner.run(p4, CFG, Budget(1.0), counting, TODAY + timedelta(days=7)) == []  # a new week searches again, finds nothing new
    assert calls == [p4.TOOL] * p4.PAGES


def test_suppression_list(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("runs").mkdir()
    Path("runs/suppression.csv").write_text("domain,reason\nacme.com,not interested\n")
    rows = runner.run(p4, CFG, Budget(1.0), fake_call, TODAY)
    assert [r["domain"] for r in rows] == ["zombie.com"]


def test_own_list_mode(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("mine.txt").write_text("https://www.Acme.com/\n# comment\nfresh.com\n")
    assert runner.read_companies("mine.txt") == ["acme.com", "fresh.com"]
    rows = runner.run(p4, {**CFG, "slug": "own"}, Budget(1.0), fake_call, TODAY, companies=["acme.com"])
    assert rows[0]["role"] == "Software Engineer" and rows[0]["days_live"] == 116


def test_opener_counts_only_real_candidates(tmp_path):
    row = {"role": "Backend Engineer", "candidates_ready": 3}
    assert "3 backend engineer profiles who know your market" in spine.opener(row, CFG)  # offer line names the role, decided 2026-12-23
    assert "shortlist" in spine.opener({**row, "candidates_ready": 0}, CFG)
    cand = tmp_path / "candidates.csv"
    cand.write_text("name,role,agreed\nA,backend engineer,yes\nB,backend engineer,no\nC,SDR,yes\n")
    assert runner.candidates_ready({**CFG, "candidates_file": str(cand)}, "Senior Backend Engineer") == 1


def test_cli_dry_run(capsys):
    class A:  # what argparse would give
        budget, yes, max, companies = 0, True, None, None
    assert cli.run_one(4, A, config.load("campaign.example.json")) == 0
    assert "dry run" in capsys.readouterr().out


def test_play4_find_keeps_page_one_on_budget_stop(monkeypatch):
    from test_plays import fake, cfg as pcfg
    out = p4.find({**pcfg(4), "skip": set(), "max_companies": 5, "stale_days": 0}, fake, Budget(0.088), date(2026, 12, 27))  # page 2 would need another $0.0875
    assert [t["domain"] for t in out] == ["descr.com"]


def _own(jobs):
    def call(tool, params=None, body=None, headers=None):
        assert tool == p4.TOOL and body.get("company_domain")
        return {"jobs": jobs}, 0.0015 * len(jobs)
    return call


def test_check_fresh_post_at_off_band_company_is_none():
    fresh_big = job("Big", "big.com", (TODAY - timedelta(days=3)).isoformat(), 1001, 5000)
    assert p4.check("big.com", CFG, _own([fresh_big]), Budget(1), TODAY) is None
    old_big = job("Big", "big.com", (TODAY - timedelta(days=80)).isoformat(), 1001, 5000)
    assert p4.check("big.com", CFG, _own([old_big]), Budget(1), TODAY)["days_live"] == 80


def test_check_null_date_returns_none():
    assert p4.check("big.com", CFG, _own([job("Big", "big.com", None, 1001, 5000)]), Budget(1), TODAY) is None


def test_play6_check_sends_desc_and_days_ago():
    from hiring_signals.plays import p6_real_requirement as p6
    seen = {}

    def call(tool, params=None, body=None, headers=None):
        seen.update(body)
        return {"jobs": []}, 0.0
    assert p6.check("acme.com", config.for_play(config.load("campaign.example.json"), 6), call, Budget(1), TODAY) is None
    assert seen["sort_order"] == "desc" and seen["days_ago"] == 45


def test_post_gone_on_greenhouse_redirect(monkeypatch):
    from hiring_signals import companies

    class Resp:
        def __init__(self, url):
            self.url = url
        def geturl(self):
            return self.url
    companies.post_gone.cache_clear()
    monkeypatch.setattr(companies.urllib.request, "urlopen", lambda req, timeout=10: Resp("https://boards.greenhouse.io/acme?error=true"))
    assert companies.post_gone("https://boards.greenhouse.io/acme/jobs/1") is True
    monkeypatch.setattr(companies.urllib.request, "urlopen", lambda req, timeout=10: Resp("https://apply.workable.com/oops"))
    assert companies.post_gone("https://apply.workable.com/acme/j/2") is True
    monkeypatch.setattr(companies.urllib.request, "urlopen", lambda req, timeout=10: Resp("https://jobs.lever.co/acme/3"))
    assert companies.post_gone("https://jobs.lever.co/acme/3") is False


def test_cleared_posts_are_dropped_by_the_icp_regex():
    cfg_x = {**CFG, "filters": {**CFG["filters"], "description": {"code": {"exclude_regex": r"clearance|TS/SCI|top secret|polygraph"}}}}
    cleared = {**job("Prime", "prime.com", "2026-08-01"), "description": "Active TS/SCI clearance required."}
    assert p4.qualifies(cleared, cfg_x, TODAY) == "cleared"
    assert p4.qualifies(job("Acme", "acme.com", "2026-08-01"), cfg_x, TODAY) is None
    no_regex = {**CFG, "filters": {k: v for k, v in CFG["filters"].items() if k != "description"}}
    assert p4.qualifies(cleared, no_regex, TODAY) is None  # no regex in the ICP: nothing dropped
