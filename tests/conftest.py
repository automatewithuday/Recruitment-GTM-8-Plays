import pytest

from hiring_signals import log


@pytest.fixture(autouse=True)
def _log_to_tmp(tmp_path, monkeypatch):
    """Tests never append to the repo's runs/log.jsonl."""
    monkeypatch.setattr(log, "LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(log, "_ctx", {})
