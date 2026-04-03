# AlphaEngine Phase 1 技术设计文档

> **设计日期：** 2025-03-19  
> **依据：** [PRD — AlphaEngine](../product/PRD-AlphaEngine.md)（本设计为历史阶段备忘）  
> **状态：** 待评审

---

## 1. 设计目标

构建一个轻量、可快速迭代的 MVP，实现：
1. 自动监控 Binance、OKX、Bybit 新币上线公告
2. 识别并过滤出新币上线类公告
3. 通过 Telegram Bot 实时推送给订阅用户
4. 支持 Free（延迟/单所）与 Pro（实时/多所）两种订阅层级

---

## 2. 技术选型

### 2.1 技术栈

| 层级 | 选型 | 理由 |
|------|------|------|
| **语言** | Python 3.11+ | 快速原型、爬虫生态丰富、Telegram Bot 库成熟 |
| **HTTP 客户端** | httpx（异步） | 支持 async/await，性能好，API 简洁 |
| **HTML 解析** | parsel | 支持 CSS/XPath，与 Scrapy 同源，轻量 |
| **Telegram Bot** | python-telegram-bot v21 | 官方推荐、async 支持、文档完善 |
| **存储** | SQLite | 零运维、单文件、足够 Phase 1 规模 |
| **任务调度** | APScheduler | 纯 Python、支持 cron/interval、易于嵌入 |
| **配置** | pydantic-settings | 类型安全、env 变量、验证 |
| **测试** | pytest + pytest-asyncio | 标准组合、支持异步测试 |

### 2.2 不选用

| 选项 | 原因 |
|------|------|
| Scrapy | 过重，Phase 1 只需简单定时抓取 |
| Celery + Redis | 增加运维复杂度，APScheduler 足够 |
| PostgreSQL | 初期数据量小，SQLite 更简单 |
| Docker（必须） | 可后续加，本地开发优先 |

---

## 3. 系统架构

### 3.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                         AlphaEngine Phase 1                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐            │
│   │   Binance    │   │     OKX      │   │    Bybit     │            │
│   │  Scraper     │   │   Scraper    │   │   Scraper    │            │
│   └──────┬───────┘   └──────┬───────┘   └──────┬───────┘            │
│          │                  │                  │                     │
│          └──────────────────┼──────────────────┘                    │
│                             ▼                                         │
│                    ┌─────────────────┐                                 │
│                    │  Announcement   │                                 │
│                    │    Parser       │  去重 + 分类过滤                 │
│                    └────────┬────────┘                                 │
│                             ▼                                         │
│                    ┌─────────────────┐                                 │
│                    │    SQLite DB    │   announcements, subscribers     │
│                    └────────┬────────┘                                 │
│                             │                                         │
│          ┌──────────────────┼──────────────────┐                       │
│          ▼                  ▼                  ▼                       │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐                 │
│   │   Pusher    │   │  Telegram   │   │  Scheduler  │                 │
│   │  (Free 延迟) │   │    Bot      │   │  (APSched)  │                 │
│   └─────────────┘   └─────────────┘   └─────────────┘                 │
│                             │                  │                       │
│                             ▼                  │ 每 1–2 分钟轮询抓取     │
│                    ┌─────────────────┐         │                       │
│                    │   Telegram      │◄────────┘                       │
│                    │   Users         │                                  │
│                    └─────────────────┘                                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 数据流

1. **定时任务**（每 1–2 分钟）触发三个交易所的抓取
2. **Scraper** 请求公告页，解析 HTML，提取公告列表
3. **Parser** 判断是否为新币上线，提取 exchange/token/type/time
4. **去重** 基于 `(exchange, url)` 或 `(exchange, title_hash)` 判断是否已处理
5. **入库** 新公告写入 `announcements` 表
6. **推送** 查询 Pro 用户 → 立即推送；查询 Free 用户 → 进入延迟队列（15–30 min）
7. **Bot** 处理 /start、/stop、/status 等命令，维护 `subscribers` 表

---

## 4. 核心模块设计

### 4.1 项目结构

```
AlphaEngine/
├── core/
│   ├── foundation/config.py   # 配置（pydantic-settings）
│   ├── intelligence/
│   │   ├── ingestion/scrapers/  # BaseScraper + binance / okx / bybit …
│   │   ├── normalization/       # models、parser（公告分类与标准化）
│   │   ├── storage/             # SQLite（Storage）
│   │   ├── delivery/            # Telegram、延迟队列、Webhook …
│   │   ├── pipeline.py, scheduler.py, ingest.py
│   └── cli.py                   # 入口：scheduler + Bot
├── harness/                     # Agent / LLM 运行时（后续阶段）
├── apps/cli/                    # `python -m apps.cli` → core.cli
├── scripts/
├── tests/
├── docs/
├── pyproject.toml
└── .env.example
```

### 4.2 数据模型

**announcements**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 自增 |
| exchange | TEXT | binance / okx / bybit |
| url | TEXT | 公告链接 |
| title | TEXT | 标题 |
| token | TEXT | 代币符号（可空） |
| listing_type | TEXT | spot / launchpad / futures 等 |
| raw_time | TEXT | 原始时间字符串 |
| published_at | DATETIME | 解析后的 UTC 时间 |
| created_at | DATETIME | 入库时间 |
| pushed_at | DATETIME | 推送时间（可空） |

**subscribers**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 自增 |
| telegram_id | INTEGER UNIQUE | Telegram 用户 ID |
| username | TEXT | 用户名（可选） |
| tier | TEXT | free / pro |
| subscribed_at | DATETIME | 订阅时间 |
| is_active | BOOLEAN | 是否接收推送 |

### 4.3 抓取策略

| 交易所 | 公告页 URL（示例） | 抓取策略 |
|--------|-------------------|----------|
| Binance | support/announcement/new-cryptocurrency-listing | 解析列表页，提取标题/链接/时间 |
| OKX | help/section/announcements-new-listings | 解析分页列表 |
| Bybit | announcements.bybit.com 新币相关 | 解析列表 |

- **频率：** 每 1–2 分钟轮询
- **超时：** 单次请求 15s
- **重试：** 失败后 2 次重试，间隔 30s
- **User-Agent：** 合理 UA，控制请求频率，遵守 robots.txt

### 4.4 新币上线识别规则

- **关键词（标题/正文）：** list, listing, new cryptocurrency, launch, launchpad, launchpool, spot, margin
- **排除关键词：** maintenance, upgrade, delist, withdraw, fee change, campaign
- **置信度：** 高置信度才推送，低置信度仅入库不推送（可后期人工抽查调优）

### 4.5 推送逻辑

- **Pro：** 新公告入库后立即推送
- **Free：** 入库后加入延迟队列，15–30 分钟后推送（可配置）
- **推送格式：** 见 PRD 示例，包含 Exchange、Token、Type、Time

---

## 5. 配置项（.env）

```
# Telegram
TELEGRAM_BOT_TOKEN=xxx

# Database
DATABASE_URL=sqlite:///./alphaengine.db

# Scraping
SCRAPE_INTERVAL_SECONDS=90
REQUEST_TIMEOUT=15

# Tiers
FREE_DELAY_MINUTES=20
```

---

## 6. 部署方式（Phase 1）

- **开发：** `python scripts/run.py` 本地运行
- **生产：** 部署到 Railway / Render / Fly.io 等，单进程运行，保持长连
- **监控：** 日志输出到 stdout，可接入云平台日志
- **告警：** 抓取连续失败 3 次可发 Telegram 通知管理员（可选）

---

## 7. 风险与应对

| 风险 | 应对 |
|------|------|
| 公告页改版 | 解析规则独立为各交易所模块，便于单独修复 |
| 被限流/封禁 | 控制频率、随机延迟、更换 IP（后期） |
| SQLite 单点 | Phase 1 可接受，Phase 2 可迁 PostgreSQL |
| Bot Token 泄露 | 仅放 .env，不提交版本库 |

---

## 8. 待设计决策

- [ ] Free 延迟具体分钟数（15 / 20 / 30）？
- [ ] Free 是「延迟」还是「仅单交易所」？PRD 写的是「或」
- [ ] 是否需要 Web 管理后台查看抓取状态？（Phase 1 建议不做，用日志即可）

---

**下一步：** 根据本设计编写实现计划（Implementation Plan），并按任务逐步实现。
