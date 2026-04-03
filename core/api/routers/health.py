"""公开 `/health`（无需 API Key）。"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Request

from ..health_payload import _health_source_health_payload, health_pipeline_round_snapshot
from ...intelligence.storage import Storage
from ...risk.validators.delivery_outlook import build_execution_path_outlook

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    out: dict = {
        "ok": True,
        "service": "alphaengine",
        "schema_version": 0,
    }
    st: Storage = request.app.state.storage
    try:
        with st._connect() as conn:
            st._ex(conn, "SELECT 1")
        out["db_ok"] = True
    except Exception:
        out["db_ok"] = False
        out["ok"] = False
    rcli = getattr(request.app.state, "_api_redis_rl", None)
    rpm_k = int(getattr(request.app.state, "api_rate_limit_rpm_key", 0) or 0)
    rpm_i = int(getattr(request.app.state, "api_rate_limit_rpm_ip", 0) or 0)
    if rcli is not None:
        try:
            rcli.ping()
            out["rate_limit_redis_ok"] = True
        except Exception:
            out["rate_limit_redis_ok"] = False
            out["ok"] = False
        out["rate_limit_backend"] = "redis"
    elif rpm_k > 0 or rpm_i > 0:
        out["rate_limit_backend"] = "memory"
    else:
        out["rate_limit_backend"] = "off"
    try:
        out["source_health"] = _health_source_health_payload(st.get_source_health())
    except Exception:
        out["source_health"] = {}
    out["source_health_schema"] = 1
    try:
        out["execution_path"] = asdict(build_execution_path_outlook())
    except Exception:
        out["execution_path"] = None
    try:
        out["pipeline_exchange_round"] = health_pipeline_round_snapshot(
            st.get_pipeline_exchange_round_snapshot()
        )
    except Exception:
        out["pipeline_exchange_round"] = None
    try:
        out["pipeline_chain_round"] = health_pipeline_round_snapshot(
            st.get_pipeline_chain_round_snapshot()
        )
    except Exception:
        out["pipeline_chain_round"] = None
    return out
