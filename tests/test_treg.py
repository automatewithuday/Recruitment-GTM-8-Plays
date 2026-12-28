"""The treg wrapper against a faked `treg --json call`."""
import json
import subprocess

import pytest

from hiring_signals import treg


class R:
    def __init__(self, stdout="", stderr="", rc=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, rc


def _line(result, status=200, micro=4000, call_id="c1"):
    return json.dumps({"result": result, "_treg": {"http_status": status, "call_id": call_id, "charged_micro": micro}})


def test_parses_json_line_and_charge(monkeypatch):
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (seen.append(argv), R(_line({"output": {"email": "a@b.com"}, "_treg": {"route_variant": "pro"}})))[1])
    data, usd = treg.call("treg.people.email.find", body={"domain": "b.com", "full_name": "A B"}, headers={"X-Treg-Route-Max-Cost": 0.05})
    assert data["output"]["email"] == "a@b.com" and usd == 0.004
    assert seen[0][:3] == ["treg", "--json", "call"] and "X-Treg-Route-Max-Cost: 0.05" in seen[0]
    assert treg.last_call_id == "c1"
    key = [h for h in seen[0] if h.startswith("Idempotency-Key: ")]
    assert len(key) == 1 and len(key[0].split(": ")[1]) == 32


def test_free_tier_first_then_paid_when_quota_is_out(monkeypatch):
    calls = []

    def run(argv, **k):
        calls.append(argv[3])
        if argv[3].endswith(":free"):
            return R(_line({"detail": {"error": "sponsored_refused", "message": "No more free calls until 00:00 UTC"}}, status=429, micro=0), rc=1)
        return R(_line({"output": {"people": []}}, micro=2000))

    monkeypatch.setattr(subprocess, "run", run)
    data, usd = treg.call("treg.people.search:flash", body={"company_domain": "x.com", "title": "CTO", "limit": 3}, headers={"X-Treg-Route-Max-Cost": 0.02})
    assert calls == ["treg.people.search:free", "treg.people.search:flash"] and usd == 0.002


def test_free_tier_answers_at_zero(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (calls.append(argv[3]), R(_line({"output": {"employees": "51-200"}}, micro=0)))[1])
    assert treg.call("treg.companies.enrich:flash", body={"domain": "x.com"}) == ({"output": {"employees": "51-200"}}, 0.0)
    assert calls == ["treg.companies.enrich:free"]


def test_free_job_detail_404_is_not_retried_paid(monkeypatch):
    calls = []

    def run(argv, **k):
        calls.append(argv[3])
        return R(_line({"detail": {"error": "not_found", "message": "job not found"}}, status=404, micro=0), rc=1)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(treg.TregError, match="404"):
        treg.call("harvestapi.linkedin.job.get", params={"jobId": "1"})
    assert calls == ["harvestapi.linkedin.job.get:free"]  # a gone posting is gone on the paid route too: one call, $0


def test_free_tier_skipped_with_verify_header_big_pages_and_unlisted_tools(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (calls.append(argv[3]), R(_line({"output": {}}, micro=1000)))[1])
    treg.call("treg.people.email.find:flash", body={"domain": "x.com", "full_name": "A B"}, headers={"X-Treg-Route-Verify": "true"})
    treg.call("treg.people.search:flash", body={"q": "engineers", "limit": 100})
    treg.call("hirebase.jobs.search", params={"q": "x"})
    assert calls == ["treg.people.email.find:flash", "treg.people.search:flash", "hirebase.jobs.search"]


def test_idempotency_key_stable_for_same_body_and_differs_otherwise():
    a = treg._key("treg.people.search", None, {"company_domain": "x.com", "title": "CTO"})
    b = treg._key("treg.people.search", None, {"title": "CTO", "company_domain": "x.com"})
    c = treg._key("treg.people.search:flash", None, {"title": "CTO", "company_domain": "x.com"})
    assert a == b != c


def test_timeout_retries_once_with_same_argv(monkeypatch):
    calls = []

    def run(argv, **k):
        calls.append(argv)
        return R("", "read Timeout", 1) if len(calls) == 1 else R(_line({"ok": 1}, micro=0))

    monkeypatch.setattr(subprocess, "run", run)
    assert treg.call("treg.companies.jobs", body={"domain": "x.com"}) == ({"ok": 1}, 0.0)
    assert len(calls) == 2 and calls[0] == calls[1]


def test_treg_refusal_raises_with_message(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: R(_line({"error": "route_max_cost", "message": "ceiling 0.02 too low"}, status=402, micro=0), rc=1))
    with pytest.raises(treg.TregError, match="402 ceiling 0.02 too low"):
        treg.call("treg.people.search", body={"q": "x"})


def test_old_cli_without_json_raises(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: R('{"output": {}}', "treg: charged $0.004"))
    with pytest.raises(treg.TregError, match="treg update"):
        treg.call("treg.people.search", body={"q": "x"})


def test_caller_idempotency_key_wins(monkeypatch):
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (seen.append(argv), R(_line({"output": {}})))[1])
    treg.call("treg.people.search", body={"company_domain": "a.com"}, headers={"Idempotency-Key": "mine"})
    keys = [h for h in seen[0] if h.startswith("Idempotency-Key: ")]
    assert keys == ["Idempotency-Key: mine"]


def test_a_new_day_sends_a_new_key(monkeypatch):
    """treg replays an identical call for 24 hours: a daily run got the day before's listings (2026-12-28)."""
    from datetime import date

    class Day(date):
        now = date(2026, 12, 27)
        @classmethod
        def today(cls):
            return cls.now
    monkeypatch.setattr(treg, "date", Day, raising=False)
    first = treg._key("t", None, {"a": 1})
    assert treg._key("t", None, {"a": 1}) == first  # same day: a retry still replays free
    Day.now = date(2026, 12, 28)
    assert treg._key("t", None, {"a": 1}) != first
