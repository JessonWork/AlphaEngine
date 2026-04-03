"""CLI entrypoint for AlphaEngine."""
import atexit
import logging
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv


def _find_project_root() -> Path | None:
    """Locate repo root by pyproject.toml (src layout or site-packages safe)."""
    here = Path(__file__).resolve().parent
    for _ in range(6):
        if (here / "pyproject.toml").is_file():
            return here
        if here.parent == here:
            break
        here = here.parent
    return None


def _load_dotenv_files() -> None:
    """Load .env from project root, then cwd (later does not override)."""
    root = _find_project_root()
    if root is not None:
        load_dotenv(root / ".env")
    load_dotenv()


_SINGLETON_LOCK_FILE: object | None = None


def _acquire_single_instance_lock(repo_root: Path) -> None:
    """
    保证本机只跑一份 AlphaEngine Bot。重复启动会导致 Telegram getUpdates 409 Conflict。
    """
    global _SINGLETON_LOCK_FILE
    try:
        import fcntl
    except ImportError:
        return

    lock_path = repo_root / "data" / ".alphaengine.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    f = open(lock_path, "w")
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        print(
            "已有 AlphaEngine 在运行，或上次异常退出后锁未释放。\n"
            f"  锁文件: {lock_path}\n"
            "  • 关掉其它终端 / Cursor 里正在跑的 `uv run alphaengine`（或 `uv run signalx`）\n"
            "  • 查进程: ps aux | grep alphaengine\n"
            "  • 确认无进程后仍报错，可删除该锁文件再启动。"
        )
        sys.exit(1)

    f.write(str(os.getpid()))
    f.flush()
    _SINGLETON_LOCK_FILE = f

    def _release() -> None:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            f.close()
        except Exception:
            pass

    atexit.register(_release)


def backup_main() -> None:
    """复制当前 DB_PATH 指向的 SQLite 文件（需在项目根或已加载 .env）。"""
    _load_dotenv_files()
    from .foundation.config import get_config, log_storage_connection

    cfg = get_config()
    if cfg.get("database_url"):
        print("当前使用 DATABASE_URL（PostgreSQL），请使用 pg_dump 备份。")
        sys.exit(1)
    src = Path(cfg["db_path"]).resolve()
    if not src.is_file():
        print(f"数据库文件不存在: {src}")
        sys.exit(1)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = src.parent / f"{src.stem}.backup.{ts}.db"
    shutil.copy2(src, dest)
    print(dest)


def main():
    """Run ingestion scheduler plus Telegram delivery (when token configured); not the only runtime surface—see alphaengine-api / Web."""
    if len(sys.argv) >= 2 and sys.argv[1] == "backup":
        backup_main()
        return
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    # 避免在日志中打印含 Bot Token 的完整 URL
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    _load_dotenv_files()
    from .foundation.config import (
        get_config,
        is_plausible_telegram_bot_token,
        log_storage_connection,
    )
    from .intelligence.ingestion.scheduler import start_scheduler

    cfg = get_config()
    token = (cfg.get("telegram_bot_token") or "").strip()
    root = _find_project_root()
    env_path = (root / ".env") if root else Path.cwd() / ".env"

    if not token:
        print("缺少 TELEGRAM_BOT_TOKEN。")
        print(f"  1. 在项目根目录创建: {env_path}")
        print("  2. 执行: cp .env.example .env")
        print("  3. 编辑 .env，将 TELEGRAM_BOT_TOKEN= 改为 BotFather 给你的真实 token")
        if not env_path.exists():
            print(f"\n（当前 {env_path} 不存在）")
        sys.exit(1)

    if not is_plausible_telegram_bot_token(token):
        print("TELEGRAM_BOT_TOKEN 无效：仍是示例占位符或格式不对。")
        print(f"  编辑: {env_path}")
        print("  在 Telegram 打开 @BotFather → /mybots → 选你的 Bot → API Token，复制整串（含中间冒号）。")
        print("  正确示例格式: 123456789:AAFq...（数字开头，冒号后是一长串密钥）")
        if "your_bot_token" in token.lower():
            print("\n  当前值仍是 .env.example 里的占位符，请改成真实 token。")
        sys.exit(1)

    if root is not None:
        _acquire_single_instance_lock(root)

    log_storage_connection(logging.getLogger("alphaengine.cli"), cfg, prefix="CLI")
    _te = (os.environ.get("TELEGRAM_HTTPX_TRUST_ENV") or "1").strip().lower()
    if _te in ("0", "false", "no", "off"):
        logging.getLogger("alphaengine.cli").info(
            "Telegram HTTP client: trust_env off (direct to api.telegram.org, ignoring HTTP_PROXY)"
        )

    _am = (cfg.get("telegram_alert_mode") or "instant").lower()
    if _am != "instant":
        logging.getLogger("alphaengine.cli").info(
            "Alert delivery: TELEGRAM_ALERT_MODE=%s (digest uses DIGEST_CRON_* / DIGEST_TIMEZONE)",
            _am,
        )

    logging.getLogger("alphaengine.cli").info(
        "Bot locale: BOT_LOCALE=%s", cfg.get("bot_locale", "zh")
    )
    if not cfg.get("gecko_terminal_enabled", True):
        logging.getLogger("alphaengine.cli").info(
            "GeckoTerminal chain pipeline: disabled (SIGNALX_GECKO_TERMINAL_ENABLED=0)"
        )
    from harness.runtime.agent.research_agent import research_agent_available

    if research_agent_available(cfg):
        logging.getLogger("alphaengine.cli").info(
            "Research agent (/research): enabled (free_quota=%s pro_quota=%s model=%s)",
            cfg.get("research_quota_free"),
            cfg.get("research_quota_pro"),
            cfg.get("research_openai_model"),
        )
        if cfg.get("llm_private_chat_enabled", True):
            logging.getLogger("alphaengine.cli").info(
                "Private LLM chat: enabled (plain text in DM; history_pairs=%s; /newchat clears)",
                cfg.get("llm_chat_max_history_pairs"),
            )
        else:
            logging.getLogger("alphaengine.cli").info(
                "Private LLM chat: disabled (SIGNALX_LLM_PRIVATE_CHAT_ENABLED=0)"
            )
    elif cfg.get("research_agent_enabled", True):
        logging.getLogger("alphaengine.cli").info(
            "Research agent (/research): disabled (set OPENAI_API_KEY)"
        )
    _am2 = (cfg.get("telegram_alert_mode") or "instant").lower()
    if _am2 in ("instant", "both"):
        logging.getLogger("alphaengine.cli").info(
            "Instant push tiers: exchange=%s chain=%s (.env INSTANT_*_TIERS)",
            sorted(cfg.get("instant_exchange_tiers") or ()),
            sorted(cfg.get("instant_chain_tiers") or ()),
        )
    admins = cfg.get("admin_chat_ids") or frozenset()
    if admins:
        logging.getLogger("alphaengine.cli").info(
            "/plan pro restricted to %d admin chat_id(s) (SIGNALX_ADMIN_CHAT_IDS)",
            len(admins),
        )
    qh = (cfg.get("quiet_hours") or "").strip()
    if qh:
        logging.getLogger("alphaengine.cli").info(
            "Telegram instant quiet hours: QUIET_HOURS=%s (%s)",
            qh,
            cfg.get("quiet_hours_timezone"),
        )

    if (cfg.get("telegram_push_style") or "").lower() == "llm":
        if not (cfg.get("openai_api_key") or "").strip():
            logging.getLogger("alphaengine.cli").warning(
                "TELEGRAM_PUSH_STYLE=llm 但未配置 OPENAI_API_KEY，Telegram 将回退为模板文案。"
            )
        else:
            logging.getLogger("alphaengine.cli").info(
                "Telegram push: LLM briefing (model=%s)",
                cfg.get("openai_model"),
            )

    if cfg.get("payment_watch_enabled"):
        if (cfg.get("eth_rpc_url") or "").strip():
            logging.getLogger("alphaengine.cli").info(
                "ERC20 USDT payment watcher: enabled (min=%s USDT, conf=%s)",
                cfg.get("payment_min_usdt"),
                cfg.get("payment_confirmations"),
            )
        else:
            logging.getLogger("alphaengine.cli").warning(
                "SIGNALX_PAYMENT_WATCH=1 but SIGNALX_ETH_RPC_URL empty; "
                "链上自动开通不会运行"
            )

    if cfg.get("okx_deposit_watch_enabled"):
        if (cfg.get("okx_api_key") or "").strip() and (
            cfg.get("okx_secret_key") or ""
        ).strip():
            logging.getLogger("alphaengine.cli").info(
                "OKX deposit watcher: enabled (ccy=%s, poll=%ss)",
                cfg.get("okx_deposit_ccy"),
                cfg.get("okx_poll_seconds"),
            )
        else:
            logging.getLogger("alphaengine.cli").warning(
                "SIGNALX_OKX_DEPOSIT_WATCH=1 but OKX API key/secret missing"
            )

    scheduler, bot = start_scheduler()
    print("Scheduler started. Running bot...")
    bot.run_polling()


if __name__ == "__main__":
    main()
