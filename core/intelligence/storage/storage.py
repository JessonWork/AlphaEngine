"""Storage layer for exchange announcements."""
import hashlib
import json
import os
import re
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from typing import Any, List

from ...analysis.features.registry import signal_feature_provenance
from ...analysis.strategies.jsonlogic_sandbox import StrategyExprError, validate_rule

from ..assessment.fact_ref import fact_fingerprint
from ..assessment.models import IntelligenceAssessment, IntelligenceAssessmentUpsertResult
from ..normalization.models import ExchangeAnnouncement, EventType
from ...foundation.signal_ids import new_public_signal_ulid
from ...foundation.subscriber_prefs import parse_settings_json, KNOWN_EXCHANGES
from ...risk.validators.delivery_outlook import build_execution_path_outlook


_POS_SIZE_RE = re.compile(r"^(?:0|[1-9]\d*)(?:\.\d+)?$")

_FETCH_BACKOFF_BASE_SEC = 30
_FETCH_BACKOFF_MAX_SEC = 3600

# 单次调度轮次摘要（bot_metadata；盒 1 / M-DATA 可观测）
_PIPELINE_EXCHANGE_ROUND_KEY = "pipeline_exchange_round_v1"
_PIPELINE_CHAIN_ROUND_KEY = "pipeline_chain_round_v1"


def _fetch_backoff_enabled() -> bool:
    v = (os.environ.get("SIGNALX_FETCH_BACKOFF", "1") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def _parse_iso_utc_z(s: str) -> datetime | None:
    raw = (s or "").strip()
    if not raw:
        return None
    try:
        t = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(t)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _validate_position_size_str(s: str) -> None:
    t = (s or "").strip()
    if not t:
        raise ValueError("position_size must be non-empty")
    if not _POS_SIZE_RE.match(t):
        raise ValueError("position_size must be a non-negative decimal string")
    if float(t) > 1e12:
        raise ValueError("position_size too large")


def _is_crypto_credit_id(tx_hash_lower: str) -> bool:
    """Ethereum tx hash (0x + 64 hex) or synthetic OKX id ``okx:…``."""
    h = (tx_hash_lower or "").strip().lower()
    if h.startswith("okx:") and len(h) > 5:
        return True
    if h.startswith("0x") and len(h) == 66:
        try:
            int(h[2:], 16)
        except ValueError:
            return False
        return True
    return False


def _scored_aux_json(signal: "ScoredSignal") -> tuple[str | None, str | None]:
    cj = None
    xj = None
    if signal.chain_signal:
        cj = json.dumps(
            asdict(signal.chain_signal), ensure_ascii=False, default=str
        )
    if signal.x_signal:
        xj = json.dumps(asdict(signal.x_signal), ensure_ascii=False, default=str)
    return cj, xj


def _parse_stored_utc(text: str | None) -> datetime | None:
    """Parse pushed_at from DB: SQLite-friendly 'YYYY-MM-DD HH:MM:SS' or legacy ISO with Z."""
    if not text:
        return None
    s = str(text).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class Storage:
    def __init__(self, data_source: str):
        from .db_compat import is_postgres_dsn

        self._uri = (data_source or "").strip()
        if not is_postgres_dsn(self._uri):
            raise ValueError(
                "Storage 仅接受 PostgreSQL DSN（postgresql:// 或 postgres://）。"
            )
        self.db_path = self._uri

    def _connect(self):
        import psycopg

        return psycopg.connect(self._uri)

    def _sql(self, sql: str) -> str:
        from .db_compat import adapt_sql

        return adapt_sql(sql, postgres=True)

    def _ex(self, conn, sql: str, params=()):
        return conn.execute(self._sql(sql), params or ())

    @staticmethod
    def _mkdict(cur, row):
        if row is None:
            return None
        cols = [
            getattr(d, "name", d[0]) for d in (cur.description or ())
        ]
        return dict(zip(cols, row))

    @staticmethod
    def _mkdicts(cur, rows):
        if not rows:
            return []
        cols = [
            getattr(d, "name", d[0]) for d in (cur.description or ())
        ]
        return [dict(zip(cols, r)) for r in rows]

    def _cols(self, conn, table: str) -> set[str]:
        cur = self._ex(conn, 
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            """,
            (table.lower(),),
        )
        return {r[0] for r in cur.fetchall()}

    def _is_unique_violation(self, e: BaseException) -> bool:
        try:
            from psycopg.errors import UniqueViolation
        except ImportError:
            return False
        return isinstance(e, UniqueViolation)

    def _is_db_exception(self, e: BaseException) -> bool:
        try:
            import psycopg
        except ImportError:
            return False
        return isinstance(e, psycopg.Error)

    def init_db(self):
        with self._connect() as conn:
            self._ex(
                conn,
                """
                CREATE TABLE IF NOT EXISTS exchange_announcements (
                    id BIGSERIAL PRIMARY KEY,
                    exchange TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    published_at TEXT NOT NULL,
                    raw_title TEXT,
                    token TEXT,
                    symbol TEXT,
                    contract_type TEXT,
                    effective_at TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
            )
            self._ex(
                conn,
                """
                CREATE TABLE IF NOT EXISTS exchange_signals (
                    id BIGSERIAL PRIMARY KEY,
                    announcement_id BIGINT NOT NULL,
                    priority_tier TEXT NOT NULL,
                    schema_version INTEGER NOT NULL DEFAULT 1,
                    exchange TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    url TEXT NOT NULL,
                    token TEXT,
                    raw_title TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """,
            )
            self._ex(
                conn,
                """
                CREATE INDEX IF NOT EXISTS idx_exchange_signals_ann
                ON exchange_signals(announcement_id)
                """,
            )
            self._ex(
                conn,
                """
                CREATE INDEX IF NOT EXISTS idx_exchange_signals_created
                ON exchange_signals(created_at DESC)
                """,
            )
            self._ex(
                conn,
                """
                CREATE TABLE IF NOT EXISTS bot_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """,
            )
            self._migrate_from_legacy(conn)

    def get_bot_meta(self, key: str) -> str | None:
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT value FROM bot_metadata WHERE key = ?", (key,)
            )
            row = cur.fetchone()
        return row[0] if row else None

    def set_bot_meta(self, key: str, value: str) -> None:
        with self._connect() as conn:
            self._ex(
                conn,
                """
                INSERT INTO bot_metadata (key, value) VALUES (?, ?)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                """,
                (key, value),
            )

    def record_fetch_health(
        self,
        source: str,
        ok: bool,
        error: str | None = None,
        *,
        items_fetched: int | None = None,
        new_saved: int | None = None,
    ) -> None:
        """
        可观测健康：供 Bot `/status` 与运维查看。

        每轮调度均写入 `last_run_at`；成功时更新 `last_ok_at` 与可选的
        `last_items` / `last_new`（上一轮抓取条数、新入库公告数）；失败时保留
        `last_error`，不抹去上次成功的统计（便于对照）。

        失败退避（默认开，环境变量 SIGNALX_FETCH_BACKOFF=0 关闭）：递增
        consecutive_failures 并设置 backoff_until（指数上限 1h）；
        调度侧用 fetch_should_skip_backoff 跳过仍在窗口内的抓取。
        """
        raw = self.get_bot_meta("source_health") or "{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        entry: dict[str, Any] = dict(data.get(source) or {})
        entry["last_run_at"] = now
        if ok:
            entry["last_ok_at"] = now
            entry["last_error"] = None
            entry["consecutive_failures"] = 0
            entry.pop("backoff_until", None)
            if items_fetched is not None:
                entry["last_items"] = int(items_fetched)
            if new_saved is not None:
                entry["last_new"] = int(new_saved)
        else:
            err = (error or "error")[:500]
            entry["last_error"] = err
            entry.setdefault("last_ok_at", entry.get("last_ok_at"))
            if _fetch_backoff_enabled():
                streak = int(entry.get("consecutive_failures") or 0) + 1
                entry["consecutive_failures"] = streak
                exp_sec = min(
                    _FETCH_BACKOFF_MAX_SEC,
                    _FETCH_BACKOFF_BASE_SEC * (2 ** min(streak - 1, 10)),
                )
                until = datetime.now(timezone.utc) + timedelta(seconds=exp_sec)
                entry["backoff_until"] = until.strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                entry.pop("consecutive_failures", None)
                entry.pop("backoff_until", None)
        data[source] = entry
        self.set_bot_meta("source_health", json.dumps(data, ensure_ascii=False))

    def fetch_should_skip_backoff(self, source: str) -> tuple[bool, str | None]:
        """本调度轮是否应跳过该源抓取（仍在退避窗口内）。"""
        if not _fetch_backoff_enabled():
            return False, None
        h = self.get_source_health()
        entry = h.get(source)
        if not isinstance(entry, dict):
            return False, None
        bu = entry.get("backoff_until")
        if not bu:
            return False, None
        until = _parse_iso_utc_z(str(bu))
        if until is None:
            return False, None
        if datetime.now(timezone.utc) < until:
            return True, f"backoff_until={bu}"
        return False, None

    def get_source_health(self) -> dict[str, Any]:
        raw = self.get_bot_meta("source_health") or "{}"
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def set_pipeline_exchange_round_snapshot(
        self, *, sources: dict[str, Any]
    ) -> None:
        """交所管道最近一次完整循环各所结果（与 source_health 互补：同轮一次性快照）。"""
        self.init_db()
        body: dict[str, Any] = {
            "schema_version": 1,
            "kind": "exchange",
            "finished_at": datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "sources": dict(sources),
            "execution_path": asdict(build_execution_path_outlook()),
        }
        self.set_bot_meta(
            _PIPELINE_EXCHANGE_ROUND_KEY,
            json.dumps(body, ensure_ascii=False),
        )

    def get_pipeline_exchange_round_snapshot(self) -> dict[str, Any] | None:
        raw = self.get_bot_meta(_PIPELINE_EXCHANGE_ROUND_KEY)
        if not raw or not str(raw).strip():
            return None
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def set_pipeline_chain_round_snapshot(
        self, *, sources: dict[str, Any]
    ) -> None:
        """链上管道最近一次运行摘要（Gecko / Apify 等）。"""
        self.init_db()
        body: dict[str, Any] = {
            "schema_version": 1,
            "kind": "chain",
            "finished_at": datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "sources": dict(sources),
            "execution_path": asdict(build_execution_path_outlook()),
        }
        self.set_bot_meta(
            _PIPELINE_CHAIN_ROUND_KEY,
            json.dumps(body, ensure_ascii=False),
        )

    def get_pipeline_chain_round_snapshot(self) -> dict[str, Any] | None:
        raw = self.get_bot_meta(_PIPELINE_CHAIN_ROUND_KEY)
        if not raw or not str(raw).strip():
            return None
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def ensure_subscribers_table(self) -> None:
        with self._connect() as conn:
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS bot_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS subscribers (
                    chat_id INTEGER PRIMARY KEY,
                    plan TEXT DEFAULT 'free',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cols = self._cols(conn, "subscribers")
            if "settings_json" not in cols:
                self._ex(conn, 
                    "ALTER TABLE subscribers ADD COLUMN settings_json TEXT"
                )
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS subscriber_daily_push (
                    chat_id INTEGER NOT NULL,
                    day_utc TEXT NOT NULL,
                    instant_count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (chat_id, day_utc)
                )
                """
            )
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS subscriber_research_daily (
                    chat_id INTEGER NOT NULL,
                    day_utc TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (chat_id, day_utc)
                )
                """
            )
        self.ensure_payment_tables()
        self._migrate_subscriber_plan_defaults()

    def ensure_payment_tables(self) -> None:
        """USDT ERC20 watcher: wallet bindings + processed tx ids."""
        with self._connect() as conn:
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS pay_wallet_bindings (
                    wallet TEXT PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._ex(conn, 
                """
                CREATE TABLE IF NOT EXISTS crypto_payment_txs (
                    tx_hash TEXT PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    from_wallet TEXT NOT NULL,
                    to_wallet TEXT NOT NULL,
                    value_raw INTEGER NOT NULL,
                    block_number INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._ex(conn, 
                """
                CREATE INDEX IF NOT EXISTS idx_pay_wallet_chat
                ON pay_wallet_bindings(chat_id)
                """
            )

    def pay_wallet_set(self, chat_id: int, wallet_lower: str) -> tuple[bool, str]:
        """
        Bind paying Ethereum address to subscriber. Returns (ok, reason).
        reason: ok | not_subscribed | wallet_in_use | db_error
        """
        self.ensure_subscribers_table()
        w = (wallet_lower or "").strip().lower()
        if not w.startswith("0x") or len(w) != 42:
            return False, "bad_wallet"
        try:
            int(w[2:], 16)
        except ValueError:
            return False, "bad_wallet"
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
            )
            if cur.fetchone() is None:
                return False, "not_subscribed"
            cur = self._ex(conn, 
                """
                SELECT chat_id FROM pay_wallet_bindings
                WHERE wallet = ? AND chat_id != ?
                """,
                (w, chat_id),
            )
            if cur.fetchone() is not None:
                return False, "wallet_in_use"
            try:
                self._ex(conn, 
                    "DELETE FROM pay_wallet_bindings WHERE chat_id = ?",
                    (chat_id,),
                )
                self._ex(conn, 
                    """
                    INSERT INTO pay_wallet_bindings (wallet, chat_id)
                    VALUES (?, ?)
                    """,
                    (w, chat_id),
                )
            except Exception as e:
                if self._is_db_exception(e):
                    return False, "db_error"
                raise
        _ok, _ = self.subscriber_merge_settings(
            chat_id, {"pay_eth_wallet": w}
        )
        return (True, "ok") if _ok else (False, "db_error")

    def pay_wallet_clear(self, chat_id: int) -> bool:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            self._ex(conn, 
                "DELETE FROM pay_wallet_bindings WHERE chat_id = ?",
                (chat_id,),
            )
        ok, _ = self.subscriber_merge_settings(
            chat_id, {"pay_eth_wallet": None}
        )
        return ok

    def pay_wallet_get(self, chat_id: int) -> str | None:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT wallet FROM pay_wallet_bindings WHERE chat_id = ?
                """,
                (chat_id,),
            )
            row = cur.fetchone()
        return row[0] if row else None

    def pay_wallet_chat_for(self, wallet_lower: str) -> int | None:
        """Resolve Telegram chat_id for a payer address (lowercase 0x…)."""
        self.ensure_subscribers_table()
        w = (wallet_lower or "").strip().lower()
        if not w:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT chat_id FROM pay_wallet_bindings WHERE wallet = ?",
                (w,),
            )
            row = cur.fetchone()
        return int(row[0]) if row else None

    def crypto_payment_tx_seen(self, tx_hash_lower: str) -> bool:
        self.ensure_subscribers_table()
        h = (tx_hash_lower or "").strip().lower()
        if not h:
            return True
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT 1 FROM crypto_payment_txs WHERE tx_hash = ?", (h,)
            )
            return cur.fetchone() is not None

    def crypto_payment_record_and_grant_pro(
        self,
        *,
        tx_hash: str,
        chat_id: int,
        from_wallet: str,
        to_wallet: str,
        value_raw: int,
        block_number: int,
    ) -> bool:
        """
        Idempotent: insert tx + set plan pro for chat_id. Fails if tx exists
        or subscriber row missing.
        """
        self.ensure_subscribers_table()
        h = (tx_hash or "").strip().lower()
        fw = (from_wallet or "").strip().lower()
        tw = (to_wallet or "").strip().lower()
        if not h or not fw or not tw or len(h) > 200:
            return False
        if not _is_crypto_credit_id(h):
            return False
        if not fw.startswith("0x") or len(fw) != 42:
            return False
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
            )
            if cur.fetchone() is None:
                return False
            try:
                self._ex(conn, 
                    """
                    INSERT INTO crypto_payment_txs (
                        tx_hash, chat_id, from_wallet, to_wallet,
                        value_raw, block_number
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (h, chat_id, fw, tw, int(value_raw), int(block_number)),
                )
            except Exception as e:
                if self._is_unique_violation(e):
                    return False
                raise
            cur = self._ex(conn, 
                "UPDATE subscribers SET plan = 'pro' WHERE chat_id = ?",
                (chat_id,),
            )
            return cur.rowcount > 0

    def _migrate_subscriber_plan_defaults(self) -> None:
        """一次性：升级前已存在用户默认视为 pro，避免链上实时推送行为静默降级。"""
        if (
            self.get_bot_meta("alphaengine_plan_compat_v2") is not None
            or self.get_bot_meta("signalx_plan_compat_v2") is not None
        ):
            return
        with self._connect() as conn:
            self._ex(conn, 
                """
                UPDATE subscribers SET plan = 'pro'
                WHERE LOWER(COALESCE(plan, 'free')) = 'free'
                """
            )
        self.set_bot_meta("alphaengine_plan_compat_v2", "1")

    def subscriber_add_if_missing(
        self, chat_id: int, default_plan: str = "free"
    ) -> None:
        """Insert subscriber without clobbering existing plan/settings."""
        self.ensure_subscribers_table()
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
            )
            if cur.fetchone():
                return
            self._ex(conn, 
                "INSERT INTO subscribers (chat_id, plan) VALUES (?, ?)",
                (chat_id, default_plan),
            )

    def subscriber_get(self, chat_id: int) -> dict[str, Any] | None:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT chat_id, plan, settings_json FROM subscribers "
                "WHERE chat_id = ?",
                (chat_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "chat_id": row[0],
                "plan": row[1],
                "settings": parse_settings_json(row[2]),
            }

    def subscriber_remove(self, chat_id: int) -> None:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            self._ex(conn, "DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))

    def subscriber_is_subscribed(self, chat_id: int) -> bool:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
            )
            return cur.fetchone() is not None

    def list_subscribers(self, plan: str | None = None) -> list[dict[str, Any]]:
        self.ensure_subscribers_table()
        with self._connect() as conn:
            if plan:
                cur = self._ex(conn, 
                    "SELECT chat_id, plan, settings_json FROM subscribers "
                    "WHERE plan = ?",
                    (plan,),
                )
            else:
                cur = self._ex(conn, 
                    "SELECT chat_id, plan, settings_json FROM subscribers"
                )
            out: list[dict[str, Any]] = []
            for r in cur.fetchall():
                settings = parse_settings_json(r[2])
                out.append(
                    {
                        "chat_id": r[0],
                        "plan": r[1],
                        "settings": settings,
                    }
                )
            return out

    def subscriber_set_plan(self, chat_id: int, plan: str) -> bool:
        self.ensure_subscribers_table()
        pl = (plan or "free").strip().lower()
        if pl not in ("free", "pro"):
            return False
        with self._connect() as conn:
            cur = self._ex(conn, 
                "UPDATE subscribers SET plan = ? WHERE chat_id = ?",
                (pl, chat_id),
            )
            return cur.rowcount > 0

    def subscriber_try_consume_instant(
        self, chat_id: int, *, cap: int
    ) -> tuple[bool, int]:
        """
        Telegram 即时条数（按 UTC 日历日）。cap<=0 不限制，返回 (True, 0)。
        否则未超限则 +1 并返回 (True, new_count)，超限 (False, current)。
        """
        if cap <= 0:
            return True, 0
        self.ensure_subscribers_table()
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        cap = max(1, min(5000, int(cap)))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT instant_count FROM subscriber_daily_push
                WHERE chat_id = ? AND day_utc = ?
                """,
                (chat_id, day),
            )
            row = cur.fetchone()
            current = int(row[0]) if row else 0
            if current >= cap:
                return False, current
            self._ex(conn, 
                """
                INSERT INTO subscriber_daily_push (chat_id, day_utc, instant_count)
                VALUES (?, ?, 1)
                ON CONFLICT(chat_id, day_utc) DO UPDATE SET
                    instant_count = subscriber_daily_push.instant_count + 1
                """,
                (chat_id, day),
            )
            return True, current + 1

    def subscriber_try_consume_research(
        self, chat_id: int, *, quota: int
    ) -> tuple[bool, int]:
        """
        投研 Agent 每日调用配额（UTC 日历日）。quota<=0 表示不限制。
        未超限则 +1 并返回 (True, new_count)，否则 (False, current)。
        """
        if quota <= 0:
            return True, 0
        self.ensure_subscribers_table()
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        quota = max(1, min(5000, int(quota)))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT count FROM subscriber_research_daily
                WHERE chat_id = ? AND day_utc = ?
                """,
                (chat_id, day),
            )
            row = cur.fetchone()
            current = int(row[0]) if row else 0
            if current >= quota:
                return False, current
            self._ex(conn, 
                """
                INSERT INTO subscriber_research_daily (chat_id, day_utc, count)
                VALUES (?, ?, 1)
                ON CONFLICT(chat_id, day_utc) DO UPDATE SET
                    count = subscriber_research_daily.count + 1
                """,
                (chat_id, day),
            )
            return True, current + 1

    def subscriber_update_settings(
        self, chat_id: int, settings: dict[str, Any]
    ) -> bool:
        self.ensure_subscribers_table()
        raw = json.dumps(settings, ensure_ascii=False)
        with self._connect() as conn:
            cur = self._ex(conn, 
                "UPDATE subscribers SET settings_json = ? WHERE chat_id = ?",
                (raw, chat_id),
            )
            return cur.rowcount > 0

    def subscriber_merge_settings(
        self, chat_id: int, patch: dict[str, Any]
    ) -> tuple[bool, dict[str, Any]]:
        """Read-merge-write. Patch value None removes key. Returns (ok, merged settings)."""
        self.ensure_subscribers_table()
        with self._connect() as conn:
            cur = self._ex(conn, 
                "SELECT settings_json FROM subscribers WHERE chat_id = ?",
                (chat_id,),
            )
            row = cur.fetchone()
            if not row:
                return False, {}
            base = parse_settings_json(row[0])
        for k, v in patch.items():
            if v is None:
                base.pop(k, None)
            else:
                base[k] = v
        ok = self.subscriber_update_settings(chat_id, base)
        return ok, base

    @staticmethod
    def valid_known_exchanges() -> frozenset[str]:
        return KNOWN_EXCHANGES

    def list_announcements_after(self, since_utc: datetime) -> List[dict]:
        """Rows with created_at strictly after since_utc (UTC)."""
        since_utc = since_utc.astimezone(timezone.utc)
        since_s = since_utc.strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT * FROM exchange_announcements
                WHERE created_at > ?
                ORDER BY created_at ASC
                """,
                (since_s,),
            )
            return self._mkdicts(cur, cur.fetchall())

    def list_scored_signals_after(
        self, since_utc: datetime, tiers: List[str]
    ) -> List[dict]:
        """Scored signal rows created after since_utc; optional tier filter."""
        since_utc = since_utc.astimezone(timezone.utc)
        since_s = since_utc.strftime("%Y-%m-%d %H:%M:%S")
        tiers = [t.strip().upper() for t in tiers if t.strip()]
        with self._connect() as conn:
            if tiers:
                ph = ",".join("?" * len(tiers))
                cur = self._ex(conn, 
                    f"""
                    SELECT * FROM scored_signals
                    WHERE created_at > ? AND UPPER(tier) IN ({ph})
                    ORDER BY total_score DESC, created_at ASC
                    """,
                    (since_s, *tiers),
                )
            else:
                cur = self._ex(conn, 
                    """
                    SELECT * FROM scored_signals
                    WHERE created_at > ?
                    ORDER BY total_score DESC, created_at ASC
                    """,
                    (since_s,),
                )
            return self._mkdicts(cur, cur.fetchall())

    def _migrate_from_legacy(self, conn):
        """Migrate from old announcements table if exists."""
        chk = self._ex(
            conn,
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = 'announcements'
            LIMIT 1
            """,
        )
        if chk.fetchone() is None:
            return
        cur = self._ex(
            conn,
            "SELECT exchange, token, listing_type, url, published_at, raw_title "
            "FROM announcements",
        )
        rows = cur.fetchall()
        ins_sql = """
            INSERT INTO exchange_announcements
            (exchange, event_type, url, published_at, raw_title, token)
            VALUES (?, 'spot_listing', ?, ?, ?, ?)
            ON CONFLICT (url) DO NOTHING
            """
        for r in rows:
            try:
                self._ex(conn, ins_sql, (r[0], r[3], r[4], r[5] or "", r[1]))
            except Exception:
                pass

    def save_announcement(self, ann: ExchangeAnnouncement) -> int | None:
        """Insert new row; return row id, or None if URL duplicate."""
        with self._connect() as conn:
            try:
                sql_ins = """
                    INSERT INTO exchange_announcements
                    (exchange, event_type, url, published_at, raw_title, token, symbol, contract_type, effective_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                params = (
                    ann.exchange,
                    ann.event_type.value,
                    ann.url,
                    ann.published_at,
                    ann.raw_title,
                    ann.token,
                    ann.symbol,
                    ann.contract_type,
                    ann.effective_at,
                )
                cur = self._ex(
                    conn,
                    sql_ins + " RETURNING id",
                    params,
                )
                row = cur.fetchone()
                return int(row[0]) if row else None
            except Exception as e:
                if self._is_unique_violation(e):
                    return None
                raise

    def record_exchange_signal(
        self, announcement_id: int, priority_tier: str, ann: ExchangeAnnouncement
    ) -> int:
        """P2 row for Webhook/API traceability; returns signal id."""
        pt = str(priority_tier).strip().upper()[:1]
        if pt not in ("S", "A", "B", "C"):
            pt = "C"
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO exchange_signals
                (announcement_id, priority_tier, schema_version, exchange, event_type, url, token, raw_title)
                VALUES (?, ?, 1, ?, ?, ?, ?, ?)
                """
            params = (
                announcement_id,
                pt,
                ann.exchange,
                ann.event_type.value,
                ann.url,
                ann.token,
                ann.raw_title,
            )
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def api_list_announcements(
        self, *, after_id: int = 0, limit: int = 50
    ) -> List[dict]:
        """Cursor pagination by primary key for HTTP API."""
        limit = max(1, min(200, int(limit)))
        after_id = max(0, int(after_id))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, exchange, event_type, url, published_at, raw_title, token, symbol,
                       contract_type, effective_at, created_at
                FROM exchange_announcements
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (after_id, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_exchange_announcement_by_id(self, announcement_id: int) -> dict | None:
        """exchange_announcements 主键。"""
        aid = int(announcement_id)
        if aid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, exchange, event_type, url, published_at, raw_title, token, symbol,
                       contract_type, effective_at, created_at
                FROM exchange_announcements
                WHERE id = ?
                LIMIT 1
                """,
                (aid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def research_search_exchange_announcements(
        self,
        *,
        exchange: str | None = None,
        event_type: str | None = None,
        hours: int = 72,
        limit: int = 15,
    ) -> List[dict]:
        """最近时间窗内公告行（按 id 降序）。"""
        hours = max(1, min(168, int(hours)))
        limit = max(1, min(50, int(limit)))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        cutoff_s = cutoff.strftime("%Y-%m-%d %H:%M:%S")
        clauses = ["created_at >= ?"]
        params: list[Any] = [cutoff_s]
        if (exchange or "").strip():
            clauses.append("LOWER(exchange) LIKE ?")
            params.append(f"%{(exchange or '').strip().lower()}%")
        if (event_type or "").strip():
            clauses.append("LOWER(event_type) = ?")
            params.append((event_type or "").strip().lower())
        where = " AND ".join(clauses)
        with self._connect() as conn:
            cur = self._ex(conn, 
                f"""
                SELECT id, exchange, event_type, url, published_at, raw_title, token, symbol,
                       contract_type, effective_at, created_at
                FROM exchange_announcements
                WHERE {where}
                ORDER BY id DESC
                LIMIT ?
                """,
                (*params, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def research_search_exchange_signals(
        self,
        *,
        exchange: str | None = None,
        event_type: str | None = None,
        hours: int = 72,
        limit: int = 15,
    ) -> List[dict]:
        """最近时间窗内 exchange_signals（评分发射记录）。"""
        hours = max(1, min(168, int(hours)))
        limit = max(1, min(50, int(limit)))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        cutoff_s = cutoff.strftime("%Y-%m-%d %H:%M:%S")
        clauses = ["created_at >= ?"]
        params: list[Any] = [cutoff_s]
        if (exchange or "").strip():
            clauses.append("LOWER(exchange) LIKE ?")
            params.append(f"%{(exchange or '').strip().lower()}%")
        if (event_type or "").strip():
            clauses.append("LOWER(event_type) = ?")
            params.append((event_type or "").strip().lower())
        where = " AND ".join(clauses)
        with self._connect() as conn:
            cur = self._ex(conn, 
                f"""
                SELECT id, announcement_id, priority_tier, schema_version, exchange, event_type,
                       url, token, raw_title, created_at
                FROM exchange_signals
                WHERE {where}
                ORDER BY id DESC
                LIMIT ?
                """,
                (*params, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def research_search_scored_signals(
        self,
        *,
        chain: str | None = None,
        tier: str | None = None,
        hours: int = 72,
        limit: int = 12,
    ) -> List[dict]:
        hours = max(1, min(168, int(hours)))
        limit = max(1, min(40, int(limit)))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        cutoff_s = cutoff.strftime("%Y-%m-%d %H:%M:%S")
        clauses = ["created_at >= ?"]
        params: list[Any] = [cutoff_s]
        if (chain or "").strip():
            clauses.append("LOWER(TRIM(chain)) = ?")
            params.append((chain or "").strip().lower())
        if (tier or "").strip():
            t = (tier or "").strip().upper()[:1]
            if t in ("S", "A", "B", "C"):
                clauses.append("UPPER(SUBSTR(TRIM(tier), 1, 1)) = ?")
                params.append(t)
        where = " AND ".join(clauses)
        with self._connect() as conn:
            cur = self._ex(conn, 
                f"""
                SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                       total_score, tier, on_main_exchanges, on_secondary_exchanges,
                       dex_url, scored_at, provenance_json, public_signal_id,
                       intelligence_assessment_id, created_at
                FROM scored_signals
                WHERE {where}
                ORDER BY id DESC
                LIMIT ?
                """,
                (*params, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_exchange_signal_by_id(self, signal_id: int) -> dict | None:
        """exchange_signals 主键。"""
        sid = int(signal_id)
        if sid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, announcement_id, priority_tier, schema_version, exchange, event_type,
                       url, token, raw_title, created_at
                FROM exchange_signals
                WHERE id = ?
                LIMIT 1
                """,
                (sid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_announcement_by_url(self, url: str) -> dict | None:
        """按官方公告 URL 查单行（与库内 UNIQUE url 一致，.strip 后精确匹配）。"""
        u = (url or "").strip()
        if not u:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, exchange, event_type, url, published_at, raw_title, token, symbol,
                       contract_type, effective_at, created_at
                FROM exchange_announcements
                WHERE url = ?
                LIMIT 1
                """,
                (u,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_list_exchange_signals(
        self, *, after_id: int = 0, limit: int = 50
    ) -> List[dict]:
        limit = max(1, min(200, int(limit)))
        after_id = max(0, int(after_id))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, announcement_id, priority_tier, schema_version, exchange, event_type,
                       url, token, raw_title, created_at
                FROM exchange_signals
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (after_id, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_exchange_signal_by_announcement_id(
        self, announcement_id: int
    ) -> dict | None:
        """按 exchange_announcements.id 查发射记录；若有多行取 id 最大一条。"""
        aid = int(announcement_id)
        if aid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, announcement_id, priority_tier, schema_version, exchange, event_type,
                       url, token, raw_title, created_at
                FROM exchange_signals
                WHERE announcement_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (aid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_list_scored_signals(
        self, *, after_id: int = 0, limit: int = 50
    ) -> List[dict]:
        """最新评分快照表（每 token+chain 一行，REPLACE 会更新同键行）。"""
        limit = max(1, min(200, int(limit)))
        after_id = max(0, int(after_id))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                       total_score, tier, on_main_exchanges, on_secondary_exchanges,
                       dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                       public_signal_id, intelligence_assessment_id, created_at
                FROM scored_signals
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (after_id, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_scored_signal_by_token(
        self, *, chain: str, token_address: str
    ) -> dict | None:
        """按链 + 合约地址查当前快照（大小写不敏感）。"""
        ch = (chain or "").strip()
        addr = (token_address or "").strip()
        if not ch or not addr:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                       total_score, tier, on_main_exchanges, on_secondary_exchanges,
                       dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                       public_signal_id, intelligence_assessment_id, created_at
                FROM scored_signals
                WHERE LOWER(TRIM(chain)) = LOWER(TRIM(?))
                  AND LOWER(TRIM(token_address)) = LOWER(TRIM(?))
                LIMIT 1
                """,
                (ch, addr),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_scored_signal_by_id(self, scored_signal_id: int) -> dict | None:
        """按 scored_signals 主键查单条快照。"""
        sid = int(scored_signal_id)
        if sid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                       total_score, tier, on_main_exchanges, on_secondary_exchanges,
                       dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                       public_signal_id, intelligence_assessment_id, created_at
                FROM scored_signals
                WHERE id = ?
                LIMIT 1
                """,
                (sid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_scored_signal_by_public_id(self, public_signal_id: str) -> dict | None:
        """按 ``public_signal_id``（PRD §5 ULID）查链上快照；大小写按库内存储精确匹配。"""
        pid = (public_signal_id or "").strip()
        if len(pid) < 16:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                       total_score, tier, on_main_exchanges, on_secondary_exchanges,
                       dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                       public_signal_id, intelligence_assessment_id, created_at
                FROM scored_signals
                WHERE public_signal_id = ?
                LIMIT 1
                """,
                (pid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def insert_engine_signal(
        self,
        *,
        signal_key: str,
        kind: str,
        subject_json: str,
        severity_tier: str,
        score: float,
        evidence_json: str,
        features_json: str | None,
        announcement_id: int | None,
        exchange_signal_id: int | None,
        url: str,
        schema_version: int = 1,
        merge_key: str | None = None,
        intelligence_assessment_id: int | None = None,
    ) -> int | None:
        """P2 engine row; return id or None if signal_key duplicate."""
        self.init_signals_db()
        st = str(severity_tier).strip().upper()[:1]
        if st not in ("S", "A", "B", "C"):
            st = "C"
        mk = (merge_key or "").strip() or None
        pub = new_public_signal_ulid()
        with self._connect() as conn:
            try:
                sql_ins = """
                    INSERT INTO engine_signals (
                        signal_key, kind, merge_key, subject_json, severity_tier, score,
                        evidence_json, features_json, schema_version,
                        announcement_id, exchange_signal_id, url, public_signal_id,
                        intelligence_assessment_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                params = (
                    signal_key,
                    kind,
                    mk,
                    subject_json,
                    st,
                    float(score),
                    evidence_json,
                    features_json,
                    int(schema_version),
                    announcement_id,
                    exchange_signal_id,
                    url,
                    pub,
                    intelligence_assessment_id,
                )
                cur = self._ex(conn, sql_ins + " RETURNING id", params)
                row = cur.fetchone()
                return int(row[0]) if row else None
            except Exception as e:
                if self._is_unique_violation(e):
                    return None
                raise

    def save_intelligence_assessment(
        self, assessment: IntelligenceAssessment
    ) -> IntelligenceAssessmentUpsertResult:
        """Upsert 情报行（002）：``(subject_key, assessment_kind, fact_fingerprint)`` 唯一。"""
        self.init_signals_db()
        st = (assessment.subject_type or "").strip()
        sk = (assessment.subject_key or "").strip()
        ak = (assessment.assessment_kind or "").strip()
        if not st or not sk or not ak:
            raise ValueError("subject_type, subject_key, assessment_kind required")
        fp = fact_fingerprint(assessment.fact_refs)
        conf = max(0.0, min(1.0, float(assessment.confidence)))
        pub = (assessment.public_assessment_id or "").strip() or new_public_signal_ulid()
        refs_json = json.dumps(list(assessment.fact_refs), ensure_ascii=False)
        payload_json = json.dumps(
            assessment.payload, ensure_ascii=False, default=str
        )
        s_ag = assessment.source_agreement_value()
        vu = (assessment.valid_until or "").strip() or None
        sv = int(assessment.schema_version)
        base_params = (
            pub,
            st,
            sk,
            ak,
            s_ag,
            conf,
            vu,
            refs_json,
            payload_json,
            sv,
            fp,
        )
        with self._connect() as conn:
            sql = """
                INSERT INTO intelligence_assessments (
                    public_assessment_id, subject_type, subject_key, assessment_kind,
                    source_agreement, confidence, valid_until, fact_refs_json, payload_json,
                    schema_version, fact_fingerprint
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(subject_key, assessment_kind, fact_fingerprint) DO UPDATE SET
                    source_agreement = EXCLUDED.source_agreement,
                    confidence = EXCLUDED.confidence,
                    valid_until = EXCLUDED.valid_until,
                    fact_refs_json = EXCLUDED.fact_refs_json,
                    payload_json = EXCLUDED.payload_json,
                    schema_version = EXCLUDED.schema_version,
                    public_assessment_id = COALESCE(
                        intelligence_assessments.public_assessment_id,
                        EXCLUDED.public_assessment_id
                    )
                RETURNING id
                """
            cur = self._ex(conn, sql, base_params)
            row = cur.fetchone()
            aid = int(row[0]) if row else None
            if aid is None:
                raise RuntimeError("intelligence_assessments upsert returned no id")
            return IntelligenceAssessmentUpsertResult(
                assessment_id=aid, inserted=True
            )

    def get_intelligence_assessment_by_id(
        self, assessment_id: int
    ) -> dict | None:
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(
                conn,
                "SELECT * FROM intelligence_assessments WHERE id = ? LIMIT 1",
                (int(assessment_id),),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def find_mergeable_engine_signal(
        self,
        *,
        kind: str,
        merge_key: str,
        window_minutes: int,
    ) -> dict | None:
        """去噪 v1：同 kind + merge_key 且在时间窗内的最新一行（UTC）。"""
        mk = (merge_key or "").strip()
        if not mk or window_minutes < 1:
            return None
        self.init_signals_db()
        cutoff = (
            datetime.now(timezone.utc) - timedelta(minutes=int(window_minutes))
        ).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, score, evidence_json, features_json, severity_tier
                FROM engine_signals
                WHERE kind = ? AND merge_key = ? AND created_at >= ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (kind, mk, cutoff),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def merge_engine_signal_row(
        self,
        engine_id: int,
        *,
        severity_tier: str,
        score: float,
        evidence_json: str,
        features_json: str | None,
        announcement_id: int | None,
        exchange_signal_id: int | None,
        url: str,
        intelligence_assessment_id: int | None = None,
    ) -> bool:
        """折叠更新：score / 证据 / 元数据指向最新一条发射。"""
        st = str(severity_tier).strip().upper()[:1]
        if st not in ("S", "A", "B", "C"):
            st = "C"
        eid = int(engine_id)
        if eid < 1:
            return False
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                UPDATE engine_signals SET
                    severity_tier = ?, score = ?, evidence_json = ?, features_json = ?,
                    announcement_id = ?, exchange_signal_id = ?, url = ?,
                    intelligence_assessment_id = COALESCE(?, intelligence_assessment_id)
                WHERE id = ?
                """,
                (
                    st,
                    float(score),
                    evidence_json,
                    features_json,
                    announcement_id,
                    exchange_signal_id,
                    url,
                    intelligence_assessment_id,
                    eid,
                ),
            )
            return cur.rowcount > 0

    def api_list_engine_signals(
        self, *, after_id: int = 0, limit: int = 50
    ) -> List[dict]:
        limit = max(1, min(200, int(limit)))
        after_id = max(0, int(after_id))
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, kind, merge_key, subject_json, severity_tier, score,
                       evidence_json, features_json, schema_version,
                       announcement_id, exchange_signal_id, url, public_signal_id,
                       intelligence_assessment_id, created_at
                FROM engine_signals
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (after_id, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_engine_signal_by_id(self, engine_signal_id: int) -> dict | None:
        eid = int(engine_signal_id)
        if eid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, kind, merge_key, subject_json, severity_tier, score,
                       evidence_json, features_json, schema_version,
                       announcement_id, exchange_signal_id, url, public_signal_id,
                       intelligence_assessment_id, created_at
                FROM engine_signals
                WHERE id = ?
                LIMIT 1
                """,
                (eid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_engine_signal_by_public_id(self, public_signal_id: str) -> dict | None:
        """按 ``public_signal_id``（PRD §5 ULID）查引擎信号行。"""
        pid = (public_signal_id or "").strip()
        if len(pid) < 16:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, kind, merge_key, subject_json, severity_tier, score,
                       evidence_json, features_json, schema_version,
                       announcement_id, exchange_signal_id, url, public_signal_id,
                       intelligence_assessment_id, created_at
                FROM engine_signals
                WHERE public_signal_id = ?
                LIMIT 1
                """,
                (pid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_list_scored_signals_recent(
        self,
        *,
        limit: int = 50,
        chain: str | None = None,
    ) -> List[dict]:
        """最新链上打分快照（按 id 降序），可选按链过滤。"""
        limit = max(1, min(200, int(limit)))
        ch = (chain or "").strip()
        with self._connect() as conn:
            if ch:
                cur = self._ex(conn, 
                    """
                    SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                           total_score, tier, on_main_exchanges, on_secondary_exchanges,
                           dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                           public_signal_id, intelligence_assessment_id, created_at
                    FROM scored_signals
                    WHERE LOWER(TRIM(chain)) = LOWER(TRIM(?))
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (ch, limit),
                )
            else:
                cur = self._ex(conn, 
                    """
                    SELECT id, token_address, chain, symbol, chain_score, x_score, exchange_score,
                           total_score, tier, on_main_exchanges, on_secondary_exchanges,
                           dex_url, scored_at, chain_signal_json, x_signal_json, provenance_json,
                           public_signal_id, intelligence_assessment_id, created_at
                    FROM scored_signals
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            return self._mkdicts(cur, cur.fetchall())

    def api_list_engine_signals_recent(self, *, limit: int = 50) -> List[dict]:
        """最新引擎信号（按 id 降序）。"""
        limit = max(1, min(200, int(limit)))
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, kind, merge_key, subject_json, severity_tier, score,
                       evidence_json, features_json, schema_version,
                       announcement_id, exchange_signal_id, url, public_signal_id,
                       intelligence_assessment_id, created_at
                FROM engine_signals
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            return self._mkdicts(cur, cur.fetchall())

    @staticmethod
    def _engine_severity_rank(tier: str) -> int:
        return {"S": 4, "A": 3, "B": 2, "C": 1}.get(
            (tier or "C").strip().upper()[:1], 1
        )

    @staticmethod
    def _chain_tier_rank(tier: str) -> int:
        return {"S": 3, "A": 2, "B": 1, "C": 0}.get(
            (tier or "C").strip().upper()[:1], 0
        )

    def find_recent_engine_listing_for_fusion(
        self,
        *,
        symbol: str,
        hours: float,
        min_severity: str = "A",
    ) -> dict | None:
        """Fusion：时间窗内、符号匹配、所上 Listing 引擎档不低于 min 的最新一条。"""
        sym = (symbol or "").strip().upper()
        if not sym:
            return None
        self.init_signals_db()
        need = self._engine_severity_rank(min_severity)
        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(hours=max(0.01, float(hours)))
        ).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, signal_key, score, severity_tier, url, announcement_id,
                       exchange_signal_id, subject_json, created_at, intelligence_assessment_id
                FROM engine_signals
                WHERE kind = 'EXCHANGE_LISTING'
                  AND created_at >= ?
                  AND (
                    UPPER(TRIM(COALESCE(json_extract(subject_json, '$.token'), '')))
                      = ?
                    OR UPPER(TRIM(COALESCE(json_extract(subject_json, '$.symbol'), '')))
                      = ?
                  )
                ORDER BY id DESC
                LIMIT 25
                """,
                (cutoff, sym, sym),
            )
            rows = self._mkdicts(cur, cur.fetchall())
        for r in rows:
            if self._engine_severity_rank(str(r.get("severity_tier") or "")) >= need:
                return r
        return None

    def find_recent_scored_for_fusion(
        self,
        *,
        symbol: str,
        hours: float,
        min_tier: str = "B",
    ) -> dict | None:
        """Fusion：时间窗内、同 symbol 的链上快照，档位不低于 min_tier（按 S>A>B>C）。"""
        sym = (symbol or "").strip().upper()
        if not sym:
            return None
        self.init_signals_db()
        need = self._chain_tier_rank(min_tier)
        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(hours=max(0.01, float(hours)))
        ).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, symbol, tier, total_score, token_address, chain,
                       scored_at, created_at
                FROM scored_signals
                WHERE created_at >= ?
                  AND UPPER(TRIM(COALESCE(symbol, ''))) = ?
                ORDER BY id DESC
                LIMIT 40
                """,
                (cutoff, sym),
            )
            rows = self._mkdicts(cur, cur.fetchall())
        for r in rows:
            if self._chain_tier_rank(str(r.get("tier") or "")) >= need:
                return r
        return None

    def get_recent(self, count: int = 100) -> List[dict]:
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT * FROM exchange_announcements
                ORDER BY created_at DESC LIMIT ?
                """,
                (count,),
            )
            return self._mkdicts(cur, cur.fetchall())

    MAIN_EXCHANGES = frozenset({"Binance", "OKX", "Bybit"})
    SECONDARY_EXCHANGES = frozenset({"Bitget", "Gate.io", "Huobi"})

    def is_token_on_exchanges(
        self, symbol: str, count: int = 500
    ) -> tuple[bool, bool]:
        """
        Check if token (by symbol) is listed on main or secondary exchanges.
        Returns (on_main_exchanges, on_secondary_exchanges).
        """
        if not symbol or not symbol.strip():
            return False, False
        s = symbol.strip().upper()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT exchange FROM exchange_announcements
                WHERE event_type IN ('spot_listing', 'futures_listing')
                AND (UPPER(TRIM(symbol)) = ? OR UPPER(TRIM(token)) = ?)
                ORDER BY created_at DESC LIMIT ?
                """,
                (s, s, count),
            )
            exchanges = {r[0] for r in cur.fetchall()}
        on_main = bool(exchanges & self.MAIN_EXCHANGES)
        on_secondary = bool(exchanges & self.SECONDARY_EXCHANGES)
        return on_main, on_secondary

    def _backfill_public_signal_ids(self, conn) -> None:
        for _tbl in ("scored_signals", "engine_signals", "chain_signals"):
            cur_bf = self._ex(
                conn,
                f"""
                SELECT id FROM {_tbl}
                WHERE public_signal_id IS NULL OR TRIM(public_signal_id) = ''
                """,
            )
            for (_rid,) in cur_bf.fetchall():
                self._ex(
                    conn,
                    f"UPDATE {_tbl} SET public_signal_id = ? WHERE id = ?",
                    (new_public_signal_ulid(), int(_rid)),
                )

    def init_signals_db(self):
        """Initialize Phase 2 scored_signals and pushed_signals tables."""
        with self._connect() as conn:
            from . import signals_schema_pg

            for stmt in signals_schema_pg.INIT_STATEMENTS:
                self._ex(conn, stmt)
            self._backfill_public_signal_ids(conn)
            self._execution_intents_migrate_legacy_states(conn)

    def ingest_has_succeeded(
        self, job_type: str, idempotency_key: str
    ) -> bool:
        """D-01：某作业是否已成功跑过（跨进程幂等）。"""
        self.init_signals_db()
        jt = (job_type or "").strip()
        ik = (idempotency_key or "").strip()
        if not jt or not ik:
            return False
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT status FROM ingest_runs
                WHERE job_type = ? AND idempotency_key = ?
                """,
                (jt, ik),
            )
            row = cur.fetchone()
            return row is not None and row[0] == "succeeded"

    def ingest_mark_success(self, job_type: str, idempotency_key: str) -> None:
        self.init_signals_db()
        jt = (job_type or "").strip()
        ik = (idempotency_key or "").strip()
        if not jt or not ik:
            raise ValueError("job_type and idempotency_key required")
        with self._connect() as conn:
            self._ex(conn, 
                """
                INSERT INTO ingest_runs (
                    job_type, idempotency_key, status, attempts, last_error, updated_at
                )
                VALUES (?, ?, 'succeeded', 0, NULL, (CURRENT_TIMESTAMP)::TEXT)
                ON CONFLICT(job_type, idempotency_key) DO UPDATE SET
                    status = 'succeeded',
                    attempts = 0,
                    last_error = NULL,
                    updated_at = (CURRENT_TIMESTAMP)::TEXT
                """,
                (jt, ik),
            )

    def ingest_mark_failure(
        self, job_type: str, idempotency_key: str, error: str
    ) -> None:
        """记录失败（递增 attempts），供观测与后续扩展退避。"""
        self.init_signals_db()
        jt = (job_type or "").strip()
        ik = (idempotency_key or "").strip()
        err = (error or "").strip() or "error"
        if not jt or not ik:
            raise ValueError("job_type and idempotency_key required")
        with self._connect() as conn:
            self._ex(conn, 
                """
                INSERT INTO ingest_runs (
                    job_type, idempotency_key, status, attempts, last_error, updated_at
                )
                VALUES (?, ?, 'failed', 1, ?, (CURRENT_TIMESTAMP)::TEXT)
                ON CONFLICT(job_type, idempotency_key) DO UPDATE SET
                    status = 'failed',
                    attempts = COALESCE(attempts, 0) + 1,
                    last_error = EXCLUDED.last_error,
                    updated_at = (CURRENT_TIMESTAMP)::TEXT
                """,
                (jt, ik, err[:2000]),
            )

    def feedback_insert(self, chat_id: int, category: str, body: str) -> int:
        """用户反馈入库（闭环 SLI；运营可 SQL / 导出统计）。"""
        self.init_signals_db()
        cid = int(chat_id)
        cat = (category or "").strip()[:64] or "general"
        bod = (body or "").strip()
        if not bod:
            raise ValueError("feedback body required")
        bod = bod[:4000]
        sql_ins = """
            INSERT INTO user_feedback (chat_id, category, body)
            VALUES (?, ?, ?)
            """
        with self._connect() as conn:
            cur = self._ex(conn, sql_ins + " RETURNING id", (cid, cat, bod))
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def agent_try_consume_turn(
        self, api_key: str, *, limit_per_day: int
    ) -> tuple[bool, int]:
        """
        HTTP Agent 每 API Key 每日轮次（UTC 日历日）。limit<=0 表示不限制（调用方应跳过）。
        未超限则 +1 并返回 (True, new_count)，否则 (False, current)。
        key 以 SHA256 指纹存储，不落库明文。
        """
        self.init_signals_db()
        raw = (api_key or "").strip()
        if not raw:
            raise ValueError("api_key required")
        lim = int(limit_per_day)
        if lim <= 0:
            return True, 0
        lim = max(1, min(50_000, lim))
        key_fp = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT turns FROM api_agent_daily
                WHERE key_fp = ? AND day_utc = ?
                """,
                (key_fp, day),
            )
            row = cur.fetchone()
            current = int(row[0]) if row else 0
            if current >= lim:
                return False, current
            self._ex(conn, 
                """
                INSERT INTO api_agent_daily (key_fp, day_utc, turns)
                VALUES (?, ?, 1)
                ON CONFLICT(key_fp, day_utc) DO UPDATE SET
                    turns = api_agent_daily.turns + 1
                """,
                (key_fp, day),
            )
            return True, current + 1

    def was_signal_pushed_recently(
        self, token_address: str, chain: str, tier: str, hours: int = 24
    ) -> bool:
        """Check if we already pushed this signal at this tier within the window."""
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT pushed_at FROM pushed_signals
                WHERE token_address = ? AND chain = ? AND tier = ?
                """,
                (token_address, chain, tier),
            )
            row = cur.fetchone()
        if not row:
            return False
        pushed = _parse_stored_utc(row[0])
        if pushed is None:
            return False
        return datetime.now(timezone.utc) - pushed < timedelta(hours=hours)

    def mark_signal_pushed(
        self, token_address: str, chain: str, tier: str
    ) -> None:
        """Record that we pushed this signal (UTC, SQLite-comparable format)."""
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._ex(
                conn,
                """
                INSERT INTO pushed_signals (token_address, chain, tier, pushed_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (token_address, chain) DO UPDATE SET
                    tier = EXCLUDED.tier,
                    pushed_at = EXCLUDED.pushed_at
                """,
                (token_address, chain, tier, ts),
            )

    def save_scored_signal(self, signal: "ScoredSignal") -> int | None:
        """Save or replace a scored signal; return scored_signals.id."""
        _applied = getattr(signal, "feature_applied", None) or ()
        prov_obj: dict[str, Any] = signal_feature_provenance(
            pipeline_segment="chain_scored_signal_v1",
            applied=_applied,
        )
        _extra = getattr(signal, "market_feature_extra", None) or {}
        if isinstance(_extra, dict) and _extra:
            prov_obj.update(_extra)
        prov = json.dumps(prov_obj, ensure_ascii=False)
        ulid_new = new_public_signal_ulid()
        chain_j, x_j = _scored_aux_json(signal)
        with self._connect() as conn:
            try:
                self._ex(conn, 
                    """
                    INSERT INTO scored_signals
                    (token_address, chain, symbol, chain_score, x_score, exchange_score,
                     total_score, tier, on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
                     chain_signal_json, x_signal_json, provenance_json, public_signal_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(token_address, chain) DO UPDATE SET
                        symbol = EXCLUDED.symbol,
                        chain_score = EXCLUDED.chain_score,
                        x_score = EXCLUDED.x_score,
                        exchange_score = EXCLUDED.exchange_score,
                        total_score = EXCLUDED.total_score,
                        tier = EXCLUDED.tier,
                        on_main_exchanges = EXCLUDED.on_main_exchanges,
                        on_secondary_exchanges = EXCLUDED.on_secondary_exchanges,
                        dex_url = EXCLUDED.dex_url,
                        scored_at = EXCLUDED.scored_at,
                        chain_signal_json = EXCLUDED.chain_signal_json,
                        x_signal_json = EXCLUDED.x_signal_json,
                        provenance_json = EXCLUDED.provenance_json,
                        public_signal_id = COALESCE(scored_signals.public_signal_id,
                                                    EXCLUDED.public_signal_id)
                    """,
                    (
                        signal.token_address,
                        signal.chain,
                        signal.symbol,
                        signal.chain_score,
                        signal.x_score,
                        signal.exchange_score,
                        signal.total_score,
                        signal.tier.value,
                        1 if signal.on_main_exchanges else 0,
                        1 if signal.on_secondary_exchanges else 0,
                        signal.dex_url,
                        signal.scored_at,
                        chain_j,
                        x_j,
                        prov,
                        ulid_new,
                    ),
                )
                cur = self._ex(conn, 
                    "SELECT id FROM scored_signals WHERE token_address = ? AND chain = ?",
                    (signal.token_address, signal.chain),
                )
                row = cur.fetchone()
                return int(row[0]) if row else None
            except Exception as e:
                if self._is_db_exception(e):
                    return None
                raise

    def update_scored_signal_intelligence_assessment_id(
        self,
        scored_signal_id: int,
        intelligence_assessment_id: int,
    ) -> bool:
        """002：链上快照行回填 ``intelligence_assessment_id``。"""
        sid = int(scored_signal_id)
        aid = int(intelligence_assessment_id)
        if sid < 1 or aid < 1:
            return False
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(
                conn,
                """
                UPDATE scored_signals
                SET intelligence_assessment_id = ?
                WHERE id = ?
                """,
                (aid, sid),
            )
            return cur.rowcount > 0

    def record_chain_signal_emission(
        self,
        scored_signal_id: int,
        signal: "ScoredSignal",
        *,
        emit_reason: str = "telegram",
        intelligence_assessment_id: int | None = None,
    ) -> int:
        """One row per Webhook/「对外信号」发射，与 exchange_signals 对齐。"""
        reason = (emit_reason or "telegram").strip()[:48] or "telegram"
        pub = new_public_signal_ulid()
        i2s = intelligence_assessment_id
        if i2s is None:
            snap = self.api_get_scored_signal_by_id(int(scored_signal_id))
            if snap is not None:
                raw = snap.get("intelligence_assessment_id")
                if raw is not None:
                    try:
                        i2s = int(raw)
                    except (TypeError, ValueError):
                        i2s = None
        if i2s is not None and i2s < 1:
            i2s = None

        with self._connect() as conn:
            sql_ins = """
                INSERT INTO chain_signals (
                    scored_signal_id, schema_version, token_address, chain, symbol, tier,
                    total_score, chain_score, x_score, exchange_score,
                    on_main_exchanges, on_secondary_exchanges, dex_url, scored_at, emit_reason,
                    public_signal_id, intelligence_assessment_id
                ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
            params = (
                scored_signal_id,
                signal.token_address,
                signal.chain,
                signal.symbol,
                signal.tier.value,
                signal.total_score,
                signal.chain_score,
                signal.x_score,
                signal.exchange_score,
                1 if signal.on_main_exchanges else 0,
                1 if signal.on_secondary_exchanges else 0,
                signal.dex_url,
                signal.scored_at,
                reason,
                pub,
                i2s,
            )
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def api_list_chain_signals(
        self, *, after_id: int = 0, limit: int = 50
    ) -> List[dict]:
        limit = max(1, min(200, int(limit)))
        after_id = max(0, int(after_id))
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, scored_signal_id, schema_version, token_address, chain, symbol, tier,
                       total_score, chain_score, x_score, exchange_score,
                       on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
                       emit_reason, public_signal_id, intelligence_assessment_id, created_at
                FROM chain_signals
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (after_id, limit),
            )
            return self._mkdicts(cur, cur.fetchall())

    def api_get_chain_signal_by_scored_signal_id(
        self, scored_signal_id: int
    ) -> dict | None:
        """按 scored_signals.id 查链上发射记录；多行时取 id 最大一条。"""
        sid = int(scored_signal_id)
        if sid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, scored_signal_id, schema_version, token_address, chain, symbol, tier,
                       total_score, chain_score, x_score, exchange_score,
                       on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
                       emit_reason, public_signal_id, intelligence_assessment_id, created_at
                FROM chain_signals
                WHERE scored_signal_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (sid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_chain_signal_by_id(self, chain_signal_id: int) -> dict | None:
        cid = int(chain_signal_id)
        if cid < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, scored_signal_id, schema_version, token_address, chain, symbol, tier,
                       total_score, chain_score, x_score, exchange_score,
                       on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
                       emit_reason, public_signal_id, intelligence_assessment_id, created_at
                FROM chain_signals
                WHERE id = ?
                LIMIT 1
                """,
                (cid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def api_get_chain_signal_by_public_id(self, public_signal_id: str) -> dict | None:
        """按 ``public_signal_id``（链上发射行 ULID）查 ``chain_signals`` 单行。"""
        pid = (public_signal_id or "").strip()
        if len(pid) < 16:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, scored_signal_id, schema_version, token_address, chain, symbol, tier,
                       total_score, chain_score, x_score, exchange_score,
                       on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
                       emit_reason, public_signal_id, intelligence_assessment_id, created_at
                FROM chain_signals
                WHERE public_signal_id = ?
                LIMIT 1
                """,
                (pid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def strategy_create(
        self,
        *,
        strategy_id: str,
        version: int = 1,
        status: str = "draft",
        entry_expr: str,
        exit_expr: str,
        position_size: str = "1",
        owner_user_id: str | None = None,
    ) -> int:
        """持久化策略草稿；expr 为 JSON 字符串，须经沙箱校验。"""
        sid = (strategy_id or "").strip()
        if not sid:
            raise ValueError("strategy_id required")
        ver = int(version)
        if ver < 1:
            raise ValueError("version must be >= 1")
        st = (status or "draft").strip().lower()
        if st not in ("draft", "active", "archived"):
            raise ValueError("status must be draft, active, or archived")
        try:
            entry_rule = json.loads(entry_expr)
            exit_rule = json.loads(exit_expr)
        except json.JSONDecodeError as e:
            raise ValueError(f"invalid strategy JSON: {e}") from e
        try:
            validate_rule(entry_rule)
            validate_rule(exit_rule)
        except StrategyExprError as e:
            raise ValueError(str(e)) from e
        _validate_position_size_str(position_size)
        self.init_signals_db()
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO strategies (
                    strategy_id, version, status, entry_expr, exit_expr,
                    position_size, owner_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """
            params = (
                sid,
                ver,
                st,
                entry_expr,
                exit_expr,
                (position_size or "1").strip(),
                (owner_user_id or "").strip() or None,
            )
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def strategy_get(self, *, strategy_id: str, version: int) -> dict | None:
        self.init_signals_db()
        sid = (strategy_id or "").strip()
        if not sid:
            return None
        ver = int(version)
        if ver < 1:
            return None
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, strategy_id, version, status, entry_expr, exit_expr,
                       position_size, owner_user_id, created_at
                FROM strategies
                WHERE strategy_id = ? AND version = ?
                LIMIT 1
                """,
                (sid, ver),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def strategy_list(
        self,
        *,
        owner_user_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> List[dict]:
        self.init_signals_db()
        lim = max(1, min(500, int(limit)))
        where: list[str] = []
        args: list[Any] = []
        if owner_user_id is not None and str(owner_user_id).strip():
            where.append("owner_user_id = ?")
            args.append(str(owner_user_id).strip())
        if status is not None and str(status).strip():
            where.append("LOWER(status) = LOWER(?)")
            args.append(str(status).strip())
        sql = """
                SELECT id, strategy_id, version, status, entry_expr, exit_expr,
                       position_size, owner_user_id, created_at
                FROM strategies
            """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(lim)
        with self._connect() as conn:
            cur = self._ex(conn, sql, tuple(args))
            return self._mkdicts(cur, cur.fetchall())

    def backtest_insert(
        self,
        *,
        strategy_id: str,
        strategy_version: int,
        feature_manifest_hash: str,
    ) -> int:
        sid = (strategy_id or "").strip()
        if not sid:
            raise ValueError("strategy_id required")
        ver = int(strategy_version)
        if ver < 1:
            raise ValueError("strategy_version must be >= 1")
        h = (feature_manifest_hash or "").strip()
        if len(h) < 8 or len(h) > 256:
            raise ValueError("feature_manifest_hash must be 8..256 chars")
        self.init_signals_db()
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO backtest_runs (
                    strategy_id, strategy_version, feature_manifest_hash, status
                ) VALUES (?, ?, ?, 'queued')
                """
            params = (sid, ver, h)
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def backtest_get_by_id(self, run_id: int) -> dict | None:
        rid = int(run_id)
        if rid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, strategy_id, strategy_version, feature_manifest_hash,
                       status, metrics_json, error_message, created_at, finished_at
                FROM backtest_runs
                WHERE id = ?
                LIMIT 1
                """,
                (rid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def backtest_list(
        self,
        *,
        strategy_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """按 id 逆序列出回测运行（F-04 列表）。"""
        lim = max(1, min(200, int(limit)))
        self.init_signals_db()
        where: list[str] = []
        args: list[Any] = []
        sid = (strategy_id or "").strip()
        if sid:
            where.append("strategy_id = ?")
            args.append(sid)
        sql = """
                SELECT id, strategy_id, strategy_version, feature_manifest_hash,
                       status, metrics_json, error_message, created_at, finished_at
                FROM backtest_runs
            """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(lim)
        with self._connect() as conn:
            cur = self._ex(conn, sql, tuple(args))
            return self._mkdicts(cur, cur.fetchall())

    def backtest_set_running(self, run_id: int) -> None:
        self.init_signals_db()
        with self._connect() as conn:
            self._ex(conn, 
                """
                UPDATE backtest_runs SET status = 'running' WHERE id = ?
                """,
                (int(run_id),),
            )

    def backtest_finish(
        self,
        run_id: int,
        *,
        status: str,
        metrics: dict | None,
        error: str | None,
    ) -> None:
        st = (status or "").strip().lower()
        if st not in ("succeeded", "failed"):
            raise ValueError("status must be succeeded or failed")
        finished = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        mj = (
            json.dumps(metrics, ensure_ascii=False)
            if metrics is not None
            else None
        )
        err: str | None = None
        if error is not None:
            t = str(error).strip()
            err = t[:500] if t else None
        self.init_signals_db()
        with self._connect() as conn:
            self._ex(conn, 
                """
                UPDATE backtest_runs
                SET status = ?, metrics_json = ?, error_message = ?, finished_at = ?
                WHERE id = ?
                """,
                (st, mj, err, finished, int(run_id)),
            )

    def _execution_intents_migrate_legacy_states(self, conn) -> None:
        """将 T-060 旧状态字面值迁移为 Execution OS 规范状态（幂等）。"""
        for old, new in (
            ("pending_confirm", "risk_review"),
            ("confirmed", "approved"),
            ("cancelled", "canceled"),
        ):
            try:
                self._ex(
                    conn,
                    "UPDATE execution_intents SET state = ? WHERE state = ?",
                    (new, old),
                )
            except Exception:
                pass

    def intent_create(
        self,
        *,
        user_id: str,
        exchange: str,
        symbol: str,
        side: str,
        quantity: str,
        risk_checks_json: str | None = None,
    ) -> int:
        """新建 INTENT，初始 `draft`（T-060）。"""
        self.init_signals_db()
        uid = (user_id or "").strip()
        ex = (exchange or "").strip()
        sym = (symbol or "").strip()
        sd = (side or "").strip().lower()
        qty = (quantity or "").strip()
        if not uid or not ex or not sym or not qty:
            raise ValueError("user_id, exchange, symbol, quantity required")
        if sd not in ("buy", "sell"):
            raise ValueError("side must be buy or sell")
        rj = risk_checks_json if risk_checks_json is not None else "[]"
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO execution_intents (
                    user_id, exchange, symbol, side, quantity,
                    state, risk_checks_json
                ) VALUES (?, ?, ?, ?, ?, 'draft', ?)
                """
            params = (uid, ex, sym, sd, qty, rj)
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def intent_get_by_id(self, intent_id: int) -> dict[str, Any] | None:
        iid = int(intent_id)
        if iid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, user_id, exchange, symbol, side, quantity, state,
                       risk_checks_json, error_message, confirmed_at,
                       dry_run_submit_json, created_at, updated_at
                FROM execution_intents
                WHERE id = ?
                LIMIT 1
                """,
                (iid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def intent_list(
        self,
        *,
        user_id: str | None = None,
        state: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """按 id 逆序列出 INTENT；``user_id`` / ``state`` 可选过滤（F-05 只读列表）。"""
        lim = max(1, min(200, int(limit)))
        self.init_signals_db()
        conditions: list[str] = []
        params: list[Any] = []
        uid_raw = (user_id or "").strip()
        if uid_raw:
            conditions.append("user_id = ?")
            params.append(uid_raw)
        st_raw = (state or "").strip().lower()
        if st_raw:
            conditions.append("state = ?")
            params.append(st_raw)
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        sql = f"""
                SELECT id, user_id, exchange, symbol, side, quantity, state,
                       risk_checks_json, error_message, confirmed_at,
                       dry_run_submit_json, created_at, updated_at
                FROM execution_intents
                {where}
                ORDER BY id DESC
                LIMIT ?
                """
        params.append(lim)
        with self._connect() as conn:
            cur = self._ex(conn, sql, tuple(params))
            rows = cur.fetchall()
            return self._mkdicts(cur, rows)

    def intent_set_dry_run_submit(
        self, intent_id: int, *, payload: dict[str, Any]
    ) -> None:
        """将纸面 submit 审计 JSON 写入 INTENT（与 ``SIGNALX_INTENT_LOG_DRY_RUN_SUBMIT`` 配套）。"""
        iid = int(intent_id)
        if iid < 1:
            raise ValueError("intent_id must be >= 1")
        self.init_signals_db()
        blob = json.dumps(payload, ensure_ascii=False)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._ex(conn, 
                """
                UPDATE execution_intents
                SET dry_run_submit_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (blob, now, iid),
            )

    def execution_plan_upsert_for_intent(
        self,
        intent_id: int,
        *,
        plan_json: str,
        risk_verdict_json: str,
    ) -> None:
        """每个 INTENT 最多一条执行计划；重写为删除后插入（SQLite/PG 行为一致）。"""
        self.init_signals_db()
        iid = int(intent_id)
        if iid < 1:
            raise ValueError("intent_id must be >= 1")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._ex(conn, "DELETE FROM execution_plans WHERE intent_id = ?", (iid,))
            self._ex(conn, 
                """
                INSERT INTO execution_plans (
                    intent_id, plan_json, risk_verdict_json, updated_at
                ) VALUES (?, ?, ?, ?)
                """,
                (iid, plan_json, risk_verdict_json, now),
            )

    def execution_plan_get_for_intent(
        self, intent_id: int
    ) -> dict[str, Any] | None:
        iid = int(intent_id)
        if iid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, intent_id, plan_json, risk_verdict_json,
                       created_at, updated_at
                FROM execution_plans
                WHERE intent_id = ?
                LIMIT 1
                """,
                (iid,),
            )
            row = cur.fetchone()
            if not row:
                return None
            d = self._mkdict(cur, row)
            plan_obj: dict[str, Any] = {}
            rv_obj: dict[str, Any] = {}
            pj = d.get("plan_json")
            rj = d.get("risk_verdict_json")
            if isinstance(pj, str):
                try:
                    plan_obj = json.loads(pj)
                except json.JSONDecodeError:
                    plan_obj = {}
            if isinstance(rj, str):
                try:
                    rv_obj = json.loads(rj)
                except json.JSONDecodeError:
                    rv_obj = {}
            return {
                "plan_id": d.get("id"),
                "intent_id": d.get("intent_id"),
                "plan": plan_obj,
                "risk_verdict": rv_obj,
                "created_at": d.get("created_at"),
                "updated_at": d.get("updated_at"),
            }

    def execution_outcome_upsert(
        self, intent_id: int, *, outcome_json: str
    ) -> None:
        """执行终局快照（Post-trade 入口）；每 INTENT 至多一条，重写为删后插。"""
        self.init_signals_db()
        iid = int(intent_id)
        if iid < 1:
            raise ValueError("intent_id must be >= 1")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._ex(
                conn,
                "DELETE FROM execution_intent_outcomes WHERE intent_id = ?",
                (iid,),
            )
            self._ex(conn, 
                """
                INSERT INTO execution_intent_outcomes (
                    intent_id, outcome_json, updated_at
                ) VALUES (?, ?, ?)
                """,
                (iid, outcome_json, now),
            )

    def execution_outcome_get_for_intent(
        self, intent_id: int
    ) -> dict[str, Any] | None:
        iid = int(intent_id)
        if iid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT intent_id, outcome_json, created_at, updated_at
                FROM execution_intent_outcomes
                WHERE intent_id = ?
                LIMIT 1
                """,
                (iid,),
            )
            row = cur.fetchone()
            if not row:
                return None
            d = self._mkdict(cur, row)
            body: dict[str, Any] = {}
            oj = d.get("outcome_json")
            if isinstance(oj, str):
                try:
                    body = json.loads(oj)
                except json.JSONDecodeError:
                    body = {}
            return {
                "intent_id": d.get("intent_id"),
                "outcome": body,
                "created_at": d.get("created_at"),
                "updated_at": d.get("updated_at"),
            }

    def oms_legs_replace_for_intent(
        self,
        intent_id: int,
        child_orders: list[dict[str, Any]],
        *,
        venue: str,
    ) -> None:
        """以执行计划子单重写 INTENT 下挂单腿（OMS 占位；重复 start_execution 可覆盖）。"""
        self.init_signals_db()
        iid = int(intent_id)
        if iid < 1:
            raise ValueError("intent_id must be >= 1")
        ven = (venue or "").strip()[:64]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._ex(conn, "DELETE FROM execution_order_legs WHERE intent_id = ?", (iid,))
            for co in child_orders:
                if not isinstance(co, dict):
                    continue
                try:
                    idx = int(co.get("sequence") or co.get("leg_index") or 0)
                except (TypeError, ValueError):
                    idx = 0
                if idx < 1:
                    continue
                ot = str(co.get("type") or "limit").strip()[:32] or "limit"
                try:
                    sz = float(co.get("size") or 0.0)
                except (TypeError, ValueError):
                    sz = 0.0
                pv = co.get("price")
                price_s: str | None
                if pv is None:
                    price_s = None
                else:
                    price_s = str(pv)[:64]
                meta = json.dumps({}, ensure_ascii=False)
                self._ex(conn, 
                    """
                    INSERT INTO execution_order_legs (
                        intent_id, leg_index, venue, order_type, size, price,
                        state, meta_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'created', ?, ?)
                    """,
                    (iid, idx, ven, ot, sz, price_s, meta, now),
                )

    def oms_legs_list_for_intent(self, intent_id: int) -> list[dict[str, Any]]:
        iid = int(intent_id)
        if iid < 1:
            return []
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, intent_id, leg_index, venue, order_type, size, price,
                       state, external_order_id, meta_json, created_at, updated_at
                FROM execution_order_legs
                WHERE intent_id = ?
                ORDER BY leg_index ASC
                """,
                (iid,),
            )
            rows = cur.fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                d = self._mkdict(cur, row)
                meta: dict[str, Any] = {}
                mj = d.get("meta_json")
                if isinstance(mj, str):
                    try:
                        meta = json.loads(mj)
                    except json.JSONDecodeError:
                        meta = {}
                price_out: float | None = None
                ps = d.get("price")
                if ps is not None and str(ps).strip():
                    try:
                        price_out = float(str(ps))
                    except ValueError:
                        pass
                out.append(
                    {
                        "leg_id": d.get("id"),
                        "intent_id": d.get("intent_id"),
                        "leg_index": d.get("leg_index"),
                        "venue": d.get("venue"),
                        "order_type": d.get("order_type"),
                        "size": d.get("size"),
                        "price": price_out,
                        "state": d.get("state"),
                        "external_order_id": d.get("external_order_id"),
                        "meta": meta,
                        "created_at": d.get("created_at"),
                        "updated_at": d.get("updated_at"),
                    }
                )
            return out

    def oms_leg_patch_after_submit(
        self,
        intent_id: int,
        leg_index: int,
        *,
        external_order_id: str | None = None,
        state: str | None = None,
        meta_patch: dict[str, Any] | None = None,
    ) -> None:
        """子单腿纸面/真实报单回调：写 external_order_id、状态、合并 meta。"""
        self.init_signals_db()
        iid = int(intent_id)
        li = int(leg_index)
        if iid < 1 or li < 1:
            return
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = self._ex(
                conn,
                """
                SELECT meta_json, state, external_order_id
                FROM execution_order_legs
                WHERE intent_id = ? AND leg_index = ?
                LIMIT 1
                """,
                (iid, li),
            )
            row = cur.fetchone()
            if not row:
                return
            d = self._mkdict(cur, row)
            meta: dict[str, Any] = {}
            mj = d.get("meta_json")
            if isinstance(mj, str):
                try:
                    meta = json.loads(mj)
                except json.JSONDecodeError:
                    meta = {}
            if meta_patch:
                meta.update(meta_patch)
            meta.setdefault("last_submit_at_utc", now_iso)
            cur_st = str(d.get("state") or "created").strip().lower()[:32]
            new_st = (state or cur_st).strip().lower()[:32]
            ex: str | None = d.get("external_order_id")
            if ex is not None:
                ex = str(ex).strip() or None
            if external_order_id is not None:
                ee = str(external_order_id).strip()
                ex = ee[:128] if ee else None
            self._ex(
                conn,
                """
                UPDATE execution_order_legs SET
                    external_order_id = ?,
                    state = ?,
                    meta_json = ?,
                    updated_at = ?
                WHERE intent_id = ? AND leg_index = ?
                """,
                (
                    ex,
                    new_st,
                    json.dumps(meta, ensure_ascii=False),
                    now,
                    iid,
                    li,
                ),
            )

    def oms_legs_bulk_set_state(
        self,
        intent_id: int,
        new_state: str,
        *,
        from_states: frozenset[str] | None = None,
    ) -> int:
        """
        批量更新某 INTENT 下子单腿状态（如 finished / abort 收口）。
        ``from_states`` 非空时仅更新处于这些状态的行；返回受影响行数（尽力统计）。
        """
        self.init_signals_db()
        iid = int(intent_id)
        if iid < 1:
            return 0
        ns = (new_state or "").strip().lower()[:32]
        if not ns:
            return 0
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            if from_states:
                states = tuple(
                    (s or "").strip().lower()[:32]
                    for s in from_states
                    if (s or "").strip()
                )
                if not states:
                    return 0
                ph = ",".join(["?"] * len(states))
                cur = self._ex(
                    conn,
                    f"""
                    UPDATE execution_order_legs SET state = ?, updated_at = ?
                    WHERE intent_id = ? AND state IN ({ph})
                    """,
                    (ns, now, iid) + states,
                )
            else:
                cur = self._ex(
                    conn,
                    """
                    UPDATE execution_order_legs SET state = ?, updated_at = ?
                    WHERE intent_id = ?
                    """,
                    (ns, now, iid),
                )
            rc = getattr(cur, "rowcount", None)
            return int(rc) if rc is not None else 0

    def os_audit_append(
        self,
        run_id: str,
        phase: str,
        detail: str,
        refs: dict[str, Any] | None = None,
    ) -> int:
        """写入一条 OS 阶段审计（管道 / 编排 cross-cutting）。"""
        self.init_signals_db()
        rid = (run_id or "").strip() or "unknown"
        ph = (phase or "").strip()[:128] or "unknown"
        det = (detail or "").strip()[:4000] or ""
        blob = json.dumps(refs or {}, ensure_ascii=False)
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO os_audit_events (run_id, phase, detail, refs_json)
                VALUES (?, ?, ?, ?)
                """
            params = (rid, ph, det, blob)
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def intent_apply_action(self, intent_id: int, action: str) -> dict[str, Any]:
        """合法动作下推进状态；`confirm` 进入 ``approved`` 时写入 `confirmed_at`（UTC）。"""
        from ...risk.intent.intent_fsm import normalize_intent_state, resolve_transition

        row = self.intent_get_by_id(intent_id)
        if row is None:
            raise ValueError("intent not found")
        cur_st = normalize_intent_state(str(row["state"] or ""))
        new_st = resolve_transition(cur_st, action)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        confirmed_at: str | None = row.get("confirmed_at")
        if new_st == "approved":
            confirmed_at = now
        self.init_signals_db()
        with self._connect() as conn:
            self._ex(conn, 
                """
                UPDATE execution_intents
                SET state = ?, confirmed_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_st, confirmed_at, now, int(intent_id)),
            )
        out = self.intent_get_by_id(intent_id)
        if out is None:
            raise RuntimeError("intent missing after update")
        return out

    def harness_trace_insert(
        self,
        *,
        trace_kind: str,
        feature_manifest_hash: str,
        strategy_id: str,
        strategy_version: int,
        intent_id: int | None = None,
        payload: dict[str, Any] | None = None,
    ) -> int:
        """H-2：写入 Harness 验证留痕（Replay / Simulation / Risk Check）。"""
        from harness.verification.assurance import normalize_harness_trace_kind

        self.init_signals_db()
        kind = normalize_harness_trace_kind(str(trace_kind or ""))
        fh = (feature_manifest_hash or "").strip()
        sid = (strategy_id or "").strip()
        ver = int(strategy_version)
        iid = int(intent_id) if intent_id is not None else None
        pl = json.dumps(payload or {}, ensure_ascii=False)
        if not fh or not sid or ver < 1:
            raise ValueError("feature_manifest_hash, strategy_id required")
        with self._connect() as conn:
            sql_ins = """
                INSERT INTO harness_verification_traces (
                    trace_kind, intent_id, feature_manifest_hash,
                    strategy_id, strategy_version, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """
            params = (kind, iid, fh, sid, ver, pl)
            cur = self._ex(conn, sql_ins + " RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def harness_trace_count_for_intent(self, intent_id: int) -> int:
        """H-1 门禁：`intent_id` 关联的留痕条数。"""
        iid = int(intent_id)
        if iid < 1:
            return 0
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT COUNT(*) AS n FROM harness_verification_traces
                WHERE intent_id = ?
                """,
                (iid,),
            )
            row = cur.fetchone()
            return int(row[0]) if row else 0

    def harness_trace_get_by_id(self, trace_id: int) -> dict[str, Any] | None:
        tid = int(trace_id)
        if tid < 1:
            return None
        self.init_signals_db()
        with self._connect() as conn:
            cur = self._ex(conn, 
                """
                SELECT id, trace_kind, intent_id, feature_manifest_hash,
                       strategy_id, strategy_version, payload_json, created_at
                FROM harness_verification_traces
                WHERE id = ?
                LIMIT 1
                """,
                (tid,),
            )
            row = cur.fetchone()
            return self._mkdict(cur, row) if row else None

    def harness_trace_list(
        self,
        *,
        intent_id: int | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        lim = max(1, min(200, int(limit)))
        self.init_signals_db()
        with self._connect() as conn:
            if intent_id is not None and int(intent_id) >= 1:
                cur = self._ex(conn, 
                    """
                    SELECT id, trace_kind, intent_id, feature_manifest_hash,
                           strategy_id, strategy_version, payload_json, created_at
                    FROM harness_verification_traces
                    WHERE intent_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (int(intent_id), lim),
                )
            else:
                cur = self._ex(conn, 
                    """
                    SELECT id, trace_kind, intent_id, feature_manifest_hash,
                           strategy_id, strategy_version, payload_json, created_at
                    FROM harness_verification_traces
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (lim,),
                )
            return self._mkdicts(cur, cur.fetchall())
