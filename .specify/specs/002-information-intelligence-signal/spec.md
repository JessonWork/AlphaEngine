# Feature Spec — M-I2S「信息·情报·信号」阶梯（002）

**分支建议**：`002-information-intelligence-signal`  
**状态**：草案 → 评审  
**母 Epic**：[001 spec — AlphaEngine 平台](../001-alphaflow-platform/spec.md)  
**架构正文**：[ARCHITECTURE.md](../../../docs/architecture/ARCHITECTURE.md) §2～§3

---

## 1. 概述

在 AlphaEngine 中 **显式建模** 数据语义三阶：**信息（Information）→ 情报（Intelligence）→ 信号（Signal）**，以解决当前实现中「采集结果与算分/档位混在同一管道」导致的边界模糊问题。目标：**可追溯**（从信号回溯到情报与信息）、**可测试**（三层独立单测）、**可演进**（LLM/规则/特征均可挂到情报层而不污染信息层）。

**非目标（本包不承诺）**

- 替换 001 全部 Signal/OpenAPI 契约（仅在兼容前提下 **扩展** 可选字段）。  
- 上线新交易所源（沿用现有 M-DATA）。  
- 默认改变推送策略或实盘闸门（仍遵 **001 INV-1 / INV-2**）。

---

## 2. 用户故事

| ID | 故事 | 优先级 | 说明 |
|----|------|--------|------|
| US-I1 | 作为 **稽核/研发**，我能从一条 **持久化信号**（engine/scored/fusion）追溯到 **情报评估 id** 与 **事实 id 列表** | P0 | 支持排错与合规对话 |
| US-I2 | 作为 **后端工程师**，**入库事实** 与 **生成情报**、**派生信号** 在代码与运行时边界清晰（可单测） | P0 | 降低 `pipeline.py` 上帝对象风险 |
| US-I3 | 作为 **用户（Web/API）**，我可选看到 **情报摘要**（非主观荐股承诺），且与 **evidence** 同源 | P1 | 受 Feature Flag / 权限控制 |
| US-I4 | 作为 **SRE**，当某源 **backoff/健康失败** 时，情报层 **下调置信** 或标记 `source_degraded`，并可在日志/指标中查询 | P1 | 与 `source_health` 联动 |

---

## 3. 功能需求（FR-002-*）

### 3.1 信息层

- **FR-002-I1** 凡进入情报管道的事实，须具备稳定 **fact_ref**（如 `announcement:<id>`、`gecko_pool:<key>`），与现有 `FactEnvelope.fact_id` 或存储主键 **对齐或可映射**。  
- **FR-002-I2** 信息对象 **不得** 包含最终 `tier` / `severity` / `direction` 等 **信号专用字段**；解析置信可与局势置信 **分字段** 存放（见 `data-model.md`）。

### 3.2 情报层

- **FR-002-N1** 定义并持久化 **IntelligenceAssessment**（名称可实现为 `intelligence_assessments` 表或等价），最小字段集：`assessment_id`、`subject`、`assessment_kind`、`facts`（证据引用列表）、`confidence`、`valid_until`、`source_agreement`（枚举或编码）、`payload_json`（结构化评估子域）、`created_at`、`schema_version`。  
- **FR-002-N2** **多源一致性**：对所/链/X 等组合，情报须能表达 **aligned | partial | conflict | single_source | unknown** 之一。  
- **FR-002-N3** **供给健康**：读取 `Storage`/元数据中源健康或 backoff 状态，写入 `payload` 中 `source_health_factor` 或等价，供下游信号映射使用。

### 3.3 信号层

- **FR-002-S1** **ActionableSignalView**（及等价对外 JSON）的 `strength` / `confidence` / `urgency` / `valid_window_sec` **须可声明** 派生自 **IntelligenceAssessment + 策略配置**；禁止仅在编排内硬编码魔法数作为长期状态（允许 **过渡期** 双路径，见 `plan.md`）。  
- **FR-002-S2** 持久化 `engine_signals` / `scored_signals` / fusion 行 **宜** 带 `intelligence_assessment_id` **可空外键** 或 JSON 引用，以便 US-I1。

### 3.4 横切

- **FR-002-X1** **幂等**：同一 `subject` + `assessment_kind` + 事实集合指纹的重复运行，不爆炸式插入；采用 **upsert** 或 **版本号**（`schema_version` + `revision`）。  
- **FR-002-X2** **可观测**：结构化日志字段 `assessment_id`、`fact_refs`、`signal_id` 在同一 trace 可串联（不要求立即对接 OpenTelemetry，但 **预留** key）。

---

## 4. 非功能需求

- **NFR-002-1** SQLite（开发）与 PostgreSQL（生产） **同一语义**；迁移脚本或 ORM 初始化须对称（与现有 `Storage` 风格一致）。  
- **NFR-002-2** 首版情报构建须在 **单次管道轮次** 内完成（P95 延迟不超现有链上一轮次的 **2×**，度量以 `plan.md` 为准）；超时可降级为 `unknown` + 低置信。  
- **NFR-002-3** 文档：`ARCHITECTURE.md` 或 `PYTHON-PACKAGE-MAP.md` **附录级** 一句指向本包，避免双叙事。

---

## 5. 评审清单（规格）

- [ ] 与 **001 FR-S1** 无字段冲突；OpenAPI 变更（若有）走 **001 contracts** 流程  
- [ ] **INV-1**（Agent 不覆盖事实门控）仍成立  
- [ ] `tasks.md` 每个 FR-002-* 有任务锚点；`acceptance.md` 有 Given/When/Then  
- [ ] `traceability.md` 与 `testing.md` 已填

---

## 6. 修订记录

| 版本 | 日期 | 摘要 |
|------|------|------|
| 0.1 | 2026-04-02 | 初版 FR-002-* / US-I1～I4 |

**spec.md 版本**：0.1
