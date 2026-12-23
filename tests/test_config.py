"""campaign.json loading: the icp block is required and must name who the agency places."""
import json
from pathlib import Path

import pytest

from hiring_signals import config

EXAMPLE = Path(__file__).parent.parent / "campaign.example.json"


def test_example_loads_with_icp():
    cfg = config.load(EXAMPLE)
    assert "engineers" in config.icp_line(cfg)


def test_missing_or_empty_icp_refused(tmp_path):
    cfg = json.loads(EXAMPLE.read_text())
    del cfg["icp"]
    p = tmp_path / "c.json"
    p.write_text(json.dumps(cfg))
    with pytest.raises(SystemExit, match="icp.*setup"):
        config.load(p)
    cfg["icp"] = {"who_we_place": "  "}
    p.write_text(json.dumps(cfg))
    with pytest.raises(SystemExit, match="who_we_place"):
        config.load(p)
