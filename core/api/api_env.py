"""与 HTTP 服务相关的环境开关（无启动副作用）。"""
from __future__ import annotations

import os


def api_docs_enabled() -> bool:
    """是否暴露 OpenAPI /docs（`SIGNALX_API_DOCS`）。"""
    v = (os.environ.get("SIGNALX_API_DOCS") or "").strip().lower()
    return v in ("1", "true", "yes", "on")
