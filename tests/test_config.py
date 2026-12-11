import json

import pytest

from stucklib.config import ConfigError, load_config


def test_default_config_has_the_seven_sample_statuses(config):
    names = [s.name for s in config.statuses]
    assert names == [
        "New candidate", "Send Assessment", "Assessment Completed", "Interview Requested",
        "Interview Scheduled", "Offer Sent", "Rejected",
    ]
    assert config.threshold_days == 7
    assert config.status("rejected").closed is True
    assert config.status("Offer Sent").closed is False


def test_status_lookup_ignores_case_spaces_and_aliases(config):
    assert config.status("  interview   SCHEDULED ").name == "Interview Scheduled"
    assert config.status("New").name == "New candidate"
    assert config.status("Hired") is None


def test_custom_config_overrides_threshold_and_keeps_the_rest(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"threshold_days": 3}))
    cfg = load_config(path)
    assert cfg.threshold_days == 3
    assert cfg.status("Offer Sent") is not None


def test_per_status_threshold(tmp_path):
    base = json.loads((load_config().source_path).read_text())
    base["statuses"][5]["threshold_days"] = 2  # Offer Sent
    path = tmp_path / "c.json"
    path.write_text(json.dumps(base))
    cfg = load_config(path)
    assert cfg.status("Offer Sent").threshold_days == 2
    assert cfg.status("New candidate").threshold_days == 7


def test_broken_json_is_a_clear_error(tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{not json")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_config(path)


def test_missing_config_file_is_a_clear_error(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.json")


def test_open_status_without_action_is_rejected(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"statuses": [{"name": "New candidate", "why": "x"}]}))
    with pytest.raises(ConfigError, match="action"):
        load_config(path)
