"""PostgreSQL SQL 适配（Storage 仅支持 PG）。"""


def is_postgres_dsn(s: str) -> bool:
    t = (s or "").strip().lower()
    return t.startswith("postgresql://") or t.startswith("postgres://")


def adapt_sql(sql: str, *, postgres: bool) -> str:
    if not postgres:
        return sql
    out = sql.replace("?", "%s")
    out = out.replace("datetime('now')", "CURRENT_TIMESTAMP")
    return out
