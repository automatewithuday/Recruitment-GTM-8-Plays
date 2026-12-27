"""The route benchmark: Pro and Flash on the same domains, charges recorded per route."""
from datetime import date
from pathlib import Path

from hiring_signals import cli, config, routes
from hiring_signals.budget import Budget

TODAY = date(2026, 12, 23)
CFG = config.for_play(config.load(Path(__file__).parent.parent / "campaign.example.json"), 4)


def fake(tool, params=None, body=None, headers=None):
    flash = tool.endswith(":flash")
    if tool.startswith("treg.people.search"):
        return {"output": {"people": [{"full_name": "Ada", "title": body["title"], "linkedin_url": "https://linkedin.com/in/ada"}]}}, 0.01 if not flash else 0.002
    if tool.startswith("treg.people.email.find"):
        if flash and body["domain"] == "miss.com":
            return {"output": {}}, 0.001
        return {"output": {"email": "ada@" + body["domain"]}, "_treg": {"verification": {"verdict": "valid"}}}, 0.02 if not flash else 0.005
    raise AssertionError(tool)


def test_routes_run_and_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rows = routes.run(CFG, ["acme.com", "miss.com"], Budget(1), fake, TODAY)
    assert [(r["domain"], r["route"]) for r in rows] == [("acme.com", "pro"), ("acme.com", "flash"), ("miss.com", "pro"), ("miss.com", "flash")]
    pro, flash = routes.summary(rows)
    assert pro["valid"] == 2 and pro["usd"] == 0.06 and pro["usd_per_valid"] == 0.03
    assert flash["valid"] == 1 and abs(flash["usd"] - 0.011) < 1e-9 and abs(flash["usd_per_valid"] - 0.011) < 1e-9  # the miss is retried by name: one more $0.001 call
    assert "usd/valid" in routes.table(rows) and Path("runs/routes-2026-12-23.csv").exists()


def test_routes_cli_dry_run_and_estimate(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("mine.txt").write_text("acme.com\nmiss.com\nthird.com\n")

    class A:
        budget, yes, max, companies = 0, True, 2, "mine.txt"
    assert cli.run_routes(A, config.load(Path(__file__).parent.parent / "campaign.example.json"), fake, TODAY) == 0
    out = capsys.readouterr().out
    assert "2 domains" in out and f"${routes.estimate(CFG, 2):.2f}" in out and "dry run" in out


def test_routes_salt_idempotency_key(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    keys = []

    def spy(tool, params=None, body=None, headers=None):
        keys.append(headers["Idempotency-Key"])
        return fake(tool, params, body, headers)
    routes.run(CFG, ["acme.com"], Budget(1), spy, TODAY)
    from hiring_signals.treg import _key
    assert keys and _key("treg.people.search", None, {"company_domain": "acme.com", "title": CFG["contact_titles"][0], "limit": 3}) not in keys
