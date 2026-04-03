# 产品需求文档（PRD）— AlphaEngine

> **产品名称**：**AlphaEngine**（发行名 `alphaengine`；环境变量保留 `SIGNALX_*` 前缀兼容）。  
> **文档性质**：本仓库**唯一现行产品需求真源**。其它文件名若出现「AlphaFlow」「Phase1 独立 PRD」等，均已**归档或指针化**，不得与本文并列作为需求权威。  
> **工程叙事**：系统分层、价值流、M-* 模块 ID、H-1/H2 以 [`docs/architecture/ARCHITECTURE.md`](../architecture/ARCHITECTURE.md) 为准。  
> **字段级契约与验收分解**：[`data-model.md`](../../.specify/specs/001-alphaflow-platform/data-model.md)、[`openapi-ts.yaml`](../../contracts/schemas/openapi-ts.yaml)、特性包 [`acceptance.md`](../../.specify/specs/001-alphaflow-platform/acceptance.md)。

---

## 〇、文档控制

| 项 | 内容 |
|----|------|
| **维护** | 产品范围 / 优先级由本 PRD 变更；任务拆解与 FR 追溯见 `.specify/specs/001-alphaflow-platform/tasks.md`；**对外阶段关口**见 [`MILESTONES.md`](MILESTONES.md)（与 [`ITERATION-PLAN.md`](ITERATION-PLAN.md) 波次互查） |
| **历史** | 原《PRD-AlphaFlow-AI》《PRD-AlphaEngine-Phase1》全文已由本文吸收；git 历史可检索旧稿 |
| **修订** | 语义变更须同步：`data-model.md`、OpenAPI、关键代码注释中的「PRD §」引用 |

---

## 一、产品定位

AlphaEngine 是 **加密市场对「可溯源情报与结构化信号」的软件**，核心用户价值是 **更快、更全地获知上新/上架类事实**，并在授权前提下向 **策略与回测**、**半自动执行意图（INTENT）** 延伸。

- **是**：数据采集、规则/可解释信号、只读 API、Web 机会流、Telegram/Webhook 投递、平台 Agent（工具调用）、策略草稿与回测门面、执行闸门与 INTENT 状态机。  
- **不是**：托管用户资产、收益承诺、无确认的全自动实盘默认路径、单一 LLM 绕过事实入库与风控门控。

**命名说明**：历史上文档曾使用 **AlphaFlow** 指代「投研闭环」愿景；**现统一为 AlphaEngine 一条产品线**，原双品牌叙事作废，仅保留「情报 vs 分析/执行」的**能力分区**（见架构 §3 价值流），不再有第二个产品名需求文档。

---

## 二、目标用户与场景

| 用户 | 典型诉求 |
|------|-----------|
| 新币/上新关注者 | 多所公告 + 链上 listing 线索的即时或 digest 推送 |
| 数据向交易者 | 统一信号列表、证据字段、`schema_version`、可对接回测 |
| 进阶用户 | Pro 档位、链上档位偏好、`/research` 等（在配置允许时） |

订阅与展示边界须符合 **非投顾披露**（见 §8 与 Web 页脚实现）。

---

## 三、当前版本能力范围（须实现或已具备）

以下与仓库代码主路径一致；细部验收以 **acceptance.md** 与 CI 为准。

| 域 | 需求要点 | 说明 |
|----|-----------|------|
| **数据采集（M-DATA）** | 多所公告轮询/API、链上 GeckoTerminal、可选 X/Apify；失败可观测、退避、幂等入库 | 非全链 TX/钱包索引 |
| **特征（M-FEAT）** | 特征注册表、manifest hash、与回测版本锁 | 非独立 Feature Store / ClickHouse |
| **信号（M-SIG）** | 交易所域引擎分、链上评分、fusion；统一 `GET /v1/signals` | 字段见 §5 与 OpenAPI |
| **投递（M-DEL）** | Telegram Bot（订阅、模板/LLM 简报、静默、digest）、Webhook | 邮件推送不在范围 |
| **API / 网关** | Python FastAPI v1；TS 网关代理与 BFF 会话；鉴权与健康合并 | 浏览器不得长期内置生产 API Key（见 acceptance INV-4） |
| **前端** | React 机会流、筛选、证据与标签；可选 Agent 表单 | 非五页全量投研站点 |
| **策略与回测（M-STR / M-BT）** | 策略草稿、`jsonlogic` 沙箱、`POST/GET /v1/backtests`、占位/简化内核 | 非 Walk-forward / 多内核生产回测 |
| **执行（M-EXE）** | INTENT FSM、`live_trading_allowed()` 默认 **False**；守卫与审计字段 | **无** 默认真实报单、**无** KMS 托管密钥产品化 |
| **Agent（M-AGT）** | `POST /agent/invoke`、检索信号/特征/提交回测、按 Key 配额 | 非全量 Trading Router 商业化 |
| **存储** | SQLite 与 PostgreSQL（`DATABASE_URL`）；可选 Redis 限流 | 非目标态全量 ClickHouse |
| **支付与开通（可选）** | 链上 USDT / OKX 充值监听与存储对接 | 非完整计费 SaaS |

---

## 四、路线图与非目标（与实现差距）

当前代码**不承载**以下需求（保留作排期，工程拆解见 [`ALPHAENGINE-ENGINEERING-BACKLOG.md`](ALPHAENGINE-ENGINEERING-BACKLOG.md)，以 **本 PRD §3～4 为优先interpretation**）：

| 项 | 状态 |
|----|------|
| 主流链全量 TX/钱包流、Orderbook/Funding、DeFi TVL 管道 | **未做** |
| Raw→Structured→Feature 全分层血缘与采集 SLA | **部分 / 雏形** |
| Signal 全谱系（Momentum/Flow/SmartMoney 等）与 ML 校准体系 | **未做** |
| 策略可视化编辑、组合策略、Institutional SKU | **未做** |
| 生产级回测调度与多内核 | **未做** |
| 真实交易所下单适配器、托管模式、KMS | **未做** |
| ClickHouse、完整 Agent 计费与多工具编排 | **未做** |

**邮件推送**、**Phase1 文档中的「Free 固定延迟 15–30 分钟队列」**：未作为现行强制需求；Free/Pro 差异以实现为准（即时 cap、链上档位、digest 等）。

---

## 五、统一数据契约（Signal / Strategy / Execution）

对外 Signal 至少满足以下**原则**（与 OpenAPI `UnifiedSignalItem` 及实现一致；**字段级真源**以 `data-model.md` + `openapi-ts.yaml` 为准，避免三处漂移）：

| 字段族 | 要求 |
|--------|------|
| 标识 | `signal_id`（ULID）、`schema_version` |
| 时间与有效性 | `valid_from` / `valid_to`（机会流类须可对齐 24h 窗口等逻辑） |
| 证据与溯源 | `evidence`、`provenance`（可与实现字段名映射） |
| 策略 | `strategy_id`、`version`、`status`（draft/active/archived） |
| INTENT | `intent_id`、状态机、风控与审计字段 |

Strategy 表达式须在 **沙箱**内执行；Execution 须在 **用户密钥或审批托管** 产品策略允许后方可扩展（现行默认不接实盘）。

---

## 六、用户分层与权限（摘要）

Free / Pro（及未来 Institutional）能力矩阵以 **`permissions-matrix.md`** 为工程摘录；产品侧以 **本 PRD §3～4** 划定已交付与未交付边界。  
Telegram `plan`、管理员授权、`subscriber_prefs` 与 Web/API Key 分层须一致于架构中的 **风控横切** 描述。

---

## 七、成功度量、NFR 与合规（摘要）

- **过程指标优先**：抓取健康、推送延迟、覆盖交易所数、可解释性；**胜率/收益类**仅内部或私密报告，对外须遵守 **非投顾与禁止收益承诺**（与原稿 KPI 边界一致）。  
- **NFR**：可用性、延迟、可观测、i18n、灾备等以阶段裁剪；目标值见架构与运维 Runbook。  
- **合规**：非投顾、AI 输出可溯源、半自动确认、执行前披露；与 `.specify/memory/constitution.md` 及法务裁定一致。

---

## 八、与规格包（Spec Kit）的关系

- **产品范围与路线图**：**本文档**。  
- **用户故事、FR 编号、任务勾选、Given/When/Then**：`.specify/specs/001-alphaflow-platform/`（特性包 **001** 名称保留，指 **AlphaEngine** 实现包）。  
- 若 spec 与本文冲突，**以本文 §3～4 产品范围为准**，并应发起 spec 修订以消除矛盾。

---

## 九、修订记录

| 版本 | 日期 | 变更摘要 |
|------|------|----------|
| 1.0 | 2026-04-02 | **合并** AlphaFlow / Phase1 / 差距分析中的有效需求为 **AlphaEngine 单一 PRD** |

---

**版本**：1.0 · **AlphaEngine 唯一产品需求真源**
