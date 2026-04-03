"""Assurance 留痕与 H-2 payload 约定（自 `core/harness` 迁入，与 `harness.runtime` 并列子包）。"""
from .assurance import HARNESS_TRACE_KINDS, normalize_harness_trace_kind
from .replay_payload import (
    HARNESS_PAYLOAD_OPTIONAL_KEYS,
    harness_replay_simulation_require_input_ref,
    merge_top_level_harness_fields_into_payload,
    validate_replay_simulation_payload_if_strict,
)

__all__ = [
    "HARNESS_PAYLOAD_OPTIONAL_KEYS",
    "HARNESS_TRACE_KINDS",
    "normalize_harness_trace_kind",
    "harness_replay_simulation_require_input_ref",
    "merge_top_level_harness_fields_into_payload",
    "validate_replay_simulation_payload_if_strict",
]
