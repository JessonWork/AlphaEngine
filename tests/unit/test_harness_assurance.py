"""harness.verification.assurance — trace_kind 规范。"""
from __future__ import annotations

import pytest

from harness.verification.assurance import (
    HARNESS_TRACE_KINDS,
    normalize_harness_trace_kind,
)


def test_normalize_harness_trace_kind_ok():
    for k in HARNESS_TRACE_KINDS:
        assert normalize_harness_trace_kind(k) == k
        assert normalize_harness_trace_kind(f"  {k.upper()}  ") == k


def test_normalize_harness_trace_kind_rejects():
    with pytest.raises(ValueError, match="trace_kind"):
        normalize_harness_trace_kind("")
    with pytest.raises(ValueError, match="trace_kind"):
        normalize_harness_trace_kind("replay_extra")
    with pytest.raises(ValueError, match="trace_kind"):
        normalize_harness_trace_kind("bogus")
