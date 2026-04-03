# Tasks — M-I2S 002（依赖有序 · Speckit）

> **格式**：`- [ ] [TASK-ID] [P] [US-*] [FR-*] 描述` — `[P]` 表示可与同相依赖任务并行。  
> **母 traceability**：[001 traceability](../001-alphaflow-platform/traceability.md) 仍有效；本文件 **增量** FR-002-*。

---

## Phase I0 — 规格与域类型（无 DB）

- [x] [T-100] [US-I2] [FR-002-I1][FR-002-N1] 冻结 `fact_ref` 约定：在 `core/domain/` 或 `intelligence/assessment/` 增加 `FactRef`/`validate_fact_ref`（或文档 + 轻量 helper）；`fabric/envelope.py` 引用对齐说明（注释或 docstring）  
- [x] [T-101] [P] [US-I2] [FR-002-N1] 新增 `IntelligenceAssessment` **dataclass**（与 [data-model.md](data-model.md) 一致，`core/intelligence/assessment/models.py`)  
- [x] [T-102] [P] [US-I2] [FR-002-N2] `source_agreement` 枚举与 **规则桩** `agreement_from_facts()`（`core/intelligence/assessment/agreement.py`)  

---

## Phase I1 — 持久化

- [x] [T-110] [US-I1] [FR-002-N1][FR-002-X1] PG：`signals_schema_pg.py` 追加 `intelligence_assessments` + 索引（`Storage` 仅 PostgreSQL）  
- [x] [T-111] [P] [US-I1] [FR-002-N1] `Storage`：`save_intelligence_assessment`、`get_intelligence_assessment_by_id`、可选 `upsert_by_subject_kind`  
- [x] [T-112] [US-I1] [FR-002-S2] `engine_signals` / `scored_signals` 增加 **可空** `intelligence_assessment_id`（PG + SQLite migration 路径与现有 `ALTER`/初始化一致)；`insert_engine_signal(..., intelligence_assessment_id=)`  

**自动化证据**：`uv run python -m pytest tests/unit/test_intelligence_assessment.py -q`  

---

## Phase I2 — 构建与管道

- [x] [T-120] [US-I2] [FR-002-N3] `build_exchange_listing_assessment(...)`：输入 `FactEnvelope` + 健康快照 + 可选 X/CEX 特征 → `IntelligenceAssessment`  
- [x] [T-121] [P] [US-I2] [FR-002-N3] `build_chain_pool_assessment(...)`：输入链上 `ChainSignal` 上下文 + CEX 布尔 + 健康  
- [x] [T-122] [US-I2] [FR-002-X2] `pipeline.py`：**在 persist 成功后** 调用 builder + `save_*`；由 `SIGNALX_I2S_ENABLED` 控制；日志带 `assessment_id`  
- [x] [T-123] [P] [US-I4] [FR-002-N3] backoff/健康：当源 degraded 时 `confidence` 上限与 `payload_json.source_health_factor`  

---

## Phase I3 — 信号派生

- [x] [T-130] [US-I2] [FR-002-S1] `actionable_signal_view_from_assessment(...)` 映射 `ActionableSignalView`；`run_exchange_listing_os_flow` **切换**为调用该函数（保留旧路径对照至 AC 绿）  
- [x] [T-131] [US-I1] [FR-002-S2] 写 `engine_signals` / 链上 scored 流程中 **回填** `intelligence_assessment_id`（可空兼容旧数据）  

---

## Phase I4 — API / 产品（可选）

- [x] [T-140] [US-I3] [FR-002-S1] `GET /v1/signals` 或详情：可选嵌套 `intelligence_summary`（不含投资建议措辞）；走 **001** OpenAPI 变更流程  
- [x] [T-141] [P] [US-I3] `apps/web`：详情抽屉展示 `source_agreement` + `confidence`（若 API 返回）  

---

## Phase I5 — 文档与自检

- [x] [T-150] [US-I2] [NFR-002-3] `ARCHITECTURE.md` 或 `PYTHON-PACKAGE-MAP.md`：**单段**指向 `.specify/specs/002-information-intelligence-signal/`  
- [x] [T-151] [P] 更新 [specs/README.md](../README.md) 索引（002 行）；001 `SPEC-SYNC.md` 增加「002 子规格」勾选项（若维护者要求）  

---

## 依赖关系（摘要）

`T-100→T-101→T-110→T-120→T-122→T-130`；`T-112` 可与 `T-111` 并行；`T-140` 依赖 `T-130` 与 001 契约评审。

---

## 实现锚点（任务 ↔ 代码 · 审计）

| Task | 主要路径 |
|------|-----------|
| T-100～T-102 | `core/intelligence/assessment/*` |
| T-110～T-112 | `signals_schema_pg.py`、`storage.py` |
| T-120～T-123 | `assessment/builder.py`、`ingestion/pipeline.py` |
| T-130～T-131 | `intelligence/assessment/view_map.py`、`flows/exchange_listing.py`、`value_flow.py` |
| T-140～T-141 | `api_server.py`、`openapi-ts.yaml`、`App.tsx` |
| 补遗 | `chain_signals.intelligence_assessment_id`、`public_summary.py`、Webhook（`exchange_announcement` / `chain_signal` / `engine_fusion`）可选 `intelligence_summary`；OpenAPI **`WebhookOutboundPayload`**（0.1.14）；**`services/api-ts/src/webhook-outbound.ts`**（TS 类型 + `webhookPayloadKind`）；npm **`exports["./webhook-outbound"]`**；根目录 **`contracts/README.md`**；**`PYTHON-PACKAGE-MAP.md`**「契约与网关」；`tests/integration/test_intelligence_assessment_pg.py`；**`tests/pg_integration_schema`**；Playwright **AC-I3.2**；`scripts/quick-verify.sh`；`signals_schema_pg` ALTER |  

**tasks.md 版本**：0.3
