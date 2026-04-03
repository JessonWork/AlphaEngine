# Research — 002 information-intelligence-signal（Phase 0）

**目的**：冻结术语与架构挂载点，避免「情报层」一词在不同文档中指代混淆。

---

## R-I01 — 术语（本特性包内强制）

| 中文 | 英文 | 定义 | 反例（不属于本层） |
|------|------|------|---------------------|
| 信息 | Information | 来自源的 **观测/解析结果**，带 `source`、`ingest_time`、可选 `event_time`、**证据指针**（URL、哈希、行 id）；**不承诺**「对组合的含义」 | 直接输出 `direction=long` |
| 情报 | Intelligence | 对 **subject**（标的/事件）的 **判断性评估**：多源 **一致/冲突/单源**、**可信度**、**有效至**、结构化 `assessment` 字段；**可**引用 LLM 但 **须** 可回落到规则+特征 | 未引用任何 `fact_id` 的纯叙事 |
| 信号 | Signal | **策略/产品** 可消费的 **行动摘要**：档位或分数、`valid_window`、紧迫度、与 **FR-S1** `UnifiedSignalItem` 等契约对齐 | 原始 HTML 抓取片段 |

---

## R-I02 — 与 ARCHITECTURE.md 的挂载

- **四层** 中「情报层」仍指 **采集、结构化入库、门控**（§2.2 行 33）。  
- **002 的 I²S 阶梯** 是 **情报层内部数据语义** 与 **进入分析层之前/之际** 的 **细分子阶段**：  
  - **信息** ≈ Fabric + `FactEnvelope` + 入库行级事实；  
  - **情报** ≈ **新增** 一等对象（见 `data-model.md`）；  
  - **信号** ≈ 现有 `core/analysis/signals/*` + `ActionableSignalView` + 持久化 `engine_signals` / `scored_signals` 等。  
- **不变量**：**Copilot/B 链** 不覆盖事实主键与管道门控（001 **INV-1**）；002 要求 **情报对象** 的 `evidence_refs` **可解析回信息层**。

---

## R-I03 — 开源项（计划在 `plan.md` 收口）

| ID | 问题 | 默认假设（可改） |
|----|------|-------------------|
| R-I03a | 情报是否 **单独落库** 首版？ | **是**（PG + SQLite 同构迁移），便于审计与 API |
| R-I03b | 链上 / 上所 **是否共用** 同一 `IntelligenceAssessment` schema？ | **是**；用 `assessment_kind` 区分 |
| R-I03c | LLM 简报（`llm_briefing`）归入？ | **可选 enrich**，输出须写入 `assessment.enrichment` 且失败可空 |

---

## R-I04 — 竞品/参照（非阻塞）

- 情报学 DIKW：本包只取 **I→I→S** 工程化子集，不引入完整知识图谱范围。  
- 金融：MiFID 式「最佳执行」与本包无直接等价；本包聚焦 **可证明追溯**。

**research.md 版本**：0.1
