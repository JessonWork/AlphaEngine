#!/usr/bin/env python3
"""
将本地 SQLite（DB_PATH）中的表数据复制到 PostgreSQL（DATABASE_URL）。

用法（在项目根、已配置 .env）:
  uv run python scripts/migrate_sqlite_to_postgres.py

依赖环境变量:
  SQLITE_MIGRATE_SOURCE — 可选；默认使用与 get_config() 相同的 DB_PATH 解析路径
  DATABASE_URL — 必填；postgresql://user:pass@host:5432/dbname

说明:
  - 按外键大致顺序插入；已存在的主键/唯一键冲突时跳过该行（ON CONFLICT DO NOTHING 或未开启）。
  - 迁移后建议在 PG 上核对序列: 见脚本末尾打印的 setval SQL。
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

# 项目根
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(_ROOT / ".env")
    except ImportError:
        pass


def main() -> None:
    _load_dotenv()
    from core.foundation.config import resolve_db_path

    dsn = (os.environ.get("DATABASE_URL") or "").strip()
    if not dsn.lower().startswith(("postgresql://", "postgres://")):
        print("请设置 DATABASE_URL 为 postgresql://…")
        sys.exit(1)

    raw_sqlite = (
        os.environ.get("SQLITE_MIGRATE_SOURCE")
        or os.environ.get("DB_PATH")
        or "./data/alphaengine.db"
    )
    sqlite_path = (
        raw_sqlite
        if Path(raw_sqlite).is_absolute()
        else resolve_db_path(raw_sqlite)
    )
    if not Path(sqlite_path).is_file():
        print(f"SQLite 文件不存在: {sqlite_path}")
        sys.exit(1)

    import psycopg

    # 与 Storage.init_db / init_signals_db 创建顺序一致（先父后子）
    tables = [
        "bot_metadata",
        "exchange_announcements",
        "exchange_signals",
        "subscribers",
        "subscriber_daily_push",
        "subscriber_research_daily",
        "pay_wallet_bindings",
        "crypto_payment_txs",
        "scored_signals",
        "pushed_signals",
        "chain_signals",
        "engine_signals",
        "strategies",
        "backtest_runs",
        "api_agent_daily",
        "execution_intents",
        "harness_verification_traces",
        "ingest_runs",
    ]

    sq = sqlite3.connect(sqlite_path)
    sq.row_factory = sqlite3.Row
    pg = psycopg.connect(dsn)

    with pg:
        for tbl in tables:
            try:
                cur = sq.execute(f"SELECT * FROM {tbl}")
                rows = cur.fetchall()
            except sqlite3.OperationalError:
                continue
            if not rows:
                print(f"skip empty / missing: {tbl}")
                continue
            cols = list(rows[0].keys())
            placeholders = ",".join(["%s"] * len(cols))
            collist = ",".join(cols)
            insert_sql = f"INSERT INTO {tbl} ({collist}) VALUES ({placeholders})"
            data = [tuple(r[c] for c in cols) for r in rows]
            with pg.cursor() as pc:
                try:
                    pc.executemany(insert_sql, data)
                except Exception as e:
                    print(f"表 {tbl} 写入失败（目标库建议为空；主键/唯一冲突或类型不兼容）: {e}")
                    continue
            print(f"{tbl}: {len(data)} rows")

    pg.close()
    sq.close()

    serial_tables = [
        "exchange_announcements",
        "exchange_signals",
        "scored_signals",
        "chain_signals",
        "engine_signals",
        "strategies",
        "backtest_runs",
        "execution_intents",
        "harness_verification_traces",
    ]
    print("\n-- 在 psql 中执行以校正序列（如有 BIGSERIAL）:")
    for t in serial_tables:
        print(
            f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
            f"COALESCE((SELECT MAX(id) FROM {t}), 1));"
        )


if __name__ == "__main__":
    main()
