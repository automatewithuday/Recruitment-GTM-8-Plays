"""The departure detector: watchlist build, Apollo snapshot, the diff and the confirm step, all on fakes."""
from datetime import date
from pathlib import Path

from hiring_signals import config, runner, watch
from hiring_signals.budget import Budget
from hiring_signals.plays import p1_empty_seat as p1

TODAY = date(2026, 12, 23)
CFG = config.for_play(config.load(Path(__file__).parent.parent / "campaign.example.json"), 1)


def lead(name, site, n=120, growth=22):
    return {"name": name, "website": site, "numberOfEmployees": n, "industry": "Software Development", "url": f"https://linkedin.com/company/{name.lower()}",
            "employeeGrowth": [{"timespan": "SIX_MONTHS", "percentage": growth}]}


def person(pid, first, title, org, refreshed="2026-12-20"):
    return {"id": pid, "first_name": first, "last_name_obfuscated": "X***x", "title": title, "organization": {"name": org}, "last_refreshed_at": refreshed}


def fake(tool, params=None, body=None, headers=None, method=None):
    if tool == "icypeas.companies.search":
        if (body.get("pagination") or {}).get("token"):
            return {"leads": [lead("Gamma", "gamma.com"), lead("Suppressed", "nope.com")], "pagination": {"token": None}}, 0.0008
        return {"leads": [lead("Acme", "https://www.acme.com"), lead("Beta Labs, Inc.", "betalabs.com"), lead("Dup", "acme.com"), lead("Board", "greenhouse.io")],
                "pagination": {"token": "t2"}}, 0.0015
    if tool == watch.APOLLO_SEARCH:
        assert body["q_organization_domains_list"] and body["person_titles"] == CFG["leader_titles"] and body["person_seniorities"]
        return {"total_entries": 4, "people": [person("a1", "Ann", "VP of Engineering", "Acme"), person("a2", "Al", "CTO", "Acme"),
                                                person("b1", "Bo", "Head of Legal Engineering", "Beta Labs Inc"),  # loose match: dropped
                                                person("b2", "Bea", "Chief Technology Officer", "Beta Labs"),
                                                person("z1", "Zed", "CTO", "Unknown Co")]}, 0.0
    if tool == watch.APOLLO_ENRICH:
        assert method == "POST"
        still = {"a2": "acme.com"}
        if params["id"] in still:
            return {"person": {"name": "Al Still", "organization": {"primary_domain": still[params["id"]]}}}, 0.026
        return {"person": {"name": "Bea Gone", "linkedin_url": "https://linkedin.com/in/bea", "title": "CTO", "organization": {"name": "NewCo", "primary_domain": "newco.com"}}}, 0.026
    if tool.startswith("treg.people.search"):
        return {"output": {"people": [{"full_name": "Casey", "title": body["title"], "linkedin_url": "https://linkedin.com/in/casey"}]}}, 0.0
    if tool.startswith("treg.people.email.find"):
        return {"output": {"email": "casey@" + body["domain"]}, "_treg": {"verification": {"verdict": "valid"}}}, 0.004
    raise AssertionError(tool)


def test_build_pages_dedups_and_skips(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("runs").mkdir()
    Path("runs/suppression.csv").write_text("domain,reason\nnope.com,asked\n")
    rows = watch.build({**CFG, "watch_companies": 3}, fake, Budget(1))
    assert [r["domain"] for r in rows] == ["acme.com", "betalabs.com", "gamma.com"]  # dup and job board dropped, suppressed skipped, capped at 3
    assert rows[0]["growth"] == 22 and watch.companies_path().exists()


def test_snapshot_filters_titles_and_maps_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    watch.build({**CFG, "watch_companies": 3}, fake, Budget(1))
    rows = watch.snapshot(CFG, fake, Budget(1), TODAY)
    assert [r["apollo_id"] for r in rows] == ["a1", "a2", "b2", "z1"]
    assert {r["apollo_id"]: r["domain"] for r in rows} == {"a1": "acme.com", "a2": "acme.com", "b2": "betalabs.com", "z1": ""}  # "Beta Labs" ~ "Beta Labs, Inc."
    assert watch.leaders_path(TODAY).exists()
    assert watch.snapshot(CFG, lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call")), Budget(1), TODAY) == rows  # same day: read, not retaken


def test_departures_rules():
    prev = [{"apollo_id": "a1", "title": "VP Engineering", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "a2", "title": "CTO", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "b1", "title": "CTO", "company": "Beta", "domain": "beta.com"},
            {"apollo_id": "g1", "title": "CTO", "company": "Gamma", "domain": "gamma.com"},
            {"apollo_id": "g2", "title": "VP Engineering", "company": "Gamma", "domain": "gamma.com"},
            {"apollo_id": "d1", "title": "CTO", "company": "Delta", "domain": "delta.com"},
            {"apollo_id": "d1", "title": "CTO", "company": "Delta", "domain": "delta.com"},   # Apollo repeated him: still one person
            {"apollo_id": "u1", "title": "CTO", "company": "Unmapped", "domain": ""}]
    cur = [{"apollo_id": "a1", "title": "VP Engineering", "company": "Acme", "domain": "acme.com"},   # a2 gone, Acme still indexed: departure
           {"apollo_id": "b1", "title": "CTO", "company": "Other Co", "domain": ""}]                   # b1 moved: departure from Beta
    # g1, g2 both gone: Gamma dropped by the index, unknown. d1 alone (listed twice) and gone: candidate. u1 has no domain: ignored.
    got = {d["domain"]: d for d in watch.departures(prev, cur)}
    assert set(got) == {"acme.com", "beta.com", "delta.com"}
    assert got["acme.com"]["apollo_id"] == "a2" and got["beta.com"]["moved_to"] == "Other Co"


def test_play1_diffs_confirms_and_pitches(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    watch.build({**CFG, "watch_companies": 3}, fake, Budget(1))
    prev = [{"apollo_id": "a1", "first_name": "Ann", "title": "VP of Engineering", "company": "Acme", "domain": "acme.com", "last_refreshed_at": ""},
            {"apollo_id": "a2", "first_name": "Al", "title": "CTO", "company": "Acme", "domain": "acme.com", "last_refreshed_at": ""},
            {"apollo_id": "b2", "first_name": "Bea", "title": "Chief Technology Officer", "company": "Beta Labs", "domain": "betalabs.com", "last_refreshed_at": ""}]
    watch._write(watch.leaders_path(date(2026, 12, 16)), prev, watch.LEADER_COLUMNS)
    watch.snapshot(CFG, fake, Budget(1), TODAY)  # today's snapshot: a1, a2 at Acme, b2 at Beta Labs -> only... nobody left
    assert p1.find({**CFG, "skip": set()}, fake, Budget(1), TODAY) == []
    cur = [r for r in watch.read_csv(watch.leaders_path(TODAY)) if r["apollo_id"] not in ("a2", "b2")]  # a2 and b2 vanish
    watch._write(watch.leaders_path(TODAY), cur, watch.LEADER_COLUMNS)
    budget = Budget(1)
    rows = runner.run(p1, CFG, budget, fake, TODAY)
    # a2 confirmed still at Acme (dropped); b2 confirmed gone to NewCo (pitched). Beta Labs has 120 people: leaders first.
    assert [r["domain"] for r in rows] == ["betalabs.com"]
    assert "CTO (Bea Gone) left between 2026-12-16 and 2026-12-23, now at NewCo" == rows[0]["signal"]  # the list's spelling, not Apollo's
    assert rows[0]["contact_title"] == CFG["executive_titles"][0] and rows[0]["email"] == "casey@betalabs.com" and rows[0]["size"] == "120"  # a CTO left: the CEO is pitched first (9f)
    assert "moved on" in rows[0]["opener"] and abs(budget.spent - (2 * 0.026 + 0.004)) < 1e-9


def test_play1_needs_two_snapshots(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert p1.find(CFG, fake, Budget(1), TODAY) == []
    assert "needs two" in capsys.readouterr().err


def test_arrivals_rules():
    prev = [{"apollo_id": "a1", "title": "CTO", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "b1", "title": "CTO", "company": "Beta", "domain": "beta.com"}]
    cur = [{"apollo_id": "a1", "title": "CTO", "company": "Acme", "domain": "acme.com"},
           {"apollo_id": "a2", "title": "VP Engineering", "company": "Acme", "domain": "acme.com"},   # new id at a known company: arrival
           {"apollo_id": "a3", "title": "Head of IT", "company": "Acme", "domain": "acme.com"},       # second at Acme: one row per company
           {"apollo_id": "n1", "title": "CTO", "company": "Newly Indexed", "domain": "new.com"},    # company absent last week: unknown
           {"apollo_id": "u1", "title": "CTO", "company": "Beta", "domain": ""}]                     # no domain: cannot be pitched
    got = watch.arrivals(prev, cur)
    assert [(r["apollo_id"], r["domain"]) for r in got] == [("a2", "acme.com")]


def test_arrival_detail_reads_start_month():
    def enrich(tool, params=None, body=None, headers=None, method=None):
        return {"person": {"name": "Ann New", "linkedin_url": "https://linkedin.com/in/ann", "title": "VP of Engineering",
                           "organization": {"primary_domain": "acme.com"},
                           "employment_history": [{"current": True, "title": "VP of Engineering", "start_date": "2026-11-01", "end_date": None},
                                                  {"current": False, "title": "Director", "start_date": "2022-01-01", "end_date": "2026-10-31"}]}}, 0.026
    got = watch.arrival_detail({"apollo_id": "a2", "domain": "acme.com", "first_name": "Ann"}, enrich, Budget(1))
    assert got == {"name": "Ann New", "linkedin_url": "https://linkedin.com/in/ann", "title": "VP of Engineering", "started": "2026-11"}
    moved = lambda *a, **k: ({"person": {"name": "X", "organization": {"primary_domain": "other.com"}}}, 0.026)
    assert watch.arrival_detail({"apollo_id": "a2", "domain": "acme.com"}, moved, Budget(1)) is None


def test_play1_find_survives_one_treg_error(monkeypatch):
    from hiring_signals.treg import TregError
    monkeypatch.setattr(p1.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p1.watch, "read_csv", lambda p: [])
    cands = [{"apollo_id": "a", "title": "CTO", "company": "Acme", "domain": "acme.com", "first_name": "A"},
             {"apollo_id": "b", "title": "CTO", "company": "Beta", "domain": "beta.com", "first_name": "B"}]
    monkeypatch.setattr(p1.watch, "departures", lambda prev, cur, watched=None: cands)

    def confirm(c, call, budget):
        if c["domain"] == "beta.com":
            raise TregError("apollo.people.enrich: 500")
        return {"left_name": "A Gone", "linkedin_url": None, "now_company": "NewCo", "now_title": ""}
    monkeypatch.setattr(p1.watch, "confirm", confirm)
    monkeypatch.setattr(p1, "_ladder", lambda domain, cfg, call, budget, known=None, left_title=None: (cfg["leader_titles"], "100"))
    out = p1.find({**CFG, "skip": set()}, fake, Budget(1), TODAY)
    assert [t["domain"] for t in out] == ["acme.com"]


def _enrich(person):
    return lambda tool, params=None, body=None, headers=None, method=None: ({"person": person}, 0.026)


def test_confirm_table():
    cand = {"apollo_id": "x", "domain": "getacme.com", "company": "Acme", "first_name": "Bea", "title": "CTO"}
    assert watch.confirm(cand, _enrich(None), Budget(1)) is None                                  # empty answer proves nothing
    assert watch.confirm(cand, _enrich({"name": "Bea", "organization": {"name": "Acme", "primary_domain": "acme.com"}}), Budget(1)) is None  # alias domain, same employer
    assert watch.confirm(cand, _enrich({"name": "Bea", "title": "CPO", "organization": {"name": "Acme Inc", "primary_domain": "getacme.com"}}), Budget(1)) is None  # new title, same company
    got = watch.confirm(cand, _enrich({"name": "Bea Gone", "organization": {"name": "NewCo", "primary_domain": "newco.com"}}), Budget(1))
    assert got["now_company"] == "NewCo" and got["left_name"] == "Bea Gone"


def test_arrival_detail_matches_company_and_title():
    cand = {"apollo_id": "x", "domain": "acme.com", "company": "Acme", "first_name": "Ann", "title": "CTO"}
    hist = [{"current": True, "title": "Advisor", "organization_name": "SideCo", "start_date": "2026-11-01", "end_date": None},
            {"current": True, "title": "CTO", "organization_name": "Acme", "start_date": "2026-10-01", "end_date": None}]
    got = watch.arrival_detail(cand, _enrich({"name": "Ann A", "title": "CTO", "organization": {"primary_domain": "acme.com"}, "employment_history": hist}), Budget(1), CFG["leader_titles"])
    assert got["started"] == "2026-10" and got["title"] == "CTO"
    frac = _enrich({"name": "Ann A", "title": "Fractional CTO", "organization": {"primary_domain": "acme.com"}, "employment_history": hist})
    assert watch.arrival_detail(cand, frac, Budget(1), CFG["leader_titles"]) is None
    undated = _enrich({"name": "Ann A", "title": "CTO", "organization": {"primary_domain": "acme.com"},
                       "employment_history": [{"current": True, "title": "CTO", "organization_name": "Acme", "start_date": None, "end_date": None}]})
    assert watch.arrival_detail(cand, undated, Budget(1), CFG["leader_titles"])["started"] == ""


def test_departures_ignores_unwatched_and_keeps_all_per_company():
    prev = [{"apollo_id": "a1", "title": "VP Engineering", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "a2", "title": "CTO", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "a3", "title": "Head of IT", "company": "Acme", "domain": "acme.com"},
            {"apollo_id": "o1", "title": "CTO", "company": "Old", "domain": "old.com"}]
    cur = [{"apollo_id": "a1", "title": "VP Engineering", "company": "Acme", "domain": "acme.com"}]
    got = watch.departures(prev, cur, watched={"acme.com"})
    assert sorted(d["apollo_id"] for d in got) == ["a2", "a3"]  # both Acme departures returned; Old left the watchlist, not the company


def test_play1_contact_is_not_the_leaver(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(p1.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p1.watch, "read_csv", lambda p: [{"domain": "acme.com", "name": "Acme", "headcount": "120"}] if "companies" in str(p) else [])
    monkeypatch.setattr(p1.watch, "departures", lambda prev, cur, watched=None: [{"apollo_id": "a", "title": "CTO | Head of Product / R&D", "company": "Acme", "domain": "acme.com", "first_name": "Bea"}])
    monkeypatch.setattr(p1.watch, "confirm", lambda c, call, budget: {"left_name": "Bea Gone", "linkedin_url": "https://linkedin.com/in/bea", "now_company": "NewCo", "now_title": ""})

    def call(tool, params=None, body=None, headers=None, method=None):
        if tool.startswith("treg.people.search"):
            return {"output": {"people": [{"full_name": "Bea Gone", "title": body["title"], "linkedin_url": "https://linkedin.com/in/bea"},
                                          {"full_name": "Casey Stays", "title": body["title"], "linkedin_url": "https://linkedin.com/in/casey"}]}}, 0.0
        return fake(tool, params, body, headers, method)
    rows = runner.run(p1, CFG, Budget(1), call, TODAY)
    assert rows[0]["contact_name"] == "Casey Stays" and rows[0]["left_title"] == "CTO" and "your CTO moved on" in rows[0]["opener"]


def test_play1_caps_confirms(monkeypatch):
    cands = [{"apollo_id": f"c{i}", "title": "CTO", "company": f"Co{i}", "domain": f"co{i}.com", "first_name": "X"} for i in range(12)]
    monkeypatch.setattr(p1.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p1.watch, "read_csv", lambda p: [])
    monkeypatch.setattr(p1.watch, "departures", lambda prev, cur, watched=None: cands)
    monkeypatch.setattr(p1, "_ladder", lambda domain, cfg, call, budget, known=None, left_title=None: (cfg["leader_titles"], "100"))
    n = {"confirms": 0}

    def confirm(c, call, budget):
        n["confirms"] += 1
        return None  # everyone still there
    monkeypatch.setattr(p1.watch, "confirm", confirm)
    assert p1.find({**CFG, "skip": set(), "max_companies": 2}, fake, Budget(5), TODAY) == []
    assert n["confirms"] == p1.CANDIDATES_PER_TARGET * 2


def test_week_dry_run_takes_no_snapshot(monkeypatch):
    from hiring_signals import cli

    def no_snapshot(*a, **k):
        raise AssertionError("a dry run took a snapshot")
    monkeypatch.setattr(cli, "run_watch", no_snapshot)
    monkeypatch.setattr(cli, "run_one", lambda *a, **k: 0)
    assert cli.main(["week", "mon", "campaign.example.json", "--budget", "0"]) == 0


def test_snapshot_refuses_empty_or_collapsed(tmp_path, monkeypatch):
    import pytest
    monkeypatch.chdir(tmp_path)
    watch.build({**CFG, "watch_companies": 3}, fake, Budget(1))
    empty = lambda tool, params=None, body=None, headers=None, method=None: ({"total_entries": 0, "people": []}, 0.0)
    with pytest.raises(SystemExit):
        watch.snapshot(CFG, empty, Budget(1), TODAY)
    assert not watch.leaders_path(TODAY).exists()
    big = [{"apollo_id": f"p{i}", "first_name": "P", "title": "CTO", "company": "Acme", "domain": "acme.com", "last_refreshed_at": ""} for i in range(10)]
    watch._write(watch.leaders_path(date(2026, 12, 16)), big, watch.LEADER_COLUMNS)
    with pytest.raises(SystemExit):
        watch.snapshot(CFG, fake, Budget(1), TODAY)  # fake answers 4 rows: under half of last week's 10


def test_link_hosts_are_not_companies():
    from hiring_signals import companies
    assert all(companies.is_ats(d) for d in ("calendly.com", "linktr.ee", "bit.ly", "form.jotform.com"))
    assert companies.matched_title("CTO | Head of Product / R&D", CFG["leader_titles"]) == "CTO"
    assert companies.matched_title("Vice President of Engineering", CFG["leader_titles"]) == "VP Engineering"


def test_play1_ladder_starts_with_executives_when_a_c_level_left():
    titles, _ = p1._ladder("acme.com", CFG, fake, Budget(1), known="500", left_title="CTO")
    assert titles[: len(CFG["executive_titles"])] == CFG["executive_titles"]
    titles, _ = p1._ladder("acme.com", CFG, fake, Budget(1), known="500", left_title="VP Engineering")
    assert titles[0] == CFG["leader_titles"][0]


def test_confirm_reads_the_departure_date_and_play1_drops_old_ones(monkeypatch):
    cand = {"apollo_id": "x", "domain": "betalabs.com", "company": "Beta Labs", "first_name": "Bea", "title": "CTO"}
    hist = [{"current": True, "title": "CTO", "organization_name": "NewCo", "start_date": "2026-11-01", "end_date": None},
            {"current": False, "title": "CTO", "organization_name": "Beta Labs", "start_date": "2021-01-01", "end_date": "2026-10-15"}]
    got = watch.confirm(cand, _enrich({"name": "Bea Gone", "organization": {"name": "NewCo", "primary_domain": "newco.com"}, "employment_history": hist}), Budget(1))
    assert got["left_date"] == "2026-10-15"
    monkeypatch.setattr(p1.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p1.watch, "read_csv", lambda p: [])
    monkeypatch.setattr(p1.watch, "departures", lambda prev, cur, watched=None: [cand, {**cand, "apollo_id": "y", "domain": "acme.com", "company": "Acme"}])
    monkeypatch.setattr(p1, "_ladder", lambda domain, cfg, call, budget, known=None, left_title=None: (cfg["leader_titles"], "100"))
    dates = {"betalabs.com": "2026-08-01", "acme.com": "2026-12-01"}  # 144 days and 22 days before TODAY
    monkeypatch.setattr(p1.watch, "confirm", lambda c, call, budget: {"left_name": "X", "linkedin_url": None, "now_company": "NewCo", "now_title": "", "left_date": dates[c["domain"]]})
    out = p1.find({**CFG, "skip": set(), "max_departure_days": 60}, fake, Budget(1), TODAY)
    assert [t["domain"] for t in out] == ["acme.com"] and out[0]["signal_date"] == "2026-12-01" and "left on 2026-12-01" in out[0]["signal"]
