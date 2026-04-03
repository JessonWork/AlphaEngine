"""user_feedback 入库（业务闭环 SLI）。"""

import pytest


def test_feedback_insert_general(storage):
    n = storage.feedback_insert(12345, "general", "hello world")
    assert n >= 1
    n2 = storage.feedback_insert(12345, "general", "again")
    assert n2 > n


def test_feedback_insert_tagged(storage):
    n = storage.feedback_insert(999, "miss_exchange", "OKX foo")
    assert n >= 1


def test_feedback_insert_empty_body(storage):
    with pytest.raises(ValueError, match="body"):
        storage.feedback_insert(1, "general", "   ")
