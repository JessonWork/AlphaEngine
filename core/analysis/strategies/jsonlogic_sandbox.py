"""受限 JSON-Logic 风格表达式沙箱（无代码执行、无 import）。T-040 / FR-T1。"""
from __future__ import annotations

from typing import Any

MAX_DEPTH = 48

_ALLOWED_UNARY = frozenset({"!"})
_ALLOWED_BINARY = frozenset(
    {"==", "!=", "<", "<=", ">", ">=", "in"}
)
_ALLOWED_NARY = frozenset({"and", "or"})
_ALLOWED_SPECIAL = frozenset({"var", "if", "cat"})


class StrategyExprError(ValueError):
    """非法算子、深度过大或形态不符。"""


def validate_rule(rule: Any, *, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        raise StrategyExprError("expression too deep")
    if isinstance(rule, (bool, int, float)) or rule is None:
        return
    if isinstance(rule, str):
        return
    if isinstance(rule, list):
        for x in rule:
            validate_rule(x, depth=depth + 1)
        return
    if not isinstance(rule, dict):
        raise StrategyExprError("rule must be object, array, or primitive")
    if len(rule) != 1:
        raise StrategyExprError("rule object must have exactly one operator key")
    op, raw = next(iter(rule.items()))
    if op not in (
        _ALLOWED_UNARY | _ALLOWED_BINARY | _ALLOWED_NARY | _ALLOWED_SPECIAL
    ):
        raise StrategyExprError(f"operator not allowed: {op!r}")

    if op == "var":
        if not isinstance(raw, str) or not raw.strip():
            raise StrategyExprError("var requires non-empty string")
        return

    if op == "!":
        if isinstance(raw, list):
            if len(raw) != 1:
                raise StrategyExprError("! expects one argument")
            validate_rule(raw[0], depth=depth + 1)
        else:
            validate_rule(raw, depth=depth + 1)
        return

    if op in _ALLOWED_BINARY:
        if not isinstance(raw, list) or len(raw) != 2:
            raise StrategyExprError(f"{op} expects two arguments")
        validate_rule(raw[0], depth=depth + 1)
        validate_rule(raw[1], depth=depth + 1)
        return

    if op in _ALLOWED_NARY:
        if not isinstance(raw, list) or not raw:
            raise StrategyExprError(f"{op} expects non-empty array")
        for x in raw:
            validate_rule(x, depth=depth + 1)
        return

    if op == "if":
        if not isinstance(raw, list) or len(raw) != 3:
            raise StrategyExprError("if expects [cond, then, else]")
        validate_rule(raw[0], depth=depth + 1)
        validate_rule(raw[1], depth=depth + 1)
        validate_rule(raw[2], depth=depth + 1)
        return

    if op == "cat":
        if not isinstance(raw, list):
            raise StrategyExprError("cat expects array of parts")
        for x in raw:
            validate_rule(x, depth=depth + 1)
        return

    raise StrategyExprError("internal validate error")


def _get_path(data: dict[str, Any], path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        part = part.strip()
        if not part:
            continue
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def eval_rule(rule: Any, data: dict[str, Any], *, depth: int = 0) -> Any:
    if depth > MAX_DEPTH:
        raise StrategyExprError("expression too deep")
    if isinstance(rule, (bool, int, float)) or rule is None:
        return rule
    if isinstance(rule, str):
        return rule
    if isinstance(rule, list):
        return [eval_rule(x, data, depth=depth + 1) for x in rule]
    if not isinstance(rule, dict):
        raise StrategyExprError("malformed rule")

    if len(rule) != 1:
        raise StrategyExprError("malformed rule")
    op, raw = next(iter(rule.items()))

    if op == "var":
        if not isinstance(raw, str):
            raise StrategyExprError("var expects string")
        return _get_path(data, raw)

    if op == "!":
        inner = raw[0] if isinstance(raw, list) and len(raw) == 1 else raw
        return not bool(eval_rule(inner, data, depth=depth + 1))

    if op in _ALLOWED_BINARY:
        if not isinstance(raw, list) or len(raw) != 2:
            raise StrategyExprError(f"{op} expects two arguments")
        a = eval_rule(raw[0], data, depth=depth + 1)
        b = eval_rule(raw[1], data, depth=depth + 1)
        if op == "==":
            return a == b
        if op == "!=":
            return a != b
        if op == "<":
            return a < b
        if op == "<=":
            return a <= b
        if op == ">":
            return a > b
        if op == ">=":
            return a >= b
        if op == "in":
            if not isinstance(b, (list, tuple, set)):
                return False
            return a in b

    if op in _ALLOWED_NARY:
        if not isinstance(raw, list) or not raw:
            raise StrategyExprError(f"{op} expects non-empty array")
        vals = [eval_rule(x, data, depth=depth + 1) for x in raw]
        if op == "and":
            return all(bool(v) for v in vals)
        return any(bool(v) for v in vals)

    if op == "if":
        if not isinstance(raw, list) or len(raw) != 3:
            raise StrategyExprError("if expects [cond, then, else]")
        cond = bool(eval_rule(raw[0], data, depth=depth + 1))
        branch = raw[1] if cond else raw[2]
        return eval_rule(branch, data, depth=depth + 1)

    if op == "cat":
        if not isinstance(raw, list):
            raise StrategyExprError("cat expects array")
        parts = [
            str(eval_rule(x, data, depth=depth + 1) or "") for x in raw
        ]
        return "".join(parts)

    raise StrategyExprError(f"unsupported operator {op!r}")
