"""log.py and the `tools` report: every treg call and failure leaves a line, and the report reads it back."""
import json

from hiring_signals import llm, log, tools, treg


def test_event_carries_context_and_reads_back():
    log.context(play=4, slug="acme")
    log.event("call", tool="hirebase.jobs.search", usd=0.0875, status=200, ms=812)
    log.event("row_error", domain="x.com", error="boom")
    lines = [json.loads(l) for l in log.LOG.read_text().splitlines()]
    assert lines[0]["play"] == 4 and lines[0]["slug"] == "acme" and lines[0]["kind"] == "call"
    assert log.read(kinds=("row_error",))[0]["domain"] == "x.com"
    assert log.read(since="2099-01-01") == []


def test_treg_call_logs_success_and_error(monkeypatch):
    class R:
        def __init__(self, out, code=0):
            self.stdout, self.stderr, self.returncode = out, "", code
    outs = iter([R(json.dumps({"result": {"jobs": []}, "_treg": {"http_status": 200, "call_id": "c1", "charged_micro": 1750}})),
                 R(json.dumps({"result": {"message": "route_max_cost"}, "_treg": {"http_status": 402, "call_id": "c2", "charged_micro": 0}}))])
    monkeypatch.setattr(treg.subprocess, "run", lambda *a, **k: next(outs))
    data, usd = treg.call("hirebase.jobs.search", body={"limit": 1})
    assert usd == 0.00175
    try:
        treg.call("treg.companies.jobs", body={"limit": 3})
        assert False, "402 must raise"
    except treg.TregError:
        pass
    kinds = [(e["kind"], e["tool"], e.get("call_id")) for e in log.read()]
    assert kinds == [("call", "hirebase.jobs.search", "c1"), ("error", "treg.companies.jobs", "c2")]


def test_llm_failure_is_logged_not_raised():
    def boom(prompt):
        raise RuntimeError("claude -p failed: not on PATH")
    assert llm.skills(["a description"], fn=boom) == [""]
    errs = log.read(kinds=("error",))
    assert len(errs) == 1 and "not on PATH" in errs[0]["error"] and errs[0]["tool"].startswith("claude -p")


def test_tools_summary_groups_and_flags_drift(tmp_path, monkeypatch):
    log.context(play=4, slug="acme")
    log.event("call", tool="hirebase.jobs.search", usd=0.0875, status=200, ms=800)
    log.event("call", tool="treg.people.search:flash", usd=0.002, status=200, ms=1200)
    log.context(play=8)
    log.event("call", tool="treg.people.search:flash", usd=0.0, status=200, ms=900)
    log.event("error", tool="mystery.tool", error="422 nope", ms=300)
    d = tmp_path / "TOOLS.md"
    d.write_text("| step | `hirebase.jobs.search` | `treg.people.search:flash` | `apollo.people.enrich` | `plays.1.max_departure_days` |")
    monkeypatch.setattr(tools, "DIRECTORY", d)
    out = tools.summary()
    assert "hirebase.jobs.search" in out and "$ 0.0875" in out
    assert "4,8" in out                       # both plays used people.search
    assert "not in" in out and "mystery.tool" in out
    assert "not called" in out and "apollo.people.enrich" in out
    assert "plays.1" not in out                # a config key in a quirks cell is not a tool
    assert "mystery.tool" in tools.errors() and "422 nope" in tools.errors()


def test_tools_by_day_splits_free_and_paid():
    log.context(play=5, slug="acme")
    log.event("call", tool="treg.people.search:free", usd=0.0, status=200, ms=900)
    log.event("call", tool="treg.people.search:free", usd=0.0, status=200, ms=900)
    log.event("free_out", tool="treg.people.search", error="429 sponsored_refused")
    log.event("call", tool="treg.people.search:flash", usd=0.002, status=200, ms=900)
    out = tools.by_day()
    assert "day         paid calls" in out
    row = out.splitlines()[-1].split()
    assert row[1:] == ["1", "$", "0.0020", "2", "1"] or row[1:] == ["1", "$0.0020", "2", "1"]
    assert "free calls" in tools.summary()


def test_tools_summary_without_log(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DIRECTORY", tmp_path / "none.md")
    assert tools.summary() == "no treg calls logged yet"


def test_tools_errors_lists_discovery_errors():
    log.context(play=3)
    log.event("discovery_error", domain="a.com", error="503 down")
    assert "a.com" in tools.errors() and "discovery" in tools.errors()
