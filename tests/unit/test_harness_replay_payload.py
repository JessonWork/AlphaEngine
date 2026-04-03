"""盒 3：Harness payload 归并与建议键（replay/simulation 规范）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.verification.replay_payload import (
    HARNESS_PAYLOAD_OPTIONAL_KEYS,
    harness_replay_simulation_require_input_ref,
    merge_top_level_harness_fields_into_payload,
    validate_replay_simulation_payload_if_strict,
)


def _scenario_examples_dir() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "harness"
        / "assurance"
        / "scenarios"
        / "examples"
    )


def test_merge_top_level_does_not_overwrite_payload():
    base = {"scenario_id": "in_payload", "input_ref": "pack:v1"}
    out = merge_top_level_harness_fields_into_payload(
        base,
        scenario_id="top_ignored",
        input_ref="top_ignored",
        case_version="  ver1 ",
    )
    assert out["scenario_id"] == "in_payload"
    assert out["input_ref"] == "pack:v1"
    assert out["case_version"] == "ver1"


def test_merge_inserts_from_top_level_when_missing():
    out = merge_top_level_harness_fields_into_payload(
        {},
        scenario_id="scn",
        input_ref="blob:abc",
        notes=" ok ",
    )
    assert out == {
        "scenario_id": "scn",
        "input_ref": "blob:abc",
        "notes": "ok",
    }


def test_optional_keys_documentation_covers_merge_fields():
    assert "scenario_id" in HARNESS_PAYLOAD_OPTIONAL_KEYS
    assert "input_ref" in HARNESS_PAYLOAD_OPTIONAL_KEYS
    assert "checks" in HARNESS_PAYLOAD_OPTIONAL_KEYS


def test_strict_input_ref_skipped_when_env_off(monkeypatch):
    monkeypatch.delenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", raising=False)
    assert not harness_replay_simulation_require_input_ref()
    validate_replay_simulation_payload_if_strict("replay", {})


def test_strict_input_ref_enforced_when_env_on(monkeypatch):
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    assert harness_replay_simulation_require_input_ref()
    with pytest.raises(ValueError, match="input_ref"):
        validate_replay_simulation_payload_if_strict("replay", {})
    validate_replay_simulation_payload_if_strict(
        "replay", {"input_ref": "fixture://x"}
    )
    validate_replay_simulation_payload_if_strict("risk_check", {})


def test_strict_ignores_simulation_with_ref(monkeypatch):
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    validate_replay_simulation_payload_if_strict(
        "simulation", {"input_ref": "snap:1"}
    )


@pytest.mark.parametrize(
    ("filename", "trace_kind"),
    [
        ("replay_listing_flow.min.json", "replay"),
        ("simulation_listing_flow.min.json", "simulation"),
    ],
)
def test_assurance_min_json_satisfies_strict_input_ref(
    monkeypatch, filename: str, trace_kind: str
):
    """场景库 `*.min.json` 作为 payload 时与 strict `input_ref` 门禁一致。"""
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    path = _scenario_examples_dir() / filename
    assert path.is_file(), path
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_replay_simulation_payload_if_strict(trace_kind, payload)


def test_assurance_risk_check_min_json_skips_input_ref_rule(monkeypatch):
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    path = _scenario_examples_dir() / "risk_check_listing.min.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_replay_simulation_payload_if_strict("risk_check", payload)


def test_assurance_min_json_merge_top_level_preserves_payload_keys():
    """与 API 归并行为一致：顶层仅补缺，不覆盖 min 内已有键。"""
    replay_min = json.loads(
        (
            _scenario_examples_dir() / "replay_listing_flow.min.json"
        ).read_text(encoding="utf-8")
    )
    out = merge_top_level_harness_fields_into_payload(
        replay_min,
        scenario_id="top_should_not_replace",
        input_ref="top_should_not_replace",
        artifact_uri="https://audit.example/r1",
    )
    assert out["scenario_id"] == replay_min["scenario_id"]
    assert out["input_ref"] == replay_min["input_ref"]
    assert out["case_version"] == replay_min["case_version"]
    assert out["artifact_uri"] == "https://audit.example/r1"
