# AlphaEngine — 项目迭代计划

> **用途**：在 **[ARCHITECTURE.md](../architecture/ARCHITECTURE.md)** 叙事下，给出 **可排期的阶段、波次、模块焦点与验收出口**；团队每季或每层复盘时更新「当前阶段」与日期。  
> **原则与禁令**：迭代规则（P-1～P-8）、双轨期、开工清单见 **[PRODUCT-ITERATION.md](../architecture/PRODUCT-ITERATION.md)**。  
> **商业闭环与 A/B/C 工作包**：[PROJECT-PLAN.md](PROJECT-PLAN.md)。**工程任务细表**：[ALPHAENGINE-ENGINEERING-BACKLOG.md](ALPHAENGINE-ENGINEERING-BACKLOG.md)、[specs/001-alphaflow-platform](../../specs/001-alphaflow-platform/README.md)。

---

## 1. 计划结构（如何读本文）

| 层级 | 内容 |
|------|------|
| **里程碑（M0～）** | **对外/阶段关口**的粗粒度切分（发布叙事、少数量）：见 **[MILESTONES.md](MILESTONES.md)**（与本文波次、下表 **互查**） |
| **架构波次** | P0～P6 与 **P3.5（Harness / H-1）** — 与 `PRODUCT-ITERATION.md` §3 **一一对应**，本文不重复原则条文，只写 **退出标准与模块映射** |
| **产品阶段** | 与 `PROJECT-PLAN.md` 阶段 A→B→C **叠加**：同一轨迭代可同时推进「网关波次」与「增长闭环」 |
| **模块（M-*)** | 见 `ARCHITECTURE.md` §10；本文表格标明 **每波次主责 M-*** |

---

## 2. 架构波次 × 模块 × 建议节奏（日历由团队平移）

以下 **「建议时长」** 为单团队全职等价的粗粒度；可多轨并行压缩。

| 波次 | 架构焦点 | 主责 M-*（次责） | 建议时长 | 退出标准（Definition of Done） |
|------|-----------|------------------|-----------|--------------------------------|
| **P0** | TS 网关 + Python 只读 API | M-AGT（网关）、M-SIG（只读暴露） | 已建成基线 | `api-ts`：`/health`、`GET/POST /v1/*` 代理稳定；OpenAPI 与实现对齐；`verify-us1.sh` 或等价烟测绿 |
| **P1** | Web + TS 鉴权 | `apps/web`、M-AGT | 已建成基线 | 浏览器 **不** 长期嵌入生产 `SIGNALX_API_KEY`；核心只读经 TS；见 `ARCHITECTURE.md` §5.3 |
| **P2** | Agent 首条闭环 | M-AGT、M-SIG/M-BT（工具） | 已建成基线 | `POST /agent/invoke` 可用工具 + 配额；符合 P-7（无直写事实层、无绕过 INTENT） |
| **P3** | Python 内部服务化 | M-DATA、M-FEAT、M-SIG、runtime | 2～4 周起 | 重逻辑边界清晰；内部契约版本化；便于独立扩缩（HTTP/gRPC 择一写进架构脚注） |
| **P3.5** | **Harness 最小集（H-1）** | M-BT、M-STR、M-EXE（审计关联）、存储 | **硬性**：可成交前 | **H-1**：至少一类留痕（Replay / Simulation / Risk Check）与 INTENT 或策略 id **可追溯（H-2）**；见 `ARCHITECTURE.md` §11；未完成且无 **书面豁免** 不得宣称生产执行就绪（**P-8**） |
| **P4** | Feature / Strategy / Backtest 同源 | M-FEAT、M-STR、M-BT | 4～8 周 | 线上与回测 **同一套特征构建路径**；`feature_manifest_hash` 与文档口径一致 |
| **P5** | 存储升级 | 横切基础设施 | 按负载驱动 | **PG** 已为事实层默认；按需强化 **Redis**（广用缓存/锁）、**时序/OLAP**；见 `ARCHITECTURE.md` §6；无超前堆栈 |
| **P6** | Execution（可选） | M-EXE、风控、未来 `services/execution-*` | 独立立项 | **仅**在合规与 PRD §12 就绪后；满足 **C 链、P-7、P-8、H-1/H-2**；默认不托管 |

**情报线并存**：**M-DEL**（Telegram/Webhook）与 Web/API 并行时，须在文案与权限上 **产品线区分**（见 `WEB-BOT-DUAL-ENTRY.md` 等）。

---

## 3. 与 PROJECT-PLAN 阶段 A/B/C 的叠加（推荐）

| 阶段 | 商业主旨 | 与波次关系 |
|------|-----------|------------|
| **A（0～3 月）** | 闭环骨架：信任、付费、第二条腿 API/Web | **巩固 P0～P1**，完成 A5 与 TS 主路径；P2 加厚工具与观测 |
| **B（3～6 月）** | 工作台、商业化、运维 | **P3** 服务化 + **P4** 特征/回测加厚；按需 **P5** 前置（Redis 限流等） |
| **C（6～12 月）** | 纵深与企业化 | **P5** 完整数据路径；仅评审通过后进入 **P6**；**P3.5** 对任何可成交宣传为硬前置 |

---

## 4. 近期迭代节奏（Sprint 模板）

复制到例会或看板；**每迭代最多 2 条能力主轴**（与 `PRODUCT-ITERATION.md` §2 之 **P-5** 一致）。

```markdown
## 迭代：第 __ 周 / 负责人 __

### 主轴（≤2）
1. __________ → 波次 P__ ；M-__ 
2. __________ → 波次 P__ ；M-__

### 架构合规（摘自 PRODUCT-ITERATION §5）
- [ ] P-7：Agent 未直写事实层、未绕过 Risk/INTENT
- [ ] 若触碰可成交路径：P-8 / H-1 / H-2 已满足或已登记豁免
- [ ] 密钥与双轨策略未倒退

### 交付
- [ ] 代码 + 测试（`scripts/ci.sh` 或等价）
- [ ] 涉及的 README / OpenAPI / SPEC-SYNC 已更新
```

---

## 5. 具体告诉你：分阶段做什么（可直接照做）

### 5.1 当前事实（以仓库为准，2026-04）

| 波次 | 状态 | 你怎么验证 |
|------|------|------------|
| **P0** | 已具备 | 起 `alphaengine-api` + `api-ts`，跑 `./scripts/verify-us1.sh`（兼容 `signalx-api`） |
| **P1** | 已具备 | `apps/web` 经 `VITE_API_BASE` 打 TS，生产不设浏览器里的 Python Key |
| **P2** | 已具备 | `POST /agent/invoke`（如 `search_signals`、`submit_backtest`）+ 配额相关测试绿 |
| US-3～US-6（Spec 001） | 已勾选 | 见 `specs/001-alphaflow-platform/tasks.md` |

**结论**：团队主线已不是「从 0 造网关」，而是 **加厚数据与证明链（P3 → P3.5 → P4）**，并与 **PROJECT-PLAN 阶段 A** 的商业项并行。

#### 当前迭代（工程快照 · 随合并更新）

| 项 | 内容 |
|----|------|
| **主轴** | **盒 3（起手）**：P3.5 **H-2** 可审计留痕表 + `POST/GET /v1/harness/verification-traces`；可选 **`SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM`** 作 INTENT `confirm` 前 **H-1** 门禁。盒 1/2 基线保持。 |
| **验收** | `./scripts/ci.sh`；`verify-us1.sh`（含经 TS 的 **`/v1/harness/*`**）；`pytest tests/unit/test_harness_h2_trace.py`；`services/api-ts` 集成测覆盖 harness 透传 |
| **下一盒** | 盒 3 加深：Replay/Simulation 真实输入包、与 Assurance 场景库对齐；或盒 4 P5 |

### 5.2 接下来 4 个时间盒（建议按顺序；人多可并行）

**盒 1（约 2 周）— P3 起手：采集与服务边界**

1. 选定一块「最重」的 Python 逻辑（例如某条 ingest / pipeline），写成 **稳定内部契约**（模块入口 + 错误语义 + 版本注记），文档记到 `PYTHON-PACKAGE-MAP.md` 或对应 README。  
2. M-DATA：**ingest 幂等 + 失败可观测**（已有 `ingest_runs` 方向则补全监控字段或仪表盘占位）。  
3. 每合并一条：跑 `./scripts/ci.sh`。

**盒 2（约 2～3 周）— P4 加厚：特征 / 信号 / 回测同源**

1. M-FEAT：巩固 **注册表 + `feature_manifest_hash`** 与线上路径一致（与 `test_feature_registry_t045.py`、回测创建链路对齐）。  
2. M-SIG：统一对外 Signal 与 PRD-AlphaEngine §5 字段；修文档与 OpenAPI 漂移。  
3. M-BT：至少 **一条**「同一特征版本」从线上特征构建到回测结果的 **可叙述路径**（Release note 里写清）。

**盒 3（约 3～4 周）— P3.5：H-1 / H-2 最小集（硬性，若对外谈执行）**

1. 从三种留痕里 **至少实现一种可演示**：**Replay**（固定输入重放信号/策略输出）、**Simulation**（执行仿真占位也可）、或 **Risk Check**（与 INTENT FSM 对齐的导出）。  
2. 留痕须能关联 **`feature_manifest_hash`、策略 version、`intent_id`（若有）** — 见 `ARCHITECTURE.md` §11 **H-2**；创建体可选 **`scenario_id`**（与 `payload` 并存时以 `payload.scenario_id` 为准）。  
3. **M-SIG 对齐 PRD §5**：`scored_signals` / `engine_signals` 持久化 **`public_signal_id`（ULID）**，`GET /v1/signals` 的 **`signal_id`** 使用该列（`signal_ref` 仍为 `scored:id` / `engine:id`）。  
4. 未完成前：**不得**对外宣称「生产可成交」（`PRODUCT-ITERATION` **P-8**）。

**盒 4（按需）— P5 / P6**

1. **P5**：事实层已在 **PG**；当出现 API 多实例、会话共享、更广的缓存/锁 — 按 `ARCHITECTURE.md` §6 **强化 Redis** 与（按需）只读副本/时序，Schema 变更须附迁移注记。  
2. **P6**：仅合规与 PRD §12 评审通过后立项；默认不接托管。

### 5.3 与商业阶段 A 对齐时，「具体」要交什么

| PROJECT-PLAN 工作包 | 你交付的具体物 |
|---------------------|----------------|
| **A5** 第二条腿（API 或 Web） | 对外只读 **经 `api-ts`**；README 里写清一键启动与 Key 策略 |
| **A2** 信任 | `/status` 或等价：**各数据源最近成功/失败** 对用户或运营可见 |
| **A4** 付费 | Pro 与 `plan` 一致；runbook 写 **链上/OKX/手工开 Pro** 其一 |
| **A3** 所级信号 | `docs/plans/` 里 **一页** 映射：所级事件 → Engine → 档位（可回滚） |

### 5.4 若只要「这一周」的三件事

1. 跑通 `./scripts/ci.sh`，把失败项清零。  
2. 从 **盒 1** 选一条边界（一个模块 + 一页 README）。  
3. 与产品对齐：**是否触碰可成交话术** — 若碰，**盒 3（P3.5）** 提到与功能同等优先级。

---

## 6. 剩余未完成需求与建议波次（2026-04 · Spec 001 已交付后）

> **背景**：[`specs/001-alphaflow-platform/tasks.md`](../../.specify/specs/001-alphaflow-platform/tasks.md) 与 **acceptance v1.8** 已勾选；下列为 **`SPEC-SYNC`**、**`ARCHITECTURE.md`** 与 **商业计划** 仍要求的 **差距项**，用于排 **Wave F 及以后**（命名延续 `plan.md` Wave A～E）。

| ID | 剩余需求 | 建议波次 / 盒 | 验收 / 证据（建议） | 仓库快照（2026-04） |
|----|-----------|----------------|---------------------|---------------------|
| **G-01** | **`constitution.md` 全文**法务/TL 终审（非代码自动化） | 发版门禁 | [`CONSTITUTION-REVIEW-CHECKLIST.md`](../operations/CONSTITUTION-REVIEW-CHECKLIST.md) 表 A/B 勾选 + `SPEC-SYNC.md` 链入 | **清单已落地**；签批仍待人审 |
| **G-02** | **P1 收口**：生产 **Web** 去除长效 **`VITE_*` 生产密钥**；BFF 会话 / Cookie / 反向代理鉴权（见 **`ARCHITECTURE.md` §5.3**） | Wave **F** | 渗透/自查清单；`WEB-BOT-DUAL-ENTRY.md` 更新 | **BFF + 构建门禁**：`vite.config.ts` 生产构建对「内联 Key 且无 BFF」**告警**；**`VITE_ENFORCE_NO_BROWSER_KEY=1`**（**`ci.sh`** 已设）**失败构建**；`WEB-BOT-DUAL-ENTRY` / `apps/web/README` 已更新 |
| **G-03** | **P3.5 加深**：**H-1** 与 INTENT `confirm` 的默认策略（已有 env 钩子则补 **运维默认** 与文档）；**Replay/Simulation** 与 **`harness/assurance/scenarios/`** 场景库对齐 | 盒 3+ | 新增/固化场景 JSON；`test_harness_h2_trace.py` 覆盖扩展 | **大部已交付**：场景库 JSON + `test_harness_*` + `verify-us1`；`scenarios/README` 已补 **`live_trading_allowed` / `SIGNALX_EXECUTION_MODE`** 双控说明；H-1 **默认仍为 env 显式开启** |
| **G-04** | **可观测 → 告警**：`/health`（TS+Python）字段 **`ok`/`gateway_ok`/`python_health`/管道轮次** 的 **Runbook + 告警规则**（Prometheus/云监控择一） | P5 前置 | 一页 Runbook；staging 演练记录；**指标导出脚本 + 示例规则** | **Runbook v1.2 链**：`alerting/README` · `health_export_prom_metrics.py` · `prometheus-health-alerts.example.yml`；**M1**：[`M1-CHECKLIST.md`](../operations/M1-CHECKLIST.md)；Staging 演练仍待人填 |
| **G-05** | **CI 可选 PG**：流水线 **service container** + `ALPHAENGINE_TEST_DATABASE_URL` 跑 **`test_storage_pipeline_snapshots_postgres.py`**（与默认 skip 并存） | Wave F | 独立 job 绿；不在默认 PR 阻塞时可 `workflow_dispatch` | **已**：`.github/workflows/ci.yml`；**本地**：`infra/postgres/docker-compose.yml`（与 CI 同 `ae_ci` 凭证）+ `infra/postgres/README.md` |
| **G-06** | **Agent `chat` 模式**：多轮、审计、滥用面（与 **P-7** 一致：不直写事实层、不绕过 INTENT） | P2+ | OpenAPI + pytest + 配额/日志字段 | **已**：`audit`、限额、Web chat、OpenAPI、`verify-us1` 显式 **`mode: stub` + `audit` 校验** |
| **G-07** | **P6 实盘 / 托管**：仅 **PRD §12** + **`live_trading_allowed()`** 双控后 **单独立项** | 禁止默认放入常规 Sprint | 立项 + **P-8** 豁免或 H-1/H-2 登记 | **未**（刻意不纳入常规 Sprint） |

**排期建议**：每迭代 **≤2 条主轴**（`§4`）；优先 **G-01（若即发版）** → **G-02**（外网 Web）→ **G-04**（运维）与 **G-03**（Harness）按团队人数并行。

> **「仓库快照」**列仅便于一目了然；**仍以代码与 README 为准**。§6 **保留各 ID** 以便对照架构/商业计划。

---

## 7. 本文件维护

| 动作 | 负责人 | 频率 |
|------|--------|------|
| 更新「当前阶段」与实践日期 | PM + TL | 每季或每大版本 |
| 波次与 H-1 阈值变更 | TL | 先改 `ARCHITECTURE.md` §11，再改本文与 `PRODUCT-ITERATION.md` |
| 任务勾选 | 工程 | 与 `ALPHAENGINE-ENGINEERING-BACKLOG`、`specs/001-alphaflow-platform/tasks.md` 同步 |
| **§6 剩余表** | TL + PM | Spec 大版本交付后或每季复核 |

---

**版本**：1.4 · 2026-04-02（§6 **G-04**：Prometheus 导出 + `M1-CHECKLIST`）  
**上一文档**：[PRODUCT-ITERATION.md](../architecture/PRODUCT-ITERATION.md) v1.4  
**对照 Plan**：[`specs/001-alphaflow-platform/plan.md`](../../.specify/specs/001-alphaflow-platform/plan.md) §7
