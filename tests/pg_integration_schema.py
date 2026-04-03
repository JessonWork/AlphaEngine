"""PostgreSQL：集成测共用 DDL（与 ``conftest`` · ``storage`` 在 ``TRUNCATE`` 前一致）。"""
from __future__ import annotations

from core.intelligence.storage import Storage


def ensure_integration_schema(st: Storage) -> None:
    """公告/bot 表 + Phase2 信号表 + 订阅与支付辅表（幂等 CREATE/ALTER）。"""
    st.init_db()
    st.init_signals_db()
    st.ensure_subscribers_table()
