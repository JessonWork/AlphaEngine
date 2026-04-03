# Data Model — 002 information-intelligence-signal

**对齐**：[spec.md](spec.md) FR-002-*；现有表见 `core/intelligence/storage/signals_schema_pg.py` 与 `storage.py`。

---

## 1. 概念关系（ER 语义）

```mermaid
flowchart LR
  subgraph info["信息 Information"]
    F[FactEnvelope / 入库行]
  end
  subgraph intel["情报 Intelligence"]
    A[IntelligenceAssessment]
  end
  subgraph sig["信号 Signal"]
    E[engine_signals]
    C[scored_signals / fusion]
    V[ActionableSignalView]
  end
  F -->|evidence_refs| A
  A -->|maps_to| V
  A -.->|optional FK| E
  A -.->|optional FK| C
```

---

## 2. 信息层（规范化引用）

| 字段 | 类型 | 说明 |
|------|------|------|
| `fact_ref` | `str` | 稳定字符串，如 `announcement:123`、`chain_pool:<token>:<chain>` |
| `fact_type` | `str` | `exchange_announcement` / `gecko_new_pool` / … |
| `source` | `str` | 与 `FactEnvelope.source` 或抓取器名对齐 |
| `ingest_time` | `datetime` | UTC |
| `event_time` | `datetime \| null` | 业务时间 |
| `parse_confidence` | `float` | **解析**置信 0～1；**非**局势置信 |
| `payload_ref` | `str \| null` | 库内 row id 或 URL |

---

## 3. IntelligenceAssessment（逻辑模型）

| 字段 | 类型 | 约束 |
|------|------|------|
| `assessment_id` | `BIGSERIAL` / `INTEGER` | PK |
| `public_assessment_id` | `TEXT` | 可选 ULID，对外对齐习惯 |
| `subject_type` | `TEXT` | `listing` \| `chain_pool` \| `fused_symbol` 等 |
| `subject_key` | `TEXT` | 如 `SYMBOL` 或 `token:chain` |
| `assessment_kind` | `TEXT` | `exchange_listing` \| `chain_scan` \| … |
| `source_agreement` | `TEXT` | `aligned` \| `partial` \| `conflict` \| `single_source` \| `unknown` |
| `confidence` | `REAL` | 0～1，**局势/综合** |
| `valid_until` | `TIMESTAMPTZ` / `TEXT` ISO | 认知衰退时间 |
| `fact_refs_json` | `TEXT` | JSON 数组 of `fact_ref` |
| `payload_json` | `TEXT` | 结构化子评估（列表可信度、健康因子、LLM enrich 等） |
| `schema_version` | `INTEGER` | 从 1 起 |
| `created_at` | `TIMESTAMP` | 默认 now |

**索引建议**：`(subject_type, subject_key, created_at DESC)`；可选唯一 **业务幂等键** `(subject_key, assessment_kind, fact_fingerprint)` 需实现侧哈希（见 FR-002-X1）。

---

## 4. 信号表扩展（可选列）

| 表 | 列 | 类型 | 说明 |
|----|-----|------|------|
| `engine_signals` | `intelligence_assessment_id` | `BIGINT NULL` | FK → `intelligence_assessments.id` |
| `scored_signals` | `intelligence_assessment_id` | `BIGINT NULL` | 同上 |
| `chain_signals` | `intelligence_assessment_id` | `BIGINT NULL` | 若链上独立追溯需要 |

**首期** 可仅 `engine_signals` + `scored_signals`，与实现波次对齐 `tasks.md`。

---

## 5. ActionableSignalView 映射（逻辑）

| 视图字段 | 建议派生 |
|----------|-----------|
| `strength` | `f(confidence, engine_score or tier)` |
| `confidence` | `assessment.confidence` × 策略权重 |
| `urgency` | `f(source_agreement, recency, tier)` |
| `valid_window_sec` | `min(policy_cap, valid_until - now)` |
| `drivers` | `payload.sub_reasons[]` |
| `evidence` | `fact_refs` + 关键 `payload` 摘录 |

---

## 6. 与 OpenAPI / UnifiedSignalItem

- **001** 为 `UnifiedSignalItem` 真源；002 **可选** 增加 `intelligence_assessment_id` 或嵌套 `intelligence_summary`（**不得**破坏必填字段）。  
- 变更须 bump `openapi-ts.yaml` patch 版本并跑 `./scripts/check-openapi-mirror.sh`。

---

**data-model.md 版本**：0.1
