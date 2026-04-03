"""PRD-AlphaEngine §5：`signal_id` 用 ULID（`scored_signals` / `engine_signals` 列 `public_signal_id`）。"""

from __future__ import annotations

from ulid import ULID


def new_public_signal_ulid() -> str:
    return str(ULID())
