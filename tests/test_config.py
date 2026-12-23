"""campaign.json + config/icp.yaml loading: the ICP is required, filters resolve per play and per provider."""
import json
import shutil
from pathlib import Path

import pytest

from hiring_signals import config

ROOT = Path(__file__).parent.parent
EXAMPLE = ROOT / "campaign.example.json"


def test_example_loads_and_resolves_filters():
    cfg = config.load(EXAMPLE)
    assert "engineers" in config.icp_line(cfg)
    p4 = config.for_play(cfg, 4)
    assert config.provider(p4, "hirebase")["size_range"] == ["51-200", "201-500", "501-1000"]
    assert config.provider(p4, "icypeas")["headcount"] == {">": 49, "<": 1001}
    p3 = config.for_play(cfg, 3)
    assert config.provider(p3, "icypeas")["headcount"] == {">": 49, "<": 301}  # play override
    assert config.provider(p3, "icypeas")["location"] == {"include": ["United States"]}  # other dimensions kept
    assert config.provider(p3, "blitzapi")["employee_count"] == {"min": 50, "max": 1000}  # untouched provider
    bands = config.provider(p4, "contactout")["company_size"]
    assert bands == ["51_200", "201_500", "501_1000"] and all(isinstance(b, str) for b in bands)  # unquoted 51_200 is YAML for 51200


def test_missing_icp_or_empty_statement_refused(tmp_path):
    shutil.copy(EXAMPLE, tmp_path / "c.json")
    with pytest.raises(SystemExit, match="icp.example.yaml: missing"):
        config.load(tmp_path / "c.json")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "icp.example.yaml").write_text("statement: {who_we_place: ''}\nfilters: {}\n")
    with pytest.raises(SystemExit, match="who_we_place"):
        config.load(tmp_path / "c.json")


def test_in_list():
    assert config.in_list("Computer Software", ["Software"])
    assert config.in_list("Software", ["Computer Software"])
    assert not config.in_list("Retail", ["Software", "Information Technology"])
    assert config.in_list("anything", [])
