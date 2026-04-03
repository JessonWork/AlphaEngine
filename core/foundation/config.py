"""Configuration from environment variables."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from .i18n import normalize_locale


def log_storage_connection(
    log: logging.Logger, cfg: dict, *, prefix: str = ""
) -> None:
    """启动诊断：PostgreSQL 仅记录 host 与库名，不包含口令。"""
    p = f"{prefix} " if prefix else ""
    u = urlparse((cfg.get("database_url") or "").strip())
    host = u.hostname or "?"
    target = f"{host}:{u.port}" if u.port else host
    dbname = (u.path or "/").strip("/") or "?"
    log.info("%sStorage: PostgreSQL host=%s database=%s", p, target, dbname)


def _find_project_root() -> Path | None:
    """仓库根目录（含 pyproject.toml）；从已安装包运行时可能为 None。"""
    here = Path(__file__).resolve().parent
    for _ in range(10):
        if (here / "pyproject.toml").is_file():
            return here
        if here.parent == here:
            break
        here = here.parent
    return None


def _database_url_from_env() -> str | None:
    """非空且为 postgres DSN 时返回原串，否则 None。"""
    raw = (os.environ.get("DATABASE_URL") or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if low.startswith("postgresql://") or low.startswith("postgres://"):
        return raw
    return None


def resolve_db_path(raw: str) -> str:
    """
    相对 DB_PATH 固定相对「项目根」，避免随启动时 cwd 不同而用到另一个库、订阅表像被清空。

    绝对路径保持不变；找不到项目根时退化为相对当前工作目录。
    """
    p = Path(raw.strip())
    if p.is_absolute():
        return str(p)
    root = _find_project_root()
    if root is not None:
        return str((root / p).resolve())
    return str((Path.cwd() / p).resolve())

# 常见占位符：未替换时 Telegram 会报 InvalidToken
_TELEGRAM_TOKEN_PLACEHOLDERS = frozenset(
    {
        "your_bot_token_here",
        "changeme",
        "replace_me",
        "paste_your_token_here",
    }
)


def is_plausible_telegram_bot_token(token: str) -> bool:
    """
    基本校验，避免 .env 里仍是示例值就跑起来刷一堆堆栈。
    真实 token 形如：123456789:AAFQ...（数字:字母数字下划线连字符）
    """
    if not token or not str(token).strip():
        return False
    t = str(token).strip()
    if t.lower() in _TELEGRAM_TOKEN_PLACEHOLDERS:
        return False
    if ":" not in t:
        return False
    left, right = t.split(":", 1)
    if not left.isdigit() or len(left) < 5:
        return False
    if len(right) < 25:
        return False
    return True


def _parse_tier_set(env_key: str, default_csv: str) -> frozenset[str]:
    """Parse S,A,B,C from comma-separated env; empty/invalid → default S,A."""
    raw = os.environ.get(env_key, default_csv) or default_csv
    tiers = {x.strip().upper() for x in raw.split(",") if x.strip()}
    tiers = {t for t in tiers if t in ("S", "A", "B", "C")}
    if not tiers:
        return frozenset({"S", "A"})
    return frozenset(tiers)


def get_config():
    """Load config from environment."""
    alert_mode = (
        os.environ.get("TELEGRAM_ALERT_MODE", "instant") or "instant"
    ).strip().lower()
    if alert_mode not in ("instant", "digest", "both"):
        alert_mode = "instant"

    _tiers = [
        t.strip().upper()
        for t in (os.environ.get("DIGEST_CHAIN_TIERS", "S,A") or "").split(",")
        if t.strip()
    ]
    if not _tiers:
        _tiers = ["S", "A"]
    digest_tiers = [t for t in _tiers if t in ("S", "A", "B", "C")]
    instant_exchange_tiers = _parse_tier_set(
        "INSTANT_EXCHANGE_TIERS", "S,A"
    )
    instant_chain_tiers = _parse_tier_set("INSTANT_CHAIN_TIERS", "S,A")
    _dh = int(os.environ.get("DIGEST_CRON_HOUR", "9"))
    _dm = int(os.environ.get("DIGEST_CRON_MINUTE", "0"))
    digest_hour = max(0, min(23, _dh))
    digest_minute = max(0, min(59, _dm))

    _db_raw = os.environ.get("DB_PATH", "./data/alphaengine.db") or "./data/alphaengine.db"
    database_url = _database_url_from_env()
    db_path = resolve_db_path(_db_raw)

    if not database_url:
        raise RuntimeError(
            "必须设置 DATABASE_URL（postgresql://… 或 postgres://…）；本系统不再支持 SQLite 存储。"
        )
    storage_uri = database_url
    storage_backend = "postgresql"

    _gn = os.environ.get("GECKO_TERMINAL_NETWORKS", "eth,bsc") or "eth,bsc"
    gecko_terminal_networks = [
        x.strip().lower() for x in _gn.split(",") if x.strip()
    ]
    if not gecko_terminal_networks:
        gecko_terminal_networks = ["eth", "bsc"]

    _gte = (os.environ.get("SIGNALX_GECKO_TERMINAL_ENABLED", "1") or "1").strip().lower()
    gecko_terminal_enabled = _gte in ("1", "true", "yes", "on")

    push_style = (
        os.environ.get("TELEGRAM_PUSH_STYLE", "template") or "template"
    ).strip().lower()
    if push_style not in ("template", "llm"):
        push_style = "template"

    _lto = os.environ.get("LLM_TIMEOUT_SECONDS", "60") or "60"
    try:
        llm_timeout_seconds = max(15.0, min(180.0, float(_lto)))
    except ValueError:
        llm_timeout_seconds = 60.0

    _wto = os.environ.get("WEBHOOK_TIMEOUT_SECONDS", "10") or "10"
    try:
        webhook_timeout_seconds = max(1.0, min(120.0, float(_wto)))
    except ValueError:
        webhook_timeout_seconds = 10.0

    admin_chat_ids: set[int] = set()
    for part in (os.environ.get("SIGNALX_ADMIN_CHAT_IDS", "") or "").split(","):
        p = part.strip()
        if not p:
            continue
        try:
            admin_chat_ids.add(int(p))
        except ValueError:
            continue
    _qh = (os.environ.get("QUIET_HOURS", "") or "").strip() or None
    _qhtz = (
        (os.environ.get("QUIET_HOURS_TIMEZONE", "") or "").strip()
        or os.environ.get("DIGEST_TIMEZONE", "Asia/Shanghai")
        or "Asia/Shanghai"
    )

    _usdt_addr = (os.environ.get("SIGNALX_USDT_DEPOSIT_ADDRESS", "") or "").strip()
    _usdt_net = (os.environ.get("SIGNALX_USDT_NETWORK", "") or "").strip()
    _pay_prov = (os.environ.get("SIGNALX_CRYPTO_PAY_PROVIDER", "") or "").strip()
    _pay_sol = (os.environ.get("SIGNALX_PAY_USDT_SOLANA", "") or "").strip()
    _pay_ton = (os.environ.get("SIGNALX_PAY_USDT_TON", "") or "").strip()
    _pay_tron = (os.environ.get("SIGNALX_PAY_USDT_TRON", "") or "").strip()
    _poly_same = (
        (os.environ.get("SIGNALX_PAY_POLYGON_SAME_AS_EVM", "") or "")
        .strip()
        .lower()
    )
    pay_polygon_same_as_evm = _poly_same in ("1", "true", "yes", "on")

    _pw = (os.environ.get("SIGNALX_PAYMENT_WATCH", "") or "").strip().lower()
    payment_watch_enabled = _pw in ("1", "true", "yes", "on")
    eth_rpc_url = (os.environ.get("SIGNALX_ETH_RPC_URL", "") or "").strip()
    payment_usdt_contract = (
        (os.environ.get("SIGNALX_PAYMENT_USDT_CONTRACT", "") or "").strip()
    )
    try:
        payment_min_usdt = max(
            0.000001,
            float(os.environ.get("SIGNALX_PAYMENT_MIN_USDT", "1") or "1"),
        )
    except ValueError:
        payment_min_usdt = 1.0
    try:
        payment_confirmations = max(
            1,
            int(os.environ.get("SIGNALX_PAYMENT_CONFIRMATIONS", "12") or "12"),
        )
    except ValueError:
        payment_confirmations = 12
    try:
        payment_block_chunk = max(
            100,
            min(
                8000,
                int(os.environ.get("SIGNALX_PAYMENT_BLOCK_CHUNK", "2000") or "2000"),
            ),
        )
    except ValueError:
        payment_block_chunk = 2000
    try:
        payment_poll_seconds = max(
            5.0,
            float(os.environ.get("SIGNALX_PAYMENT_POLL_SECONDS", "25") or "25"),
        )
    except ValueError:
        payment_poll_seconds = 25.0
    try:
        payment_lookback_blocks = max(
            10,
            int(
                os.environ.get("SIGNALX_PAYMENT_LOOKBACK_BLOCKS", "2000")
                or "2000"
            ),
        )
    except ValueError:
        payment_lookback_blocks = 2000

    _okx_w = (os.environ.get("SIGNALX_OKX_DEPOSIT_WATCH", "") or "").strip().lower()
    okx_deposit_watch_enabled = _okx_w in ("1", "true", "yes", "on")
    okx_api_key = (os.environ.get("SIGNALX_OKX_API_KEY", "") or "").strip()
    okx_secret_key = (os.environ.get("SIGNALX_OKX_SECRET_KEY", "") or "").strip()
    okx_passphrase = (os.environ.get("SIGNALX_OKX_PASSPHRASE", "") or "").strip()
    okx_api_base = (
        (os.environ.get("SIGNALX_OKX_API_BASE", "") or "").strip()
        or "https://www.okx.com"
    )
    _okx_sim = (os.environ.get("SIGNALX_OKX_SIMULATED", "") or "").strip().lower()
    okx_simulated = _okx_sim in ("1", "true", "yes", "on")
    okx_deposit_ccy = (
        (os.environ.get("SIGNALX_OKX_DEPOSIT_CCY", "USDT") or "USDT")
        .strip()
        .upper()
    )
    okx_deposit_chain_filter = (
        (os.environ.get("SIGNALX_OKX_DEPOSIT_CHAIN_FILTER", "") or "").strip()
    )
    okx_deposit_query_chain = (
        (os.environ.get("SIGNALX_OKX_DEPOSIT_QUERY_CHAIN", "") or "").strip()
    )
    try:
        okx_poll_seconds = max(
            15.0,
            float(os.environ.get("SIGNALX_OKX_POLL_SECONDS", "45") or "45"),
        )
    except ValueError:
        okx_poll_seconds = 45.0
    try:
        okx_deposit_limit = max(
            1,
            min(
                100,
                int(os.environ.get("SIGNALX_OKX_DEPOSIT_LIMIT", "100") or "100"),
            ),
        )
    except ValueError:
        okx_deposit_limit = 100

    gateio_api_key = (os.environ.get("SIGNALX_GATEIO_API_KEY", "") or "").strip()
    gateio_api_secret = (os.environ.get("SIGNALX_GATEIO_API_SECRET", "") or "").strip()
    gateio_api_base = (
        (os.environ.get("SIGNALX_GATEIO_API_BASE", "") or "").strip()
        or "https://api.gateio.ws"
    ).rstrip("/")
    gateio_api_test_path = (
        os.environ.get("SIGNALX_GATEIO_API_TEST_PATH", "") or ""
    ).strip() or "spot/accounts"

    _ra = (os.environ.get("SIGNALX_RESEARCH_AGENT_ENABLED", "1") or "1").strip().lower()
    research_agent_enabled = _ra in ("1", "true", "yes", "on")
    try:
        research_quota_free = max(
            0,
            min(500, int(os.environ.get("SIGNALX_RESEARCH_QUOTA_FREE", "5") or "5")),
        )
    except ValueError:
        research_quota_free = 5
    try:
        research_quota_pro = max(
            research_quota_free,
            min(5000, int(os.environ.get("SIGNALX_RESEARCH_QUOTA_PRO", "40") or "40")),
        )
    except ValueError:
        research_quota_pro = 40
    _raw_list = (
        os.environ.get("SIGNALX_RESEARCH_URL_ALLOWLIST", "")
        or "binance.com,okx.com,gate.io,bybit.com,bitget.com,htx.com,mexc.com,"
        "kucoin.com,coinbase.com,upbit.com,kraken.com,geckoterminal.com,"
        "etherscan.io,bscscan.com,polygonscan.com"
    )
    research_url_allowlist = [
        h.strip().lower() for h in _raw_list.split(",") if h.strip()
    ]
    try:
        research_fetch_max_bytes = max(
            4096,
            min(2_000_000, int(os.environ.get("SIGNALX_RESEARCH_FETCH_MAX_BYTES", "120000") or "120000")),
        )
    except ValueError:
        research_fetch_max_bytes = 120_000
    try:
        research_fetch_timeout_seconds = max(
            3.0,
            min(60.0, float(os.environ.get("SIGNALX_RESEARCH_FETCH_TIMEOUT", "15") or "15")),
        )
    except ValueError:
        research_fetch_timeout_seconds = 15.0
    try:
        research_max_tool_rounds = max(
            1,
            min(15, int(os.environ.get("SIGNALX_RESEARCH_MAX_TOOL_ROUNDS", "8") or "8")),
        )
    except ValueError:
        research_max_tool_rounds = 8
    research_openai_model = (
        (os.environ.get("OPENAI_RESEARCH_MODEL", "") or "").strip()
        or (os.environ.get("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini").strip()
    )
    try:
        research_max_output_tokens = max(
            256,
            min(8000, int(os.environ.get("SIGNALX_RESEARCH_MAX_OUTPUT_TOKENS", "2800") or "2800")),
        )
    except ValueError:
        research_max_output_tokens = 2800

    _pfa = (os.environ.get("SIGNALX_PLATFORM_AGENT", "1") or "1").strip().lower()
    platform_agent_enabled = _pfa in ("1", "true", "yes", "on")
    platform_openai_model = (os.environ.get("PLATFORM_OPENAI_MODEL", "") or "").strip()

    _poa = (
        (os.environ.get("ALPHAENGINE_PIPELINE_OS_AUDIT", "") or "")
        .strip()
        .lower()
    )
    pipeline_os_audit = _poa in ("1", "true", "yes", "on")

    _llmpc = (
        (os.environ.get("SIGNALX_LLM_PRIVATE_CHAT_ENABLED", "1") or "1")
        .strip()
        .lower()
    )
    llm_private_chat_enabled = _llmpc in ("1", "true", "yes", "on")
    try:
        llm_chat_max_history_pairs = max(
            1,
            min(20, int(os.environ.get("SIGNALX_LLM_CHAT_HISTORY_PAIRS", "6") or "6")),
        )
    except ValueError:
        llm_chat_max_history_pairs = 6

    return {
        "bot_locale": normalize_locale(os.environ.get("BOT_LOCALE")),
        "telegram_bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "db_path": db_path,
        "database_url": database_url,
        "storage_uri": storage_uri,
        "storage_backend": storage_backend,
        "scrape_interval_minutes": int(os.environ.get("SCRAPE_INTERVAL_MINUTES", "2")),
        "chain_interval_minutes": int(os.environ.get("CHAIN_INTERVAL_MINUTES", "6")),
        "apify_token": os.environ.get("APIFY_TOKEN", ""),
        "kol_usernames": [
            u.strip()
            for u in (os.environ.get("KOL_USERNAMES", "") or "").split(",")
            if u.strip()
        ],
        # instant=仅实时；digest=仅日报；both=实时 + 定时日报
        "telegram_alert_mode": alert_mode,
        "digest_hour": digest_hour,
        "digest_minute": digest_minute,
        "digest_timezone": os.environ.get("DIGEST_TIMEZONE", "Asia/Shanghai"),
        "digest_idempotency": (
            os.environ.get("SIGNALX_DIGEST_IDEMPOTENCY", "1") or "1"
        )
        .strip()
        .lower()
        in ("1", "true", "yes", "on"),
        "digest_chain_tiers": digest_tiers,
        "digest_max_exchange": int(os.environ.get("DIGEST_MAX_EXCHANGE", "40")),
        "digest_max_chain": int(os.environ.get("DIGEST_MAX_CHAIN", "25")),
        "gecko_terminal_networks": gecko_terminal_networks,
        "gecko_terminal_enabled": gecko_terminal_enabled,
        "webhook_url": (os.environ.get("WEBHOOK_URL", "") or "").strip(),
        "webhook_secret": os.environ.get("WEBHOOK_SECRET", "") or "",
        "webhook_timeout_seconds": webhook_timeout_seconds,
        # 仅当 TELEGRAM_ALERT_MODE 含 instant：到达该档才发 Telegram 即时；其它档仍入库/Webhook/日报
        "instant_exchange_tiers": instant_exchange_tiers,
        "instant_chain_tiers": instant_chain_tiers,
        # template=现有固定模板；llm=经 OpenAI 兼容 API 生成简报（需 OPENAI_API_KEY）
        "telegram_push_style": push_style,
        "openai_api_key": (os.environ.get("OPENAI_API_KEY", "") or "").strip(),
        "openai_base_url": (
            (
                os.environ.get("OPENAI_BASE_URL", "")
                or "https://api.openai.com/v1"
            )
            .strip()
            .rstrip("/")
            or "https://api.openai.com/v1"
        ),
        "openai_model": (os.environ.get("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini").strip(),
        "llm_timeout_seconds": llm_timeout_seconds,
        "research_agent_enabled": research_agent_enabled,
        "research_quota_free": research_quota_free,
        "research_quota_pro": research_quota_pro,
        "research_url_allowlist": research_url_allowlist,
        "research_fetch_max_bytes": research_fetch_max_bytes,
        "research_fetch_timeout_seconds": research_fetch_timeout_seconds,
        "research_max_tool_rounds": research_max_tool_rounds,
        "research_openai_model": research_openai_model,
        "research_max_output_tokens": research_max_output_tokens,
        "platform_agent_enabled": platform_agent_enabled,
        "platform_openai_model": platform_openai_model,
        "llm_private_chat_enabled": llm_private_chat_enabled,
        "llm_chat_max_history_pairs": llm_chat_max_history_pairs,
        # 逗号分隔的 chat_id；非空时仅这些用户可将套餐设为 pro
        "admin_chat_ids": frozenset(admin_chat_ids),
        # 本地静默窗，如 22-8；空则关闭。仅抑制 Telegram 即时（仍入库/Webhook/日报）
        "quiet_hours": _qh,
        "quiet_hours_timezone": _qhtz,
        # 加密订阅：展示用 USDT 充值地址（如 OKX 充币地址）；与自动对账无关
        "usdt_deposit_address": _usdt_addr,
        "usdt_network": _usdt_net,
        "crypto_pay_provider": _pay_prov,
        "pay_deposit_solana": _pay_sol,
        "pay_deposit_ton": _pay_ton,
        "pay_deposit_tron": _pay_tron,
        "pay_polygon_same_as_evm": pay_polygon_same_as_evm,
        # ERC20 USDT 入账监听（须 JSON-RPC + 用户 /bind_wallet）
        "payment_watch_enabled": payment_watch_enabled,
        "eth_rpc_url": eth_rpc_url,
        "payment_usdt_contract": payment_usdt_contract,
        "payment_min_usdt": payment_min_usdt,
        "payment_confirmations": payment_confirmations,
        "payment_block_chunk": payment_block_chunk,
        "payment_poll_seconds": payment_poll_seconds,
        "payment_lookback_blocks": payment_lookback_blocks,
        # OKX 充值记录（须 API Key 读资金账户；与 v5 /api/v5/asset/deposit-history 对齐）
        "okx_deposit_watch_enabled": okx_deposit_watch_enabled,
        "okx_api_key": okx_api_key,
        "okx_secret_key": okx_secret_key,
        "okx_passphrase": okx_passphrase,
        "okx_api_base": okx_api_base,
        "okx_simulated": okx_simulated,
        "okx_deposit_ccy": okx_deposit_ccy,
        "okx_deposit_chain_filter": okx_deposit_chain_filter,
        "okx_deposit_query_chain": okx_deposit_query_chain,
        "okx_poll_seconds": okx_poll_seconds,
        "okx_deposit_limit": okx_deposit_limit,
        "gateio_api_key": gateio_api_key,
        "gateio_api_secret": gateio_api_secret,
        "gateio_api_base": gateio_api_base,
        "gateio_api_test_path": gateio_api_test_path,
        # 交所管道：每条新公告 OS 阶段审计写入 os_audit_events（仅运维/合规）
        "pipeline_os_audit": pipeline_os_audit,
        # 002 信息→情报→信号：管道内写入 intelligence_assessments（默认关）
        "i2s_enabled": (
            (os.environ.get("SIGNALX_I2S_ENABLED", "0") or "0")
            .strip()
            .lower()
            in ("1", "true", "yes", "on")
        ),
    }
