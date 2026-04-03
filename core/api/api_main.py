"""uvicorn 进程入口：加载环境变量并启动 HTTP API。"""
from __future__ import annotations

import logging
import os

from .api_env import api_docs_enabled
from .api_server import create_app

logger = logging.getLogger(__name__)


def main() -> None:
    import uvicorn

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    from dotenv import load_dotenv

    from ..foundation.config import _find_project_root

    root = _find_project_root()
    if root is not None:
        load_dotenv(root / ".env")
    load_dotenv()

    host = (os.environ.get("SIGNALX_API_HOST") or "127.0.0.1").strip()
    port = int(os.environ.get("SIGNALX_API_PORT", "8787") or "8787")
    _rpm_log = (os.environ.get("SIGNALX_API_RATE_LIMIT_PER_MINUTE", "") or "").strip()
    _rpm_ip_log = (
        os.environ.get("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", "") or ""
    ).strip()
    logger.info(
        "AlphaEngine API on http://%s:%s (SIGNALX_API_KEY required; docs=%s; rpm_key=%s; rpm_ip=%s)",
        host,
        port,
        api_docs_enabled(),
        _rpm_log or "off",
        _rpm_ip_log or "off",
    )
    uvicorn.run(create_app(), host=host, port=port)
