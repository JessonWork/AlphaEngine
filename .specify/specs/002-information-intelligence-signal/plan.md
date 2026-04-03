# Technical Plan — 002 information-intelligence-signal

**Constitution**：[`.specify/memory/constitution.md`](../../memory/constitution.md)  
**Spec**：[spec.md](spec.md)  
**Research**：[research.md](research.md)  
**架构**：[ARCHITECTURE.md](../../../docs/architecture/ARCHITECTURE.md) — 本 Plan **不新增第四层**，仅细化 **情报域内 I²S** 与 **进入分析层** 的接口。

---

## 1. 技术原则

1. **单向依赖**：`intelligence.ingestion` →（ facts ）→ `intelligence.assessment`（新建）→ `analysis.signals` / `domain.ActionableSignalView`。禁止 `scrapers` 直接 import 信号持久化。  
2. **兼容渐进**：首期 **允许** 信号仍由旧路径生成，但 **同一 PR 波次** 内须引入 **并行写入 assessment** 或 **feature flag** `SIGNALX_I2S_ENABLED`（默认 `0`，联调后 `1`）。  
3. **存储真源**：PostgreSQL 为生产真源；SQLite 单元测与本地对齐 `Storage` 现有模式。

---

## 2. 目录与模块映射（目标态）

| 组件 | 路径（建议） | 职责 |
|------|----------------|------|
| 信息模型 | 既有 `core/domain/facts.py`、`core/fabric/envelope.py`、`core/intelligence/normalization/` | 不变更职责，仅补 **fact_ref 规范** 文档与校验 |
| 情报模型 | 新增 `core/intelligence/assessment/`（`models.py`、`builder.py`、`agreement.py`） | 从 facts + 特征/健康 **构建** `IntelligenceAssessment` |
| 情报存储 | `core/intelligence/storage/storage.py` + `signals_schema_pg.py`（或独立 `intelligence_schema_pg.py`） | `INSERT`/`UPSERT`/`get_by_id` |
| 信号派生 | `core/analysis/signals/actionable_from_assessment.py`（新建）+ 调整 `core/flows/exchange_listing.py` | 映射到 `ActionableSignalView`；逐步淘汰魔法数 |
| 管道编排 | `core/intelligence/ingestion/pipeline.py` | **拆阶段**：fetch → persist facts → `build_assessment` → 既有 score/push |

---

## 3. 分波交付（与 `tasks.md` 一致）

| 波次 | 内容 | 退出信号 |
|------|------|----------|
| **Wave I0** | 规格 + `data-model.md` + 域内 `dataclass`（无 DB） | pytest 编译通过；类型检查无回归 |
| **Wave I1** | PG + SQLite 表、`Storage` CRUD、迁移 | `test_storage_intelligence_assessment*.py` 绿 |
| **Wave I2** | `builder` 规则首版（上所+链各一 path）+ `source_agreement` | 集成测：mock facts → 非空 assessment |
| **Wave I3** | `ActionableSignalView` 从 assessment 映射 + `pipeline` 挂接（flag） | AC-I3.1 绿 |
| **Wave I4**（可选） | `GET /v1/signals` 或详情 **可选** `intelligence` 块；OpenAPI 小版本 bump | 001 contracts PR + `check-openapi-mirror` |

---

## 4. 风险与缓解

| 风险 | 缓解 |
|------|------|
| `pipeline.py` 改动引入回归 | Flag 默认关；每波次 **保留** 旧分支路径至 AC 全绿 |
| OpenAPI 频繁变更 | Wave I4 可选；首版仅 **内部 ID** 落库 |
| 延迟翻倍 | builder **纯本地**；LLM enrich **异步或跳过** |

---

## 5. 观测

- 日志：`assessment_id`、`fact_refs`、`subject`、`source_agreement`。  
- 指标（可选 P2）：`intelligence_assessment_build_ms`、`assessment_confidence_histogram`。

---

**plan.md 版本**：0.1
