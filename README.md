# AlphaEngine – 可溯源信号与执行闸门

> **从多源事实与结构化信号出发，串联 Web / API / Agent，并在授权前提下延伸到回测与半自动执行意图（INTENT）。**

AlphaEngine 是围绕 **加密市场可溯源情报与统一信号** 的软件：不限于「 listing 机器人」。**数据采集与入库**、**规则化 / 可解释信号**、**只读 HTTP API**、**Web 机会流**、**平台 Agent（工具调用）**、**策略与回测门面**、**执行闸门与 INTENT 状态机** 同属一条产品主线；**Telegram Bot** 与 **Webhook** 是**投递渠道之一**，便于移动端与运营闭环（如 `/feedback`），并非产品的唯一入口。

详细价值流与分层以 **[docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md)**（**入门可只读 §1.1 极简视图**，完整模型见 §2 起）、**[docs/architecture/PYTHON-PACKAGE-MAP.md](docs/architecture/PYTHON-PACKAGE-MAP.md)**（`core` / `harness` 与 **契约·网关**）与 **[docs/product/PRD-AlphaEngine.md](docs/product/PRD-AlphaEngine.md)**（唯一现行 PRD）为准。  
**迭代波次与自检**：[docs/architecture/PRODUCT-ITERATION.md](docs/architecture/PRODUCT-ITERATION.md)。**Spec Kit**：[docs/specs/README.md](docs/specs/README.md) · 特性包 **[`.specify/specs/001-alphaflow-platform/`](.specify/specs/001-alphaflow-platform/)**。多入口说明：[docs/product/WEB-BOT-DUAL-ENTRY.md](docs/product/WEB-BOT-DUAL-ENTRY.md)。  
TS 网关：**[services/api-ts/](services/api-ts/)**（转发 Python `alphaengine-api`，含 Harness **`/v1/harness/*`**；**出站 Webhook** JSON 的 TS 类型见该目录 **`webhook-outbound`** 子路径）；Web：**[apps/web/](apps/web/)**。HTTP 契约索引：**[contracts/README.md](contracts/README.md)**。

**全仓梳理与导航（新人 / 目录 · 命令 · 001·002 分层）** → **[docs/PROJECT-GUIDE.md](docs/PROJECT-GUIDE.md)** · **代码入口与大文件拆分坐标** → **[docs/CODEMAP.md](docs/CODEMAP.md)**。

---

## 功能（与 PRD §3 对齐的摘要）

- **统一信号与只读 API**：`GET /v1/signals` 等聚合交所引擎信号与链上评分；OpenAPI 见 `contracts/`。
- **Web 控制台**：机会流、证据字段与筛选（服务端代理 v1，生产勿暴露关键依赖到浏览器）。
- **平台 Agent**：`POST /agent/invoke` 等（检索信号、特征定义、回测提交等；按配置与配额）。
- **执行闸门（可选）**：INTENT 状态机与审计；默认不提供无确认全自动实盘路径。
- **数据采集（M-DATA）**：多所公告轮询/API、链上 GeckoTerminal、可选 X/Apify；入库幂等与可观测。
- **交所事件模型**：新币/币对/合约上线下线等四类 `event_type` 统一结构。
- **投递（M-DEL）**：Telegram（订阅、模板/LLM 简报、静默窗、`digest`）、出站 Webhook；**非**唯一产品形态。
- **去重与过滤**：按 URL 去重；订阅者侧过滤影响实时与日报等投递行为。
- **日报模式（可选）**：`TELEGRAM_ALERT_MODE=digest` 时按 `DIGEST_CRON_*` 与 `DIGEST_TIMEZONE` 合并摘要。

### 链上 + X 提前信号（可选）

- **链上新池**：GeckoTerminal 等；信号评分 → S/A/B/C 档。
- **X 层（可选）**：Apify 监控 KOL 推文中的 `$TOKEN` 提及，与链上信号融合。
- **投递去重**：同一信号在配置窗口内控制重复打扰。

---

## 快速开始

### 1. 环境要求

- Python 3.11+
- 若使用 **Telegram 投递**：在 [@BotFather](https://t.me/BotFather) 创建 Bot 并取得 Token（`core.cli` 默认会启动 Bot + 采集调度；API-only 部署可改用 `alphaengine-api` 等入口）

### 2. 安装

```bash
cd AlphaEngine
pip install .

# 运行测试：pip 需额外安装开发依赖；uv 默认已含 dev 组（pytest）
pip install ".[dev]"
# uv：直接 uv sync 即可（见 pyproject 中 default-groups）
```

**环境与测试（业务开发前建议先跑通）**

1. **依赖**：在项目根执行 `uv sync`（`pyproject.toml` 已含 `psycopg[binary]` 与 pytest 开发组，无需系统安装 libpq 即可连 PG）。  
2. **pytest**：使用 `uv run python -m pytest` 或 **`bash scripts/pytest.sh`**。请勿直接使用系统路径里的 `pytest`，否则可能加载与本仓库无关的全局插件（如 `pytest-postgresql`）并报错；仓库已在 `pyproject.toml` 默认加入 `-p no:postgresql` 与 CI 对齐。  
3. **PostgreSQL**：运行时与几乎全部用例需要可写 PG。本地与 CI 同凭据：`infra/postgres/docker-compose.yml`；启动后可设 `ALPHAENGINE_TEST_DATABASE_URL=postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci`。**一键**起库并跑全量 CI（含 PG 集成）：`bash scripts/ci-with-local-postgres.sh`。若库已在跑且只需 **集成测（`@postgres`，与 GitHub `postgres-integration` job 同式）**：`bash scripts/pytest-integration-postgres.sh`。详见 [`infra/postgres/README.md`](infra/postgres/README.md)。  
4. **快速验证（无 PG / 不跑 `api-ts` 的 `tsc`）**：`bash scripts/quick-verify.sh`（OpenAPI 镜像 + `tests/unit` + `services/api-ts` `npm test` + `apps/web` Playwright 烟测）。

### 3. 配置

```bash
cp .env.example .env
# 编辑 .env，填入 TELEGRAM_BOT_TOKEN
```

`.env` 示例（完整键见 [`.env.example`](.env.example)）：

```
TELEGRAM_BOT_TOKEN=你的_Bot_Token
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME
SCRAPE_INTERVAL_MINUTES=2

# Phase 2：链上信号（GeckoTerminal，零成本）
CHAIN_INTERVAL_MINUTES=6

# Phase 2：X 层（可选，需 Apify 账号）
APIFY_TOKEN=
KOL_USERNAMES=user1,user2,user3
```

生产与本地运行须配置 **`DATABASE_URL`**（`postgresql://…` 或 `postgres://…`）；未设置时 **`get_config()` / 进程启动** 会报错。**单元/集成测**须指向可写 PostgreSQL（推荐 `ALPHAENGINE_TEST_DATABASE_URL` 或 `DATABASE_URL`，与 CI 同凭据见 `infra/postgres/docker-compose.yml`）；无法连接时相关用例会 **skip**。从旧 SQLite 迁数据：`uv run python scripts/migrate_sqlite_to_postgres.py`（仅迁移源库，见 `.env.example` 中 `SQLITE_MIGRATE_SOURCE` / `DB_PATH`）。

| 变量 | 说明 | 默认 |
|------|------|------|
| `TELEGRAM_BOT_TOKEN` | Telegram Bot Token | 必填 |
| `BOT_LOCALE` | 推送与命令文案语言：`zh` 中文 / `en` English | `zh` |
| `DATABASE_URL` | **生产必填**：PostgreSQL DSN（`postgresql://` 或 `postgres://`） | 无则报错 |
| `DB_PATH` | 解析到项目根下的 **SQLite 文件路径**：仅用于 **`migrate_sqlite_to_postgres.py`** 等迁移脚本读源库，不作为运行时主库 | `./data/alphaengine.db` |
| `ALPHAENGINE_TEST_DATABASE_URL` | **推荐**：专用于 pytest 的 PostgreSQL DSN；与 `DATABASE_URL` 二选一或同时设置 | 未设 |
| `SCRAPE_INTERVAL_MINUTES` | 交易所抓取间隔（分钟） | 2 |
| `SIGNALX_FETCH_BACKOFF` | 各数据源连续失败后指数退避（上限 1h）；`0` / `false` 关闭 | `1`（开启） |
| `CHAIN_INTERVAL_MINUTES` | 链上新池抓取间隔（分钟） | 6 |
| `APIFY_TOKEN` | Apify API Token（X 层） | 空=禁用 |
| `KOL_USERNAMES` | 监控的 X 用户名，逗号分隔 | 空 |
| `TELEGRAM_HTTPX_TRUST_ENV` | `1`（默认）使用系统代理；`0` 直连 Telegram，忽略 `HTTP_PROXY` | `1` |
| `TELEGRAM_ALERT_MODE` | `instant` 对 **允许档位** 即时发 Telegram；`digest` **仅日报**；`both` 即时档 + 日报 | `instant` |
| `INSTANT_EXCHANGE_TIERS` | 交所公告即时档位，逗号分隔 `S,A,B,C`；**默认仅 S,A**（次所现货/合约=B 不即时，见日报/Webhook） | `S,A` |
| `INSTANT_CHAIN_TIERS` | 链上即时档位上限（仍受用户 `plan` 与 `/filter_chain` 约束） | `S,A` |
| `DIGEST_CRON_HOUR` / `DIGEST_CRON_MINUTE` | 日报发送时刻（配合 `DIGEST_TIMEZONE`） | `9` / `0` |
| `DIGEST_TIMEZONE` | 日报使用的 IANA 时区，如 `Asia/Shanghai` | `Asia/Shanghai` |
| `DIGEST_CHAIN_TIERS` | 日报里包含的链上档位，逗号分隔，如 `S,A,B` | `S,A` |
| `DIGEST_MAX_EXCHANGE` / `DIGEST_MAX_CHAIN` | 日报里交易所 / 链上各最多列多少条 | `40` / `25` |
| `GECKO_TERMINAL_NETWORKS` | GeckoTerminal 链 ID，逗号分隔（如 `eth,bsc,solana`） | `eth,bsc` |
| `SIGNALX_GECKO_TERMINAL_ENABLED` | `0` / `false`：**关闭** GeckoTerminal 链上定时任务（不请求 API、无链上评分/即时）；`1`（默认）开启 | `1` |
| `WEBHOOK_URL` | 出站 Webhook：新公告 **首次入库**、链上在 **发出 Telegram 即时** 或 **静默窗内仍记账** 时 POST JSON | 空=关闭 |
| `WEBHOOK_SECRET` | 可选；HMAC-SHA256 全体 body，请求头 `X-AlphaEngine-Signature: sha256=<hex>` | 空 |
| `WEBHOOK_TIMEOUT_SECONDS` | Webhook HTTP 超时（秒，1–120） | `10` |
| `TELEGRAM_PUSH_STYLE` | `template` 固定模板；`llm` 对交所/链上即时与 **日报** 经模型生成简报（含「分析与观点」段落，**非投资建议**；须保留原文链接，校验失败则回退模板） | `template` |
| `OPENAI_API_KEY` | LLM 模式必填（或兼容厂商密钥） | 空 |
| `OPENAI_BASE_URL` | Chat Completions 根路径（OpenAI 或兼容端点） | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | 模型名 | `gpt-4o-mini` |
| `LLM_TIMEOUT_SECONDS` | 单次简报请求超时 | `60` |
| `SIGNALX_RESEARCH_AGENT_ENABLED` | `0` 关闭 **Telegram `/research` 投研助手**（仅私聊；工具读库 + allowlist HTTPS 抓取） | `1` |
| `SIGNALX_RESEARCH_QUOTA_FREE` / `SIGNALX_RESEARCH_QUOTA_PRO` | 每用户 **UTC 日** `/research` 调用上限；`0` = 不限制 | `5` / `40` |
| `OPENAI_RESEARCH_MODEL` | 覆盖投研专用模型（空则同 `OPENAI_MODEL`） | 空 |
| `SIGNALX_RESEARCH_URL_ALLOWLIST` | `fetch_document_url` 允许的 **主机后缀** 列表（逗号分隔）；仅 HTTPS | 内置主流所 + 区块浏览器 |
| `SIGNALX_RESEARCH_FETCH_MAX_BYTES` / `SIGNALX_RESEARCH_FETCH_TIMEOUT` | 单次抓取体积与超时 | `120000` / `15` |
| `SIGNALX_RESEARCH_MAX_TOOL_ROUNDS` / `SIGNALX_RESEARCH_MAX_OUTPUT_TOKENS` | 单轮对话最大 tool 轮数与模型输出上限 | `8` / `2800` |
| `SIGNALX_LLM_PRIVATE_CHAT_ENABLED` | 私聊里**直接发文字**是否与 `/research` 共用投研助手多轮会话（须 `OPENAI_API_KEY` + 研究 Agent 开启） | `1` |
| `SIGNALX_LLM_CHAT_HISTORY_PAIRS` | 记住的用户↔助手**轮数**上限（仅正文，不含 tool 明细；约 1 轮 = user + assistant 两条） | `6` |
| `SIGNALX_API_KEY` / `SIGNALX_API_KEYS` / `SIGNALX_API_HOST` / `SIGNALX_API_PORT` | 只读 HTTP API（`alphaengine-api`，兼容别名 `signalx-api`）。`SIGNALX_API_KEYS` 为逗号分隔多密钥，与 `SIGNALX_API_KEY` **并集**，任一匹配即鉴权 | 密钥皆空则 v1 返回 503；默认 `127.0.0.1:8787` |
| `SIGNALX_API_RATE_LIMIT_PER_MINUTE` | 每密钥每分钟最多请求数（鉴权成功后的 v1；`0`/空=不限） | 空 |
| `SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP` | 每客户端 IP 每分钟上限（在密钥限流之后；`0`/空=不限） | 空 |
| `SIGNALX_API_REDIS_URL` | 可选；非空且限流>0 时用 **Redis 滑动窗口**（多 worker 共享）；连接/`ping` 失败则回退单进程内存计数。需安装 `redis`（如 `uv sync` dev 组或 `pip install 'alphaengine[redis]'`） | 空 |
| `SIGNALX_API_REDIS_KEY_PREFIX` | Redis 键前缀（后接 `:v1key` / `:v1ip` 与 key 指纹） | `alphaengine:api:rl` |
| `SIGNALX_API_TRUST_PROXY` | `1` 时使用 `X-Forwarded-For` / `X-Real-IP` 识别客户端（仅应在前置受信代理后开启） | 关闭 |
| `SIGNALX_WEB_HOST` / `SIGNALX_WEB_PORT` | 只读 **Web 控制台**（`alphaengine-web`）监听地址与端口；服务端代理 v1，**不设浏览器登录** | `127.0.0.1` / `8788` |
| `SIGNALX_WEB_API_BASE` | 控制台用 HTTP 客户端访问的只读 API 根 URL（须与 `alphaengine-api` 一致） | `http://127.0.0.1:8787` |
| `SIGNALX_ENGINE_CONFIG` | 可选；Signal Engine v1 权重 JSON（交易所 → `engine_signals`）；支持 **`merge_window_minutes`** 折叠、**`fusion_*`**（listing+链上同币种合成 **`FUSED_LISTING_ONCHAIN`**）等；参见 `infra/env/config/signal_engine.example.json` | 空 |
| `QUIET_HOURS` | 本地静默窗，如 `22-8`（仅暂停 **Telegram 即时**；仍入库、交所 Webhook、链上 Webhook） | 空=关闭 |
| `QUIET_HOURS_TIMEZONE` | 解释 `QUIET_HOURS` 的 IANA 时区 | 默认与 `DIGEST_TIMEZONE` 一致 |
| `SIGNALX_ADMIN_CHAT_IDS` | 逗号分隔的 Telegram `chat_id`；**非空**时仅这些用户可 `/plan pro` | 空=不限制 |
| `SIGNALX_USDT_DEPOSIT_ADDRESS` | **以太坊 ERC20** 展示地址，亦为 **链上 USDT 监听**目标（须 **0x**）；用户发 **`/pay`** 时展示 | 与其它链皆空则 `/pay` 提示未配置 |
| `SIGNALX_USDT_NETWORK` | 可选一句话备注（显示在 `/pay` 顶部）；**不**再替代多链说明 | 空 |
| `SIGNALX_PAY_POLYGON_SAME_AS_EVM` | `1` 时在 `/pay` 增加 **Polygon** 一行（与 `SIGNALX_USDT_DEPOSIT_ADDRESS` 同址） | `0`/空 |
| `SIGNALX_PAY_USDT_SOLANA` / `SIGNALX_PAY_USDT_TON` / `SIGNALX_PAY_USDT_TRON` | **Solana / TON / TRON** USDT 展示地址（仅文案；自动对账以链上/OKX 实现为准） | 空 |
| `SIGNALX_CRYPTO_PAY_PROVIDER` | 展示用标签（默认未填时按 **OKX** 显示） | 空→展示为 OKX |
| `SIGNALX_PAYMENT_WATCH` | `1`：在 Bot 进程内轮询 **以太坊 JSON-RPC**，监听主网 USDT 转入 `SIGNALX_USDT_DEPOSIT_ADDRESS`（须为 **0x** ERC20 地址） | `0`/空=关闭 |
| `SIGNALX_ETH_RPC_URL` | 以太坊 HTTP RPC（如 Infura/Alchemy）；**监听必填** | 空 |
| `SIGNALX_PAYMENT_USDT_CONTRACT` | 覆盖 USDT 合约地址（默认主网 `0xdAC17F958D2ee523a2206206994597C13D831ec7`） | 空=内置主网 |
| `SIGNALX_PAYMENT_MIN_USDT` | 自动开通 Pro 的最小到账（USDT，6 位小数） | `1` |
| `SIGNALX_PAYMENT_CONFIRMATIONS` | 认为到账安全的 **区块确认数** | `12` |
| `SIGNALX_PAYMENT_BLOCK_CHUNK` | 每次 `eth_getLogs` 至多扫描的块数 | `2000` |
| `SIGNALX_PAYMENT_POLL_SECONDS` | 轮询间隔（秒） | `25` |
| `SIGNALX_PAYMENT_LOOKBACK_BLOCKS` | **首次启动**从 `latest - N` 块开始扫（避免扫全链） | `2000` |
| `SIGNALX_OKX_DEPOSIT_WATCH` | `1`：轮询 **OKX v5** `GET /api/v5/asset/deposit-history`（需 **API Key + Secret + Passphrase**，且 Key 有 **资金/充值读取** 权限） | `0`/空 |
| `SIGNALX_OKX_API_KEY` / `SIGNALX_OKX_SECRET_KEY` / `SIGNALX_OKX_PASSPHRASE` | OKX 控制台创建的 v5 API 凭证 | 空 |
| `SIGNALX_OKX_API_BASE` | REST 根 URL | `https://www.okx.com` |
| `SIGNALX_OKX_SIMULATED` | `1` 使用模拟盘标头（**真实链上充值不会出现在模拟盘流水**） | `0` |
| `SIGNALX_OKX_DEPOSIT_CCY` | 查询币种，如 `USDT` | `USDT` |
| `SIGNALX_OKX_DEPOSIT_CHAIN_FILTER` | 仅处理 `chain` 字段 **包含** 任一子串的入账（逗号分隔，与 API 返回一致，如 `ERC20`） | 空=不过滤 |
| `SIGNALX_OKX_DEPOSIT_QUERY_CHAIN` | 可选；作为 `chain=` 查询参数传给 `deposit-history`（若 OKX 要求按网络过滤） | 空 |
| `SIGNALX_OKX_POLL_SECONDS` | 拉取间隔（秒） | `45` |
| `SIGNALX_OKX_DEPOSIT_LIMIT` | 每次最多拉取条数（1–100） | `100` |
| `SIGNALX_BACKTEST_USE_OKX` | `1`（默认）：回测拉 OKX **公开** K 线，并按策略 **`entry_expr` / `exit_expr`**（JSON DSL）逐根模拟持仓；仅需 **`SIGNALX_OKX_API_BASE`**，**无需** API Key。失败则回退合成曲线。`0` 关闭 | `1` |
| `SIGNALX_BACKTEST_OKX_INST_ID` 等 | 回测标的/周期/条数：`BTC-USDT`、`1D`、≤300 | 见 `.env.example` |

**回测 DSL 上下文**（`var` 点路径）：`bar.close`、`bar.prev_close`、`bar.ret`、`bar.i`；`position.is_open`（本段开始时是否持仓）。单边 **做多、全仓**；出场后净值不再随现货涨跌变化，直至再次入场。

**Webhook 行为简述**：配置 `WEBHOOK_URL` 后，(1) 每条 **首次写入库** 的交易所公告会 POST 一条 JSON，`kind`=`exchange_announcement`，并带 **`signal_id`**（`exchange_signals` 表主键）；若 Listing 引擎落库成功，另带根级 **`public_signal_id`**（ULID，与 **`GET /v1/signals?signal_id=`** 一致）及 **`engine_signal`**（内含同一 ULID）；**不**按 Telegram 个人过滤。(2) 链上信号：在 **已向订阅者发出至少一条即时推送** 或 **命中 `QUIET_HOURS`（不发推送但记账 + 去重）** 时 POST，`kind`=`chain_signal`，并带 **`signal_id`**（`chain_signals` 主键）、**`scored_signal_id`**（`scored_signals` 主键）、**`public_signal_id`**（**快照** `scored_signals` 的 ULID，与 **`GET /v1/signals?signal_id=`** 一致）以及 **`chain_public_signal_id`**（**发射行** `chain_signals.public_signal_id`，与 **`GET /v1/chain_signals?signal_id=`** 一致）。(3) **Fusion**：`FUSED_LISTING_ONCHAIN` 写入 `engine_signals` 成功后 POST **`kind`=`engine_fusion`**（交所场景下在单条 `exchange_announcement` 之后；链上场景在 `save_scored_signal` 后、可能与 `chain_signal` 的先后顺序取决于是否走即时推送）。Payload 另含 **`public_signal_id`**（融合行 ULID）及 `engine_signal_id`、`exchange_listing_engine_id`、`scored_signal_id` 等。**I2S 开启且存在评估行时**，`exchange_announcement` / `chain_signal` / **`engine_fusion`** 另可含根级 **`intelligence_summary`**（与 **`GET /v1/signals`** 返回子集同形、无投资建议表述；融合行与 listing 侧 `intelligence_assessment_id` 对齐）。若设置 `WEBHOOK_SECRET`，接收端可用请求体原始字节计算 **HMAC-SHA256**，与头 `X-AlphaEngine-Signature: sha256=<hex>` 比对。

**`/health`**（无需密钥）：除 `ok` / `service` 外，返回 **`db_ok`**（对当前 Storage 执行 **`SELECT 1`**：PostgreSQL 或允许的 SQLite）、**`rate_limit_backend`**（`off` / `memory` / `redis`）；使用 Redis 限流时含 **`rate_limit_redis_ok`**（`PING`），任一关键依赖失败时 **`ok`** 为 `false`。另含 **`source_health_schema`: 1** 与 **`source_health`**（与 Bot `/status` 同源：各所/Gecko 等 `last_ok_at`、`last_run_at`、`last_items`、`last_new`、`last_error` 截断摘要，无密钥）。另含 **`pipeline_exchange_round`**、**`pipeline_chain_round`**：交所 / 链上 ingest 管道 **最近一次完整轮次** 快照（`schema_version`、`kind`、`finished_at`、`sources`；`/health` 内字符串与整体体积有截断，过大时用 **`truncated`** + **`sources_keys`**），尚未写入时为 **`null`**。**TS 网关**（`services/api-ts`）的 **`GET /health`** 会 **探测** 上述 Python **`/health`**：**`gateway_ok`** 恒 `true` 表示网关本身已响应；**`ok`** 表示 **全栈**健康；完整上游 JSON 在 **`python_health`**（失败时 **`python_health_error`**）。详见 **`contracts/schemas/openapi-ts.yaml`** · `HealthGatewayTs`。

**只读 HTTP API**：在项目根配置 `SIGNALX_API_KEY` 和/或逗号分隔的 `SIGNALX_API_KEYS`（与单密钥并集）后执行 `uv run alphaengine-api`（兼容 `uv run signalx-api`）。所有 **`/v1/*` 成功响应** JSON 根级含 **`schema_version`: 1**（与 Webhook 的 `schema_version` 对齐），并带响应头 **`X-AlphaEngine-Api-Version: 1`**、**`X-AlphaEngine-Schema-Version: 1`**。`GET /health` 无需密钥，返回 **`schema_version`: 0**、**`service`**、**`db_ok`**、**`rate_limit_backend`**（及 Redis 时 **`rate_limit_redis_ok`**）、**`source_health`**、**`pipeline_exchange_round`**、**`pipeline_chain_round`**（字段含义见上一段 **`/health`**）；`GET /v1/announcements`（默认游标列表；传 **`url`** 则按公告链接 **精确**查 **`{"item": ...}`**，404 无此 URL）、`/v1/exchange_signals`（传 **`announcement_id`** 则按 `exchange_announcements.id` 查单条发射记录 **`{"item": ...}`**）、`/v1/chain_signals`（传 **`scored_signal_id`** 则按 `scored_signals.id` 查单条；传 **`signal_id`**（ULID）则按发射行 `public_signal_id` 查单条；二者互斥，返回 **`{"item": ...}`**）、**`/v1/scored_signals`**（默认按 `id` 游标分页；传 **`scored_signal_id`** 按快照主键取单条；若同时传 **`chain` + `token_address`**（或 **`address`**）则返回单条 **`{"item": ...}`**，404 表示无快照）、**`/v1/engine_signals`**（P2 Signal Engine：交易所域结构化信号；游标列表或传 **`engine_signal_id`** 取单条）支持 `Authorization: Bearer <key>` 或头 `X-API-Key`。默认 **关闭** Swagger（`/docs`、`/redoc`、`/openapi.json`）；本地调试可设 **`SIGNALX_API_DOCS=1`**。可选 **`SIGNALX_API_RATE_LIMIT_PER_MINUTE`**（按密钥）与 **`SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP`**（按客户端 IP，在密钥限流之后）：默认 **滑动 60 秒**；未配置 **`SIGNALX_API_REDIS_URL`** 时为 **单进程**内存计数，多 worker 不共享。配置 Redis 后为多实例共享的 **ZSET 滑动窗**（启动时 `PING` 失败则自动回退内存）。置于 Nginx/Caddy 等之后识别真实 IP 时，仅在受信代理后开启 **`SIGNALX_API_TRUST_PROXY=1`**，否则勿信 `X-Forwarded-For`（易被伪造）。链上 Webhook JSON 含 **`signal_id`**（`chain_signals.id`）、**`chain_public_signal_id`**（发射 ULID）、**`public_signal_id`**（快照 ULID）与 **`scored_signal_id`**（`scored_signals.id`，与 `/v1/scored_signals` 对齐）。

**只读 Web 控制台**：在已配置 **`SIGNALX_API_KEY`**（供服务端向 v1 鉴权）的前提下，先启动 `uv run alphaengine-api`，再运行 **`uv run alphaengine-web`**，浏览器访问 **`http://127.0.0.1:8788`**（见 `SIGNALX_WEB_*`）。页面包括 **`/`** 概览、**`/scored`** 链上快照、**`/engine`** 引擎信号（含 **`FUSED_LISTING_ONCHAIN`**）、**`/announcements`** 公告。控制台仅适合 **本机或受信网络**：页面**无登录**，勿直接暴露到公网。

### 4. 运行

```bash
python3 -m core.cli
# 或（自动加载 .env 和 PYTHONPATH）
bash scripts/run.sh
```

**健康检查（需联网）**：确认各交易所 / 链上接口能拉到数据。

```bash
uv run python scripts/smoke_data_sources.py
```

若已配置 `APIFY_TOKEN` 与 `KOL_USERNAMES`，脚本也会试跑一小次 Apify X（少量推文，控制用量）。

### 5. 订阅与指令（Telegram 投递渠道）

Telegram Bot 是 **M-DEL 投递面之一**；统一信号与主能力以 HTTP API / Web / Agent 为准（见上文与 PRD §3）。

1. 在 Telegram 搜索你的 Bot（如 `@YourBotName`）
2. 发送 `/start` 订阅本渠道的推送（首次订阅会附带**最近已入库**公告摘要；历史 URL 不会重复推送）

**USDT 收款（加密订阅）**：配置 `SIGNALX_USDT_DEPOSIT_ADDRESS` 等后，用户可发 **`/pay`** 查看说明。  
**自动开通 Pro（两选一或并存）**  
1. **链上 RPC**：用户 **`/bind_wallet 0x…`** + **`SIGNALX_PAYMENT_WATCH=1`** + **`SIGNALX_ETH_RPC_URL`**；`eth_getLogs` 匹配 USDT `Transfer` 的 `from`，满足 **`SIGNALX_PAYMENT_MIN_USDT`** 与确认数。  
2. **OKX 充值 API**：用户同样需 **`/bind_wallet`**（与链上转出钱包一致，以便用 API 返回的 **`from`** 匹配）；配置 **`SIGNALX_OKX_DEPOSIT_WATCH=1`** 与 OKX **API Key/Secret/Passphrase**（只读资金/充值权限即可）。轮询 `deposit-history` 中 **到账成功**（`state=2`）的记录，金额 ≥ **`SIGNALX_PAYMENT_MIN_USDT`**，可选 **`SIGNALX_OKX_DEPOSIT_CHAIN_FILTER`** 限制网络。  
内置幂等：`okx:dep:…` 与以太坊 `tx` 哈希分别记账；若某笔充值带 `txId` 且链上路径已处理，则 OKX 侧会跳过，**减少重复通知**。仍建议 **RPC 与 OKX 二选一** 为主。API Key 注意 **IP 白名单** 与 **切勿泄露/提交到仓库**。
3. 发送 `/help` 查看全部命令（**过滤、套餐、`/locale`、状态**等）
4. 发送 `/recent` 随时查看最近入库公告摘要（需已订阅）
5. 发送 `/status` 查看各所 / 链上数据源最近一次成功或错误（需已订阅）
6. 发送 `/settings`、`/plan`、`/filter_exchanges`、`/filter_events`、`/filter_chain` 管理个人偏好（**实时与日报**均套用交易所/事件/链上档位过滤；链上「即时」仍受 `plan` 限制）
7. 发送 `/test` 发一条**测试交易所推送**（与定时任务相同 `send_message` 路径，不入库）
8. 私聊发送 **`/feedback`** 反馈漏所、误推或链接问题（写入库表 `user_feedback` 供周会排查；若配置 **`SIGNALX_ADMIN_CHAT_IDS`** 可向其他管理员抄送摘要）
9. 发送 `/stop` 取消订阅

**套餐**：`/plan free` 不接收链上 **即时** 推送（交易所实时仍照发）；`/plan pro` 可按 `/filter_chain` 接收链上即时。全新安装默认新用户为 `free`；**自本版本起首次启动**会将**已有库中**原 `free` 行一次性升为 `pro`，以免静默改变老用户体验（见 `alphaengine_plan_compat_v2` 元数据；旧库可能仍为 `signalx_plan_compat_v2`）。

**收不到交易所推送？** 推送只在公告**第一次写入数据库**时触发。若你在首轮抓取**之后**才 `/start`，旧公告不会补发——用 `/recent` 可看摘要；之后有新 URL 仍会正常推送。

**每次重启都要重新 `/start`？** 订阅存在 **`subscribers` 表**（与公告、打分等同库），与 **`DATABASE_URL` 指向的 PostgreSQL** 同源。若从旧 SQLite 迁入，请用迁移脚本或导出 `subscribers` 再导入 PG。

**`curl …/health | python3 -m json.tool` 报 `Expecting value`？** 多数是 **8787 上没有 API 进程**（返回空或连接失败）。请另开终端执行 **`uv run alphaengine-api`**，再用 `curl -sS http://127.0.0.1:8787/health`（`-S` 会打出 curl 错误）或 **`./scripts/health-check.sh`**（**`ts`** / **`all`** 可探 TS 合并健康，见 [`HEALTH-RUNBOOK.md`](docs/operations/HEALTH-RUNBOOK.md)）验证。`/health` **不需要** API Key；未配置 `SIGNALX_API_KEY` 时仅 **`/v1/*`** 会 503。

**`/health` 观测（TS `3000` vs Python `8787`）**：**`gateway_ok`** 表示网关已响应；**`ok`** 表示全栈健康（含上游）。**`source_health`** 为各抓取源滚动状态；**`pipeline_exchange_round` / `pipeline_chain_round`** 为最近一整轮管道快照，可对照区分「单源失败」与「整轮结果」。有 **jq** 时示例：

```bash
# TS 网关（合并后的 python_health）
curl -sS http://127.0.0.1:3000/health | jq '{gateway_ok,ok,python_reachable,py_db:.python_health.db_ok,ex:.python_health.pipeline_exchange_round,ch:.python_health.pipeline_chain_round,sh_keys:(.python_health.source_health|keys)}'

# Python 直连（无 python_health 包装）
curl -sS http://127.0.0.1:8787/health | jq '{ok,db_ok,pipeline_exchange_round,pipeline_chain_round,source_keys:(.source_health|keys)}'
```

OpenAPI  **`contracts/schemas/openapi-ts.yaml`** 与 **`.specify/.../contracts/openapi-ts.yaml`** 须保持**字节一致**；`./scripts/ci.sh` 会运行 **`scripts/check-openapi-mirror.sh`**。

---

## 目录结构

```
AlphaEngine/
├── apps/               # web、cli、telegram-bot（入口）
├── services/           # api-ts、agent-runtime / execution-gateway（占位）
├── core/               # Python 核心域（intelligence / analysis / risk / execution …）
├── harness/            # Runtime + Assurance 验证层
├── contracts/          # OpenAPI、契约占位
├── data/               # db / cache / lake
├── infra/              # docker、k8s、env（含示例 config）
├── tests/              # unit / integration / harness
├── docs/
├── scripts/
├── .env.example
├── pyproject.toml
└── uv.lock
```

---

## PostgreSQL（真实库）

- 在 **`.env`** 配置 **`DATABASE_URL=postgresql://…`**（或 `postgres://…`）后，**Bot、`uv run alphaengine-api`、采集调度** 均通过 **`get_config()["storage_uri"]`** 连接 **PostgreSQL**；**`DB_PATH` 在此情况下不参与连接**（可删掉或保留作 SQLite 迁移源等）。
- **本地 / CI 测库**：设置 **`ALPHAENGINE_TEST_DATABASE_URL`** 或 **`DATABASE_URL`**（PostgreSQL）；见 `.github/workflows/ci.yml`。
- 首次连库：进程内会 **`init_db()` / `init_signals_db()`** 建表；从旧 SQLite 迁入见 **`scripts/migrate_sqlite_to_postgres.py`**。
- 启动时 **CLI / `alphaengine-api` / 调度器** 会打 **`Storage: PostgreSQL host=… database=…`**（不带口令）；`storage_backend` **恒为** `postgresql`。
- **`/health` 运维与告警**：[`docs/operations/HEALTH-RUNBOOK.md`](docs/operations/HEALTH-RUNBOOK.md)。CI：见 **`.github/workflows/ci.yml`**（主线路 + Postgres 集成 job）。

## 开发

```bash
# 运行测试（推荐 uv 环境）
uv run python -m pytest tests/unit -v
# 可选：PG 管道快照集成测（专用 URL：`ALPHAENGINE_TEST_DATABASE_URL`）
# 或与 .env 共用 DATABASE_URL：`ALPHAENGINE_PG_TESTS_USE_DATABASE_URL=1 uv run python -m pytest tests/integration/test_storage_pipeline_snapshots_postgres.py -v

# 本地拉起只读 HTTP API（默认 127.0.0.1:8787）后自检
# uv run alphaengine-api
# ./scripts/health-check.sh
# 双进程烟测（Python API + api-ts，须 .env 中 SIGNALX_API_KEY）：./scripts/verify-us1.sh
#   追加：VERIFY_US1_RUN_HEALTH_CHECK_ALL=1 ./scripts/verify-us1.sh（health-check all）
#   追加 G-04：VERIFY_US1_RUN_PROM_EXPORT=1 ./scripts/verify-us1.sh（见 HEALTH-RUNBOOK.md / alerting/README）
#   追加 F-04：VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1 ./scripts/verify-us1.sh（策略/回测列表）
#   追加 F-05：VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1 ./scripts/verify-us1.sh（执行 INTENT 列表，见 HEALTH-RUNBOOK.md）
#   若另设 SIGNALX_TS_BROWSER_GATE_PASSWORD，脚本会多测 BFF Cookie→/v1（无浏览器 Key）；见 docs/product/WEB-BOT-DUAL-ENTRY.md

# 全量基线：pytest + OpenAPI 双份校验 + api-ts + Web build + Playwright（Spec Kit T-001）
./scripts/ci.sh
# Linux CI 若 Playwright 缺系统库：于 apps/web 执行 npx playwright install-deps chromium（或带 --with-deps 的安装，见 Playwright 文档）

# 查看数据源说明
cat docs/reference/EXCHANGE-SOURCES.md

# 查看公告标准结构
cat docs/reference/ANNOUNCEMENT-SCHEMA.md
```

---

## 部署建议

- **本地/云服务器**：`nohup python3 -m core.cli &` 或使用 systemd/supervisor
- **容器**：可基于 Python 镜像打包，挂载 `./data` 持久化 DB
- **监控**：关注抓取失败、推送失败日志
- **Telegram `Conflict: getUpdates`**：同一 Bot **只能有一个进程**在轮询。启动时会在 `data/.alphaengine.lock` 加 **单实例锁**，重复运行会直接退出并提示。请关掉其它终端或 Cursor 里多余的 `uv run alphaengine`，必要时 `ps aux | grep alphaengine` 查进程。程序启动时会 **deleteWebhook**；推送仅用 `Bot.send_message`，不与长轮询冲突。
- **发消息「没反应」**：若已开 **私聊 LLM**（`SIGNALX_LLM_PRIVATE_CHAT_ENABLED=1` 且已配置 `OPENAI_API_KEY`），私聊里可直接发文字与 **`/research` 同一会话**；否则仍须用 **`/` 命令**。若在**群组**里发普通句、且 BotFather **Privacy mode** 为开启，Telegram 常不把群消息推给 Bot——请 **私聊**，或 `/命令@机器人名`，或 `/setprivacy` → Disable（自行评估）。
- **多轮记忆**：会话存在 **Bot 进程内存**中，**重启 Bot 进程会清空**；也可用 `/newchat` 手动清空。

---

## 相关文档

完整索引见 **[docs/README.md](docs/README.md)**。本地 **PostgreSQL 集成测**：**[infra/postgres/README.md](infra/postgres/README.md)**（`docker compose`，与 CI 凭证一致）。**含 PG 的全量 CI**：`bash scripts/ci-with-local-postgres.sh`。

- [项目规划（执行版）](docs/product/PROJECT-PLAN.md) — 闭环定义、阶段 A–C、工作包与验收、发布纪律
- [按架构迭代](docs/architecture/PRODUCT-ITERATION.md) — 波次 P0–P6、与阶段 A–C 叠加、双轨期、迭代自检清单
- [目标系统架构](docs/architecture/ARCHITECTURE.md) — Web / TS / Python / 存储 / 执行分层与目录映射
- [产品愿景与路线图](docs/product/PRODUCT-VISION-AND-ROADMAP.md) — 叙事、双目标、能力支柱、分阶段规划与 SKU 框架
- **[产品需求（PRD）— AlphaEngine](docs/product/PRD-AlphaEngine.md)**（唯一需求真源）
- [工程拆解](docs/product/ALPHAENGINE-ENGINEERING-BACKLOG.md)（从属 PRD）
- [技术设计](docs/plans/2025-03-19-alphaengine-phase1-design.md)
- [Phase 2 链上+X 设计](docs/plans/2025-03-19-alphaengine-phase2-chain-x-signal-design.md)
- [Apify 替代方案](docs/reference/APIFY-ALTERNATIVES.md)
- [公告标准结构](docs/reference/ANNOUNCEMENT-SCHEMA.md)
- [交易所数据源](docs/reference/EXCHANGE-SOURCES.md)
