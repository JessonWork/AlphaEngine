"""storage_backend 与启动日志辅助函数契约。"""
from __future__ import annotations

import logging

import pytest

from core.foundation.config import get_config, log_storage_connection


def test_storage_backend_postgresql(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@db.example.com:5432/appdb"
    )
    cfg = get_config()
    assert cfg["storage_backend"] == "postgresql"
    assert cfg["storage_uri"] == "postgresql://user:secret@db.example.com:5432/appdb"


def test_storage_backend_requires_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ALPHAENGINE_TEST_DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        get_config()


def test_log_storage_connection_pg_no_password_in_message(monkeypatch, caplog):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://user:secret@db.example.com:5432/appdb"
    )
    cfg = get_config()
    with caplog.at_level(logging.INFO):
        log_storage_connection(logging.getLogger("test.storage"), cfg, prefix="T")
    assert "secret" not in caplog.text
    assert "db.example.com:5432" in caplog.text
    assert "appdb" in caplog.text
