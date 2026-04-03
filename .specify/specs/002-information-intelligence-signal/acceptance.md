# Acceptance Criteria — 002 information-intelligence-signal

> **增量验收**：在 **[001 acceptance](../001-alphaflow-platform/acceptance.md)** 仍全部成立的前提下，下列 **AC-I*** 须满足。  
> **证据**：pytest、`./scripts/ci.sh`、可选 PG 集成；日志抽样须含 `assessment_id`（T-122 后）。

---

## 架构挂钩（002 增补不变量）

| INV-ID | 条件 | 依据 |
|--------|------|------|
| **INV-I1** | **信息对象**（Fact / 入库行）**不**携带持久化 `tier`/`direction` 作为唯一真源；信号专用字段仅出现在 **信号层** 持久化或 `ActionableSignalView` | [spec.md](spec.md) FR-002-I2 |
| **INV-I2** | 任意对外 **Signal** 若由本特性生成，**须** 能解析到 ≥1 个 `fact_ref`（可为空仅当 `source_agreement=unknown` 且文档披露限制） | US-I1 |

---

## US-I1 — 稽核追溯

| AC-ID | Given | When | Then | 证据 |
|-------|--------|------|------|------|
| AC-I1.1 | 已完成一次上所流程且 `SIGNALX_I2S_ENABLED=1` | 查询对应 `engine_signals` 行（或 fusion） | 若存在 `intelligence_assessment_id`，则 `SELECT` assessment 行 **非空**；`fact_refs_json` **可解析** 为数组 | `pytest` + 手工 SQL 或 `Storage` API |
| AC-I1.2 | 同链上 scored 路径 | 查 `scored_signals` | **可选列** `intelligence_assessment_id` 与 assessment 一致（波次 T-112 后） | 集成测 |

---

## US-I2 — 工程边界

| AC-ID | Given | When | Then | 证据 |
|-------|--------|------|------|------|
| AC-I2.1 | 单元测试注入 mock fetcher | 跑单测管道辅助函数 | **先** persist fact（或 envelope），**再** `build_assessment`；不得在同一函数内「未入库 direct score」作为 **唯一** 路径 | `test_pipeline_fact_before_assessment` |
| AC-I2.2 | `IntelligenceAssessment` 构建 | 重复相同 fact 集合指纹运行两次 | **不产生** 无界重复行：**upsert** 或 **单一 revision**（见 FR-002-X1） | `test_assessment_idempotent` |

---

## US-I3 — 用户可见摘要（可选波次）

| AC-ID | Given | When | Then | 证据 |
|-------|--------|------|------|------|
| AC-I3.1 | API 已暴露 `intelligence_summary`（T-140） | `GET /v1/signals` 或详情 | JSON 含 `source_agreement` 与 `confidence`（0～1）；**无**收益承诺文案 | OpenAPI + pytest |
| AC-I3.2 | Web 已接（T-141） | 打开详情 | 展示与 API 一致；404/空态不影响列表 | `apps/web/e2e/smoke.spec.ts`（**002 AC-I3.2** mock 单条）或手工 |

---

## US-I4 — 供给健康

| AC-ID | Given | When | Then | 证据 |
|-------|--------|------|------|------|
| AC-I4.1 | 源处于 backoff（模拟 `fetch_should_skip_backoff=True`） | `build_*_assessment` | `payload_json` 含 **degraded** 标记 **或** `confidence` **不高于** 配置上限 | `test_assessment_degraded_source` |

---

## 发布门禁（002 特有）

- [x] 001 **全局门禁**仍勾选（与 001 `acceptance.md` / `SPEC-SYNC.md` 一致）  
- [x] `FR-002-*` 在 [traceability.md](traceability.md) 映射到 **Task** 与 **AC**  
- [x] `SIGNALX_I2S_ENABLED` 默认 **关**（`get_config()` / `.env.example`）；生产若开启须显式配置并满足 AC-I1.x  

---

**acceptance.md 版本**：0.2
