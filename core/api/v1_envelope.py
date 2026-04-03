"""v1 JSON 响应包络（OpenAPI 与多路由共用，避免在 api_server 重复定义）。"""
from __future__ import annotations

API_SCHEMA_VERSION = 1


def v1_items(rows: list) -> dict:
    return {"schema_version": API_SCHEMA_VERSION, "items": rows}


def v1_item(row: dict) -> dict:
    return {"schema_version": API_SCHEMA_VERSION, "item": row}
