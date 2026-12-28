"""What a run prints: enough to write the owner's reply without opening code, CSV or JSON."""
from datetime import date
from pathlib import Path

import pytest

from hiring_signals import cli, companies, treg
from hiring_signals.budget import Budget, BudgetExceeded
from hiring_signals.plays import p1_empty_seat as p1, p7_talent_map as p7


def test_growth_list_settles_to_the_charge(monkeypatch):
    monkeypatch.setattr(companies.config, "provider", lambda cfg, name: {})
    for usd in (0.0, 0.019, 0.038):
        b = Budget(1)
        companies.growth_list({"growth_pct": 10}, lambda *a, **k: ({"leads": []}, usd), b)
        assert abs(b.spent - usd) < 1e-9


def test_unmangle_only_touches_mangled_text():
    assert companies.unmangle("Rust Engineer â€” Core") == "Rust Engineer — Core"
    for same in ("Café Lead", "Engineer — Core", "SRE", "", "東京 Engineer"):
        assert companies.unmangle(same) == same
    assert companies.unmangle(None) == ""


def test_play1_says_what_it_checked(monkeypatch, capsys):
    monkeypatch.setattr(p1.watch, "snapshots", lambda: [Path("leaders-2026-12-16.csv"), Path("leaders-2026-12-23.csv")])
    monkeypatch.setattr(p1.watch, "read_csv", lambda p: [])
    monkeypatch.setattr(p1.watch, "departures", lambda *a, **k: [{"apollo_id": str(i), "first_name": f"N{i}", "title": "CTO", "company": f"C{i}", "domain": f"c{i}.com"} for i in range(5)])
    monkeypatch.setattr(p1.watch, "CONFIRM_USD", 0.026)
    answers = iter([{"person": {"name": "Nia Full", "title": "CTO", "organization": {"primary_domain": "c0.com"}}}, {}, {}])
    call = lambda *a, **k: (next(answers), 0.0)
    assert p1.find({"max_companies": 1, "leader_titles": ["CTO"], "skip": {"c4.com"}}, call, Budget(1), date(2026, 12, 23)) == []
    out = capsys.readouterr().out
    assert out.startswith("4 leaders") and "3 looked up" in out and "C0: Nia Full, CTO: still there today" in out and "C1: Apollo has no answer: unknown" in out and "1 not looked up" in out


def test_play7_report(capsys):
    row = lambda n, s, a="": {"name": n, "title": "SWE", "score": s, "reason": f"why {n}", "linkedin_url": f"in/{n}", "agreed": a}
    p7.report({"limit": 20}, [row("Old", 9, "yes")], [row("Top", 8), row("Near", 6), row("Far", 1)], [row("Top", 8)], 7)
    out = capsys.readouterr().out
    assert "1. Top" in out and "why Top" in out and "- Near" in out and "Far" not in out
    assert "3 new" in out and "1 scored 7 or more, 1 added" in out and "2 people, 1 agreed" in out


def test_off_domain_row_says_whose_site_it_is(monkeypatch):
    row = {"company": "Acme", "domain": "acme.com", "email": "a@acmecorp.com", "email_verified": "off_domain", "flags": "off_domain"}
    monkeypatch.setattr(companies, "site", lambda d: ("acme.com", "Acme"))
    assert "acmecorp.com: redirects to acme.com" in cli.review([row], [])
    monkeypatch.setattr(companies, "site", lambda d: ("acmecorp.com", "Acme Capital"))
    assert "another site, titled 'Acme Capital'" in cli.review([row], [])
    monkeypatch.setattr(companies, "site", lambda d: (_ for _ in ()).throw(AssertionError("no lookup for a clean row")))
    assert "email at" not in cli.review([{**row, "flags": "", "email_verified": "valid"}], [])


def test_a_capped_run_still_prints_its_rows(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    def stop(*a, **k):
        e = BudgetExceeded("budget 0.10 USD reached")
        e.rows = [{"company": "Acme", "domain": "acme.com", "flags": "budget"}]
        raise e
    monkeypatch.setattr(cli.runner, "run", stop)
    monkeypatch.setattr(cli.config, "for_play", lambda cfg, n: {"slug": "x", "function": "eng", "max_companies": 1, "contact_titles": [], "executive_titles": []})
    monkeypatch.setattr(cli, "_estimate", lambda *a: 0.1)
    args = type("A", (), {"max": None, "companies": None, "budget": 0.1, "yes": True})()
    assert cli.run_one(4, args, {}) == 2
    assert "Acme" in (out := capsys.readouterr().out) and "a rerun today finishes it" in out


@pytest.mark.parametrize("notes,shown", [({"strict_filtered": {"removed": 0, "kept": 3}}, False), ({"strict_filtered": {"removed": 2}}, True), ({"ignored_filters": ["location"]}, True)])
def test_only_notes_that_say_something_are_printed(monkeypatch, capsys, tmp_path, notes, shown):
    import json
    monkeypatch.chdir(tmp_path)
    out = json.dumps({"result": {"output": {}, "_treg": notes}, "_treg": {"http_status": 200, "charged_micro": 0}})
    treg._parse("t", out, type("R", (), {"returncode": 0, "stderr": ""})(), 0)
    assert bool(capsys.readouterr().err) is shown


def test_the_owner_sees_who_the_opener_offers_and_the_csv_does_not(tmp_path, monkeypatch):
    from hiring_signals import runner, spine
    bench = tmp_path / "c.csv"
    bench.write_text("name,title,company,location,linkedin_url,role,years_in_role,score,reason,agreed\nAnn Lee,SWE,Acme,Austin,in/ann,backend engineer,3,9,Go,yes\n")
    cfg = {"candidates_file": str(bench), "talent_role": "backend engineer", "offer_with_candidates": "", "offer_without": "", "opener": "I know {candidate}"}
    row = runner._finish({"flags": [], "company": "X", "role": "backend engineer"}, cfg)
    assert "Ann Lee, Acme, in/ann" in cli.review([row], []) and "Ann" not in row["opener"]
    spine.write_csv(tmp_path / "p.csv", [row])
    assert "Ann" not in (tmp_path / "p.csv").read_text()
    assert "candidate_who" not in runner._finish({"flags": [], "role": "backend engineer"}, {**cfg, "opener": "{offer}"})
