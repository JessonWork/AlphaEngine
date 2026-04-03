from core.risk.intent.intent_fsm import (
    normalize_intent_state,
    resolve_transition,
)


def test_intent_happy_path():
    assert resolve_transition("draft", "submit_for_confirm") == "risk_review"
    assert resolve_transition("risk_review", "confirm") == "approved"
    assert normalize_intent_state("pending_confirm") == "risk_review"
    assert normalize_intent_state("confirmed") == "approved"


def test_intent_cancel():
    assert resolve_transition("risk_review", "cancel") == "canceled"


def test_intent_execution_phases():
    assert resolve_transition("approved", "mark_execution_planned") == "execution_planned"
    assert resolve_transition("execution_planned", "start_execution") == "executing"
    assert resolve_transition("executing", "finish_execution") == "finished"
