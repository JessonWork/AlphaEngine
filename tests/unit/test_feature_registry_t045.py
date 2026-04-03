"""T-045: FeatureDefinition 注册表与 manifest hash。"""
from __future__ import annotations

import json

import pytest

from core.analysis.features import (
    BUILTIN_FEATURE_DEFINITIONS,
    FeatureDefinition,
    builtin_definitions_subset,
    feature_manifest_hash,
    load_feature_definitions,
    signal_feature_provenance,
)
from core.analysis.features.registry import builtin_feature_registry_dict


def test_builtin_hash_stable():
    h = feature_manifest_hash(BUILTIN_FEATURE_DEFINITIONS)
    assert len(h) == 64
    assert h == feature_manifest_hash(BUILTIN_FEATURE_DEFINITIONS)


def test_order_independent():
    a = FeatureDefinition("z", "1", "m:a", ())
    b = FeatureDefinition("a", "1", "m:b", ())
    h1 = feature_manifest_hash([a, b])
    h2 = feature_manifest_hash([b, a])
    assert h1 == h2


def test_rejects_duplicate():
    d = FeatureDefinition("x", "1", "ref", ())
    with pytest.raises(ValueError, match="duplicate"):
        feature_manifest_hash([d, d])


def test_builtin_definitions_subset_order():
    a, b = BUILTIN_FEATURE_DEFINITIONS[0], BUILTIN_FEATURE_DEFINITIONS[1]
    got = builtin_definitions_subset(b.feature_id, a.feature_id)
    assert got == (a, b)


def test_signal_provenance_empty_applied_not_matching_full_builtin():
    p = signal_feature_provenance(pipeline_segment="test", applied=())
    reg = builtin_feature_registry_dict()
    assert p["feature_manifest_applied_count"] == 0
    assert p["feature_manifest_matches_builtin"] is False
    assert p["feature_manifest_builtin_hash"] == reg["feature_manifest_hash"]


def test_signal_provenance_full_applied_matches_builtin():
    p = signal_feature_provenance(
        pipeline_segment="test",
        applied=BUILTIN_FEATURE_DEFINITIONS,
    )
    reg = builtin_feature_registry_dict()
    assert p["feature_manifest_matches_builtin"] is True
    assert p["feature_manifest_applied_hash"] == reg["feature_manifest_hash"]


def test_load_from_json(tmp_path):
    path = tmp_path / "feat.json"
    path.write_text(
        json.dumps(
            [
                {
                    "feature_id": "f1",
                    "version": "2",
                    "sql_or_module_ref": "pkg:F1",
                    "deps": ["raw.a"],
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    defs = load_feature_definitions(path)
    assert len(defs) == 1
    assert defs[0].feature_id == "f1"
    assert defs[0].deps == ("raw.a",)
