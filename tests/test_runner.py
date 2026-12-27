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
    assert cli._estimate(p3, cfg(3), 100) > cli._estimate(p3, cfg(3), None) + 100 * 0.04


def test_catch_all_email_is_flagged(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def call(tool, params=None, body=None, headers=None):
        if tool.split(":")[0] == "treg.people.email.find":
            return {"output": {"email": "x@d.com"}, "_treg": {"verification": {"verdict": "catch_all"}}}, 0.004
        return fake(tool, params, body, headers)
    t = {"company": "D", "domain": "d.com", "size": "", "industries": "", "signal": "s", "signal_date": "", "evidence_url": None, "role": "x"}
    rows = runner.run(_play([t]), cfg(4), Budget(1), call, TODAY)
    assert rows[0]["email_verified"] == "catch_all" and "catch_all" in rows[0]["flags"] and not rows[0].get("phone")
