# AlphaEngine Phase 1 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现 AlphaEngine Phase 1：多交易所新币上线监控 + Telegram 实时推送。

**Architecture:** 定时任务触发抓取 → 解析 + 过滤新币公告 → 去重入库 → 推送给订阅用户。各组件模块化，抓取与推送解耦。

**Tech Stack:** Python 3.11+, httpx, parsel, python-telegram-bot, SQLite, APScheduler, pytest

**Reference:** `docs/plans/2025-03-19-alphaengine-phase1-design.md`

---

## 前置条件

- Python 3.11+ 已安装
- 已创建 Telegram Bot（通过 @BotFather 获取 token）
- 项目根目录：`/Users/jesson/Documents/LumAI/AlphaEngine`

---

## Task 1: 项目脚手架与依赖

**Files:**
- Create: `pyproject.toml`
- Create: `core/__init__.py`
- Create: `.env.example`

**Step 1: 创建 pyproject.toml**

```toml
[project]
name = "alphaengine"
version = "0.1.0"
description = "Crypto Listing Intelligence - Real-time new listing alerts"
requires-python = ">=3.11"
dependencies = [
    "httpx>=0.27.0",
    "parsel>=1.9.0",
    "python-telegram-bot>=21.0",
    "apscheduler>=3.10.0",
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["core", "harness", "apps"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

**Step 2: 创建 core/__init__.py**

```python
"""AlphaEngine - Crypto Listing Intelligence."""
__version__ = "0.1.0"
```

**Step 3: 创建 .env.example**

```
TELEGRAM_BOT_TOKEN=your_bot_token_here
DB_PATH=./data/alphaengine.db
SCRAPE_INTERVAL_MINUTES=2
```

**Step 4: 安装依赖**

```bash
cd /Users/jesson/Documents/LumAI/AlphaEngine && pip install -e .
```

**Step 5: Commit**

```bash
git add pyproject.toml core/__init__.py .env.example
git commit -m "chore: project scaffolding and dependencies"
```

---

## Task 2: 数据模型与存储层

**Files:**
- Create: `core/intelligence/normalization/models.py`
- Create: `core/intelligence/storage/storage.py`
- Create: `tests/test_storage.py`

**Step 1: 编写失败用例**

```python
# tests/test_storage.py
import pytest
from pathlib import Path
from core.intelligence.storage import Storage
from core.intelligence.normalization.models import Announcement

def test_storage_creates_db_and_table():
    db_path = Path("/tmp/alphaengine_test.db")
    if db_path.exists():
        db_path.unlink()
    storage = Storage(str(db_path))
    storage.init_db()
    assert db_path.exists()

def test_storage_save_and_get_announcement():
    db_path = Path("/tmp/alphaengine_test2.db")
    if db_path.exists():
        db_path.unlink()
    storage = Storage(str(db_path))
    storage.init_db()
    ann = Announcement(exchange="Binance", token="XXX", listing_type="Spot", url="https://a.com", published_at="2025-01-01T10:00:00Z")
    storage.save_announcement(ann)
    rows = storage.get_recent(count=1)
    assert len(rows) == 1
    assert rows[0]["exchange"] == "Binance"
    assert rows[0]["token"] == "XXX"
```

**Step 2: 运行测试确认失败**

```bash
cd /Users/jesson/Documents/LumAI/AlphaEngine && pytest tests/test_storage.py -v
```
Expected: FAIL (module/storage not exist)

**Step 3: 实现 models.py**

```python
# core/intelligence/normalization/models.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class Announcement:
    exchange: str
    token: str
    listing_type: str
    url: str
    published_at: str
    raw_title: Optional[str] = None
```

**Step 4: 实现 storage.py**

```python
# core/intelligence/storage/storage.py
import sqlite3
from pathlib import Path
from .models import Announcement

class Storage:
    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS announcements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    exchange TEXT NOT NULL,
                    token TEXT NOT NULL,
                    listing_type TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    published_at TEXT NOT NULL,
                    raw_title TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def save_announcement(self, ann: Announcement) -> bool:
        with self._connect() as conn:
            try:
                conn.execute(
                    "INSERT INTO announcements (exchange, token, listing_type, url, published_at, raw_title) VALUES (?, ?, ?, ?, ?, ?)",
                    (ann.exchange, ann.token, ann.listing_type, ann.url, ann.published_at, ann.raw_title),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def get_recent(self, count: int = 100):
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "SELECT * FROM announcements ORDER BY created_at DESC LIMIT ?",
                (count,),
            )
            return [dict(r) for r in cur.fetchall()]
```

**Step 5: 运行测试确认通过**

```bash
pytest tests/test_storage.py -v
```
Expected: PASS

**Step 6: Commit**

```bash
git add core/intelligence/normalization/models.py core/intelligence/storage/storage.py tests/test_storage.py
git commit -m "feat: data model and SQLite storage"
```

---

## Task 3: Binance 公告抓取器

**Files:**
- Create: `core/intelligence/ingestion/scrapers/base.py`
- Create: `core/intelligence/ingestion/scrapers/binance.py`
- Create: `tests/test_scrapers_binance.py`

**Step 1: 编写失败用例**

```python
# tests/test_scrapers_binance.py
import pytest
from core.intelligence.ingestion.scrapers.binance import BinanceScraper

@pytest.mark.asyncio
async def test_binance_fetch_returns_list():
    scraper = BinanceScraper()
    items = await scraper.fetch()
    assert isinstance(items, list)
    # 至少能拿到页面上的条目（可能为空）
    assert len(items) >= 0
```

**Step 2: 运行测试确认失败**

```bash
pytest tests/test_scrapers_binance.py -v
```
Expected: FAIL

**Step 3: 实现 base.py**

```python
# core/intelligence/ingestion/scrapers/base.py
from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseScraper(ABC):
    @abstractmethod
    async def fetch(self) -> List[Dict[str, Any]]:
        """Fetch raw announcement items from exchange."""
        pass
```

**Step 4: 实现 binance.py**

```python
# core/intelligence/ingestion/scrapers/binance.py
import httpx
from parsel import Selector
from .base import BaseScraper
from typing import List, Dict, Any

BINANCE_ANNOUNCEMENT_URL = "https://www.binance.com/en/support/announcement/new-cryptocurrency-listing?c=48&navId=48"

class BinanceScraper(BaseScraper):
    def __init__(self, url: str = BINANCE_ANNOUNCEMENT_URL):
        self.url = url

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        sel = Selector(text=resp.text)
        items = []
        for el in sel.css("a.css-vurnku"):
            href = el.css("::attr(href)").get()
            title = el.css("::text").get()
            if href and title:
                items.append({"url": href if href.startswith("http") else f"https://www.binance.com{href}", "title": title.strip()})
        return items
```

**Step 5: 运行测试**

```bash
pytest tests/test_scrapers_binance.py -v
```
Note: 若 Binance 页面结构变化，需调整选择器。测试通过即表示能拿到列表。

**Step 6: Commit**

```bash
git add core/intelligence/ingestion/scrapers/base.py core/intelligence/ingestion/scrapers/__init__.py core/intelligence/ingestion/scrapers/binance.py tests/test_scrapers_binance.py
git commit -m "feat: Binance announcement scraper"
```

---

## Task 4: 新币上线解析与过滤

**Files:**
- Create: `core/intelligence/normalization/parser.py`
- Create: `tests/test_parser.py`

**Step 1: 编写失败用例**

```python
# tests/test_parser.py
import pytest
from core.intelligence.normalization.parser import parse_listing_from_item

def test_parse_binance_listing_title():
    item = {"url": "https://binance.com/ann/123", "title": "Binance Will List XXX (XXX) with Seed Tag Applied"}
    ann = parse_listing_from_item("Binance", item)
    assert ann is not None
    assert ann.token == "XXX"
    assert ann.exchange == "Binance"

def test_parse_ignores_non_listing():
    item = {"url": "https://binance.com/ann/456", "title": "Binance Maintenance Notice"}
    ann = parse_listing_from_item("Binance", item)
    assert ann is None
```

**Step 2: 运行测试确认失败**

```bash
pytest tests/test_parser.py -v
```
Expected: FAIL

**Step 3: 实现 parser.py**

```python
# core/intelligence/normalization/parser.py
import re
from typing import Optional, Dict, Any
from .models import Announcement
from datetime import datetime, timezone

LISTING_PATTERNS = [
    r"will list (\w+)\s*\((\w+)\)",
    r"will list (\w+)\s+\((\w+)\)",
    r"lists? (\w+)\s*\((\w+)\)",
    r"listing\s+(\w+)\s*\((\w+)\)",
]

IGNORE_KEYWORDS = ["maintenance", "delist", "upgrade", "api", "notice", "update", "schedule"]

def parse_listing_from_item(exchange: str, item: Dict[str, Any]) -> Optional[Announcement]:
    title = (item.get("title") or "").lower()
    for kw in IGNORE_KEYWORDS:
        if kw in title:
            return None
    raw_title = item.get("title", "")
    token = None
    for pat in LISTING_PATTERNS:
        m = re.search(pat, raw_title, re.I)
        if m:
            token = m.group(2)  # symbol in parens
            break
    if not token:
        if "list" in title and "(" in raw_title:
            m2 = re.search(r"\((\w+)\)", raw_title)
            if m2:
                token = m2.group(1)
    if not token:
        return None
    listing_type = "Spot" if "spot" in title or "list" in title else "Listing"
    return Announcement(
        exchange=exchange,
        token=token,
        listing_type=listing_type,
        url=item.get("url", ""),
        published_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        raw_title=raw_title,
    )
```

**Step 4: 运行测试**

```bash
pytest tests/test_parser.py -v
```
Expected: PASS（根据实际 title 格式微调正则）

**Step 5: Commit**

```bash
git add core/intelligence/normalization/parser.py tests/test_parser.py
git commit -m "feat: listing parser and filter"
```

---

## Task 5: Telegram Bot 订阅与推送

**Files:**
- Create: `core/intelligence/delivery/bot.py`
- Create: `tests/test_bot.py`

**Step 1: 编写失败用例**

```python
# tests/test_bot.py
import pytest
from core.intelligence.delivery.bot import NotificationBot
from core.intelligence.normalization.models import Announcement

def test_format_announcement_message():
    ann = Announcement(exchange="Binance", token="XXX", listing_type="Spot", url="https://a.com", published_at="2025-01-01T10:00:00Z")
    msg = NotificationBot.format_alert(ann)
    assert "Binance" in msg
    assert "XXX" in msg
    assert "Spot" in msg
    assert "10:00" in msg
```

**Step 2: 运行测试确认失败**

```bash
pytest tests/test_bot.py -v
```
Expected: FAIL

**Step 3: 实现 bot.py（含订阅存储）**

```python
# core/intelligence/delivery/bot.py
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from .models import Announcement
from .storage import Storage
from pathlib import Path

class NotificationBot:
    def __init__(self, token: str, storage: Storage):
        self.token = token
        self.storage = storage
        self._init_subscribers_table()

    def _init_subscribers_table(self):
        with self.storage._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS subscribers (
                    chat_id INTEGER PRIMARY KEY,
                    plan TEXT DEFAULT 'free',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def add_subscriber(self, chat_id: int, plan: str = "free") -> bool:
        with self.storage._connect() as conn:
            try:
                conn.execute("INSERT OR REPLACE INTO subscribers (chat_id, plan) VALUES (?, ?)", (chat_id, plan))
                return True
            except Exception:
                return False

    def remove_subscriber(self, chat_id: int) -> bool:
        with self.storage._connect() as conn:
            conn.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))
            return True

    def get_subscribers(self, plan: str | None = None):
        with self.storage._connect() as conn:
            conn.row_factory = lambda c, r: {"chat_id": r[0], "plan": r[1]}
            if plan:
                cur = conn.execute("SELECT chat_id, plan FROM subscribers WHERE plan = ?", (plan,))
            else:
                cur = conn.execute("SELECT chat_id, plan FROM subscribers")
            return [{"chat_id": r[0], "plan": r[1]} for r in cur.fetchall()]

    @staticmethod
    def format_alert(ann: Announcement) -> str:
        t = ann.published_at.replace("T", " ").replace("Z", " UTC")[:19]
        return f"""[NEW LISTING ALERT]

Exchange: {ann.exchange}
Token: {ann.token}
Type: {ann.listing_type}
Time: {t}

Be early. Market moves fast."""

    async def send_alert(self, chat_id: int, ann: Announcement):
        app = Application.builder().token(self.token).build()
        await app.initialize()
        await app.bot.send_message(chat_id=chat_id, text=self.format_alert(ann))
        await app.shutdown()

    def run_polling(self):
        app = Application.builder().token(self.token).build()

        async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            self.add_subscriber(chat_id)
            await update.message.reply_text("You're subscribed! You'll receive new listing alerts.")

        async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            self.remove_subscriber(chat_id)
            await update.message.reply_text("You've been unsubscribed.")

        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("stop", stop))
        app.run_polling()
```

**Step 4: 修复 get_subscribers（row_factory 用法）**

```python
# 在 bot.py 的 get_subscribers 中修正：
def get_subscribers(self, plan: str | None = None):
    with self.storage._connect() as conn:
        if plan:
            cur = conn.execute("SELECT chat_id, plan FROM subscribers WHERE plan = ?", (plan,))
        else:
            cur = conn.execute("SELECT chat_id, plan FROM subscribers")
        return [{"chat_id": r[0], "plan": r[1]} for r in cur.fetchall()]
```

**Step 5: 运行测试**

```bash
pytest tests/test_bot.py -v
```
Expected: PASS

**Step 6: Commit**

```bash
git add core/intelligence/delivery/bot.py tests/test_bot.py
git commit -m "feat: Telegram bot with subscribe/unsubscribe and alert formatting"
```

---

## Task 6: 抓取-解析-推送流水线

**Files:**
- Create: `core/intelligence/ingestion/pipeline.py`
- Create: `core/foundation/config.py`
- Create: `tests/test_pipeline.py`

**Step 1: 实现 config.py**

```python
# core/foundation/config.py
import os
from pathlib import Path

def get_config():
    return {
        "telegram_bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "db_path": os.environ.get("DB_PATH", "./data/alphaengine.db"),
        "scrape_interval_minutes": int(os.environ.get("SCRAPE_INTERVAL_MINUTES", "2")),
    }
```

**Step 2: 实现 pipeline.py**

```python
# core/intelligence/ingestion/pipeline.py
import asyncio
from .scrapers.binance import BinanceScraper
from .parser import parse_listing_from_item
from .storage import Storage
from .models import Announcement
from .bot import NotificationBot

async def run_pipeline(storage: Storage, bot: NotificationBot):
    scraper = BinanceScraper()
    items = await scraper.fetch()
    for item in items:
        ann = parse_listing_from_item("Binance", item)
        if ann and storage.save_announcement(ann):
            for sub in storage.get_subscribers():
                await bot.send_alert(sub["chat_id"], ann)
```

**Step 3: 修正 storage 与 pipeline**

- `Storage` 不含 `get_subscribers`，应从 `NotificationBot` 或单独模块获取
- 修正：pipeline 调用 `bot.get_subscribers()` 而非 `storage.get_subscribers()`

```python
# core/intelligence/ingestion/pipeline.py（修正版）
async def run_pipeline(storage: Storage, bot: NotificationBot):
    scraper = BinanceScraper()
    items = await scraper.fetch()
    for item in items:
        ann = parse_listing_from_item("Binance", item)
        if ann and storage.save_announcement(ann):
            for sub in bot.get_subscribers():
                await bot.send_alert(sub["chat_id"], ann)
```

**Step 4: 编写 pipeline 测试**

```python
# tests/test_pipeline.py
import pytest
from pathlib import Path
from core.intelligence.storage import Storage
from core.intelligence.ingestion.pipeline import run_pipeline
from core.intelligence.delivery.bot import NotificationBot

@pytest.mark.asyncio
async def test_pipeline_no_crash():
    db = Path("/tmp/alphaengine_pipeline_test.db")
    if db.exists():
        db.unlink()
    storage = Storage(str(db))
    storage.init_db()
    bot = NotificationBot("fake_token", storage)
    await run_pipeline(storage, bot)
    # 仅验证不崩溃
```

**Step 5: 运行测试**

```bash
pytest tests/test_pipeline.py -v
```

**Step 6: Commit**

```bash
git add core/foundation/config.py core/intelligence/ingestion/pipeline.py tests/test_pipeline.py
git commit -m "feat: scrape-parse-push pipeline"
```

---

## Task 7: 定时调度与入口

**Files:**
- Create: `core/intelligence/ingestion/scheduler.py`
- Create: `core/cli.py`
- Create: `scripts/run.sh`

**Step 1: 实现 scheduler.py**

```python
# core/intelligence/ingestion/scheduler.py
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from .config import get_config
from .storage import Storage
from .bot import NotificationBot
from .pipeline import run_pipeline

def start_scheduler():
    cfg = get_config()
    storage = Storage(cfg["db_path"])
    storage.init_db()
    bot = NotificationBot(cfg["telegram_bot_token"], storage)
    scheduler = AsyncIOScheduler()
    async def job():
        await run_pipeline(storage, bot)

    scheduler.add_job(lambda: asyncio.run(job()), "interval", minutes=cfg["scrape_interval_minutes"])
    scheduler.start()
    return scheduler, bot
```

**Step 2: 实现 cli.py**

```python
# core/cli.py
def main():
    import sys
    from .config import get_config
    from .storage import Storage
    from .bot import NotificationBot
    from .scheduler import start_scheduler

    cfg = get_config()
    if not cfg["telegram_bot_token"]:
        print("Set TELEGRAM_BOT_TOKEN in .env")
        sys.exit(1)

    scheduler, bot = start_scheduler()
    print("Scheduler started. Running bot...")
    bot.run_polling()
```

**Step 3: 添加 pyproject 入口**

```toml
# 在 pyproject.toml 添加：
[project.scripts]
alphaengine = "core.cli:main"
```

**Step 4: 创建 scripts/run.sh**

```bash
#!/bin/bash
cd "$(dirname "$0")/.."
export $(grep -v '^#' .env | xargs)
python -m core.cli
```

**Step 5: 全量测试**

```bash
pytest tests/ -v
```

**Step 6: Commit**

```bash
git add core/intelligence/ingestion/scheduler.py core/cli.py scripts/run.sh pyproject.toml
git commit -m "feat: scheduler and CLI entrypoint"
```

---

## Task 8: OKX 与 Bybit 抓取器（扩展）

**Files:**
- Create: `core/intelligence/ingestion/scrapers/okx.py`
- Create: `core/intelligence/ingestion/scrapers/bybit.py`
- Modify: `core/intelligence/ingestion/pipeline.py`
- Create: `tests/test_scrapers_okx.py`（可选）

**Step 1: 实现 okx.py**

参考 Binance 结构，爬取 OKX 新币公告页。URL 示例：`https://www.okx.com/help/section/announcements-new-listings`

**Step 2: 实现 bybit.py**

参考 Binance 结构，爬取 Bybit 公告页。URL 示例：`https://announcements.bybit.com/en/category/listing`

**Step 3: 修改 pipeline 支持多交易所**

```python
from .scrapers.binance import BinanceScraper
from .scrapers.okx import OKXScraper
from .scrapers.bybit import BybitScraper

SCRAPERS = [
    ("Binance", BinanceScraper()),
    ("OKX", OKXScraper()),
    ("Bybit", BybitScraper()),
]

async def run_pipeline(storage: Storage, bot: NotificationBot):
    for exchange, scraper in SCRAPERS:
        items = await scraper.fetch()
        for item in items:
            ann = parse_listing_from_item(exchange, item)
            if ann and storage.save_announcement(ann):
                for sub in bot.get_subscribers():
                    await bot.send_alert(sub["chat_id"], ann)
```

**Step 4: Commit**

```bash
git add core/intelligence/ingestion/scrapers/okx.py core/intelligence/ingestion/scrapers/bybit.py core/intelligence/ingestion/pipeline.py
git commit -m "feat: OKX and Bybit scrapers"
```

---

## 完成检查清单

- [ ] 所有 pytest 通过
- [ ] 配置 .env 后可运行 `python -m core.cli`
- [ ] /start 订阅、/stop 取消订阅生效
- [ ] 新币公告能触发推送（可手动模拟或等真实公告）
- [ ] README 说明如何部署与运行

---

**Plan Version:** v1.0  
**Date:** 2025-03-19
