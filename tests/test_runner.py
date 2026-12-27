"""The shared loop: failed rows are retried, a provider error never loses the targets already found, the cli survives one."""
import argparse
import csv
import json
from pathlib import Path
from types import SimpleNamespace

from hiring_signals import cli, log, runner
from hiring_signals.budget import Budget
from hiring_signals.treg import TregError
from test_plays import ALL, TODAY, cfg, fake


def _plays_csv(root: Path, rows: list[tuple[str, str]]) -> None:
    p = root / "x" / "plays.csv"
    p.parent.mkdir(parents=True)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["domain", "flags"])
        w.writeheader()
        w.writerows({"domain": d, "flags": fl} for d, fl in rows)


def test_pitched_domains_skips_retryable_rows(tmp_path):
    _plays_csv(tmp_path, [("err.com", "error"), ("cap.com", "budget;no_email"), ("ok.com", ""), ("nomail.com", "no_email")])
    assert runner.pitched_domains(root=tmp_path) == {"ok.com", "nomail.com"}


def _play(targets, check=None):
    return SimpleNamespace(NAME="t", FALLBACK=True, find=lambda cfg, call, budget, today: targets,
                           check=check or (lambda d, cfg, call, budget, today: {"company": d, "domain": d, "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": ""}))


def test_budget_row_is_retried_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = cfg(4)
    t = {"company": "Descr", "domain": "descr.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "x"}
    run_dir = Path(f"runs/{c['slug']}-p4-{TODAY:%Y-%m-%d}")
    run_dir.mkdir(parents=True)
    (run_dir / "targets.json").write_text(json.dumps([t]))
    (run_dir / "rows.json").write_text(json.dumps([{**t, "play": 4, "flags": "budget", "opener": "", "candidates_ready": 0, "candidates": ""}]))
    rows = runner.run(_play([t]), c, Budget(1), fake, TODAY)
    assert [r["domain"] for r in rows] == ["descr.com"] and "budget" not in rows[0]["flags"] and rows[0]["email"] == "x@descr.com"


def test_own_list_continues_after_treg_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def check(d, cfg, call, budget, today):
        if d == "bad.com":
            raise TregError("hirebase.jobs.search: 503 down")
        return {"company": d, "domain": d, "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": ""}
    rows = runner.run(_play([], check), cfg(4), Budget(1), fake, TODAY, companies=["bad.com", "good.com", "fine.com"])
    assert [r["domain"] for r in rows] == ["good.com", "fine.com"]
    errs = log.read(kinds=("discovery_error",))
    assert len(errs) == 1 and errs[0]["domain"] == "bad.com" and "503" in errs[0]["error"]


def test_week_continues_after_treg_error(monkeypatch, capsys):
    def boom(*a, **k):
        raise TregError("treg.people.search:flash: 502 bad gateway")
    monkeypatch.setattr(runner, "run", boom)
    a = argparse.Namespace(budget=1.0, yes=True, max=None, companies=None)
    assert cli.run_one(4, a, ALL, call=fake, today=TODAY) == 2
    assert "stopped: treg.people.search" in capsys.readouterr().err
    assert log.read(kinds=("run",))[-1]["stopped"] == "error"


def test_finish_blank_role_counts_only_talent_role(tmp_path):
    cand = tmp_path / "candidates.csv"
    cand.write_text("name,title,company,role,years_in_role,score,reason,agreed\n"
                    "G,GRC Architect,R,ServiceNow GRC Architect,12,9,fits,yes\n"
                    "B,Backend Engineer,X,backend engineer,4,8,go,yes\n")
    c = {**cfg(2), "candidates_file": str(cand)}
    row = runner._finish({"play": 2, "flags": [], "domain": "d.com", "company": "D", "role": ""}, c)
    assert row["candidates_ready"] == 1 and row["candidates"].startswith("4y · Backend Engineer")


def test_anonymised_redacts_company_and_name():
    r = {"name": "Ann Example", "company": "Teleport", "title": "Senior Backend Engineer at Teleport", "years_in_role": "2.3",
         "reason": "Ann Example has run Go services at Teleport since 2024"}
    out = runner.anonymised(r)
    assert "Teleport" not in out and "Ann" not in out and out.startswith("2.3y · Senior Backend Engineer")


def test_estimate_play2_has_no_ladder():
    from hiring_signals import spine
    from hiring_signals.plays import p2_new_boss as p2, p5_missing_recruiter as p5
    c = cfg(2)
    per = 2 * spine.EMAIL_CAP + (spine.PHONE_CAP if c.get("phones_on_best") else 0)
    assert abs(cli._estimate(p2, c, None) - (p2.estimate(c) + c["max_companies"] * per)) < 1e-9
    c5 = cfg(5)
    per5 = spine.PERSON_CAP * len(c5["executive_titles"]) + 2 * spine.EMAIL_CAP + (spine.PHONE_CAP if c5.get("phones_on_best") else 0)
    assert abs(cli._estimate(p5, c5, None) - (p5.estimate(c5) + c5["max_companies"] * per5)) < 1e-9


def test_estimate_own_list_scales_with_domains():
    from hiring_signals.plays import p3_quiet_hiring as p3
    c = cfg(3)
    assert abs((cli._estimate(p3, c, 100) - cli._estimate(p3, c, None)) - (100 * p3.OWN_USD - p3.estimate(c))) < 1e-9  # own lists are priced per domain


def test_catch_all_email_is_flagged(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def call(tool, params=None, body=None, headers=None):
        if tool.split(":")[0] == "treg.people.email.find":
            return {"output": {"email": "x@d.com"}, "_treg": {"verification": {"verdict": "catch_all"}}}, 0.004
        return fake(tool, params, body, headers)
    t = {"company": "D", "domain": "d.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "x"}
    rows = runner.run(_play([t]), cfg(4), Budget(1), call, TODAY)
    assert rows[0]["email_verified"] == "catch_all" and "catch_all" in rows[0]["flags"] and not rows[0].get("phone")


# --- final review fix pass ---

def test_incomplete_discovery_is_not_cached(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = {"find": 0}
    t = {"company": "D", "domain": "d.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "x"}

    def find(cfg, call, budget, today):
        calls["find"] += 1
        budget.mark("error")  # one company skipped on a provider error
        return [t]
    play = SimpleNamespace(NAME="t", FALLBACK=True, find=find, check=None)
    rows = runner.run(play, cfg(4), Budget(1), fake, TODAY)
    assert [r["domain"] for r in rows] == ["d.com"]
    assert not Path(f"runs/{cfg(4)['slug']}-p4-{TODAY:%Y-%m-%d}/targets.json").exists()
    assert log.read(kinds=("discovery_incomplete",))[0]["reason"] == "error"
    runner.run(play, cfg(4), Budget(1), fake, TODAY)
    assert calls["find"] == 2  # a same-day rerun discovers again; d.com is already pitched, so it is not written twice
    assert len(list(csv.DictReader(open(f"runs/{cfg(4)['slug']}-p4-{TODAY:%Y-%m-%d}/plays.csv")))) == 1


def test_own_list_budget_stop_keeps_targets(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from hiring_signals.budget import BudgetExceeded

    def check(d, cfg, call, budget, today):
        if d == "c.com":
            raise BudgetExceeded("cap")
        return {"company": d, "domain": d, "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": ""}
    import pytest
    with pytest.raises(BudgetExceeded):  # the row loop then runs out on a.com
        runner.run(_play([], check), cfg(4), Budget(0.0), fake, TODAY, companies=["a.com", "b.com", "c.com"])
    rows = list(csv.DictReader(open(f"runs/{cfg(4)['slug']}-p4-{TODAY:%Y-%m-%d}/plays.csv")))
    assert [r["domain"] for r in rows] == ["a.com"] and "budget" in rows[0]["flags"]


def test_redact_keeps_words_and_strips_legal_suffix():
    r = {"name": "Ed Li", "company": "Teleport, Inc.", "title": "Staff Engineer", "years_in_role": "5",
         "reason": "Ed Li led scaled Google Cloud and Django at Teleport since 2024; AI maintained"}
    out = runner.anonymised(r)
    assert "Teleport" not in out and "Ed Li" not in out
    assert "led scaled Google Cloud and Django" in out and "maintained" in out


def test_import_shortlist_refuses_damaged_bench(tmp_path):
    import pytest
    src = tmp_path / "s.csv"
    src.write_text("tier,full_name,current_title,company,location,linkedin_url,stack_years,fit_reasoning\nStrong Fit,Ann,Architect,X,Pune,https://linkedin.com/in/ann,10,fits\n")
    bad = tmp_path / "bench.csv"
    bad.write_text("name;title;company;location;linkedin_url;role;years_in_role;score;reason;agreed\nCy;Eng;Z;Austin;u;GRC;5;7;ok;yes\n")
    with pytest.raises(SystemExit):
        runner.import_shortlist(str(src), "GRC", str(bad))
    assert bad.read_text().startswith("name;title")  # untouched
    bom = tmp_path / "bom.csv"
    bom.write_bytes(("\ufeff" + ",".join(runner.CANDIDATE_COLUMNS) + "\nCy,Eng,Z,Austin,https://linkedin.com/in/cy,GRC,5,7,ok,yes\n").encode())
    assert runner.candidates({"candidates_file": str(bom)}, "GRC")[0]["name"] == "Cy"
    assert runner.import_shortlist(str(src), "GRC", str(bom)) == 1
    rows = list(csv.DictReader(bom.open(encoding="utf-8-sig")))
    assert [r["name"] for r in rows] == ["Cy", "Ann"] and rows[1]["score"] == "9"


def test_phone_error_is_not_retryable(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def call(tool, params=None, body=None, headers=None):
        if tool.split(":")[0] == "treg.people.phone.find":
            raise TregError("treg.people.phone.find:flash: 502")
        return fake(tool, params, body, headers)
    t = {"company": "D", "domain": "d.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "x"}
    rows = runner.run(_play([t]), {**cfg(4), "phones_on_best": True}, Budget(1), call, TODAY)
    assert rows[0]["email"] == "x@d.com" and "phone_error" in rows[0]["flags"] and not runner.retryable(rows[0])


def test_week_mon_continues_when_snapshot_fails(monkeypatch, capsys):
    ran = []

    def refuse(*a, **k):
        raise SystemExit("watch: Apollo answered 0 leaders")
    monkeypatch.setattr(cli, "run_watch", refuse)
    monkeypatch.setattr(cli, "run_one", lambda n, *a, **k: ran.append(n) or 0)
    assert cli.main(["week", "mon", "campaign.example.json", "--budget", "1", "--yes"]) == 0
    assert ran == [1, 2] and "snapshot" in capsys.readouterr().err


# --- picks 9w 9x: misses retry after a window, rejects are cached ---

def test_no_contact_rows_retry_after_the_window(tmp_path):
    from datetime import date, timedelta
    today = date(2026, 12, 27)
    rows = {f"x-p4-{today - timedelta(days=45):%Y-%m-%d}": ("old-miss.com", "no_email"),
            f"x-p4-{today - timedelta(days=5):%Y-%m-%d}": ("fresh-miss.com", "no_contact"),
            f"x-p4-{today - timedelta(days=90):%Y-%m-%d}": ("pitched.com", "")}
    for folder, (d, fl) in rows.items():
        p = tmp_path / folder / "plays.csv"
        p.parent.mkdir(parents=True)
        p.write_text(f"domain,flags\n{d},{fl}\n")
    assert runner.pitched_domains(root=tmp_path, retry_after_days=30, today=today) == {"fresh-miss.com", "pitched.com"}
    assert runner.pitched_domains(root=tmp_path) == {"old-miss.com", "fresh-miss.com", "pitched.com"}  # no window: a miss is final


def test_rejects_are_cached_per_play_for_reject_days(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from datetime import date
    runner.reject("a.com", 3, date(2026, 10, 1))
    runner.reject("b.com", 3, date(2026, 12, 20))
    runner.reject("b.com", 8, date(2026, 12, 20))
    assert runner.rejects(3, 60, date(2026, 12, 27)) == {"b.com"}  # a.com's rejection is 87 days old
    assert runner.rejects(8, 60, date(2026, 12, 27)) == {"b.com"} and runner.rejects(5, 60, date(2026, 12, 27)) == set()
    assert Path("runs/rejects.csv").read_text().startswith("domain,play,date\n")
