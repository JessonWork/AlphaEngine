# FR-002 → Task → AC — 002 information-intelligence-signal

> **维护**：增删 FR-002 或任务时同步本表与 [tasks.md](tasks.md)。  
> **母表**：[001 traceability](../001-alphaflow-platform/traceability.md)

---

## 按功能需求（FR-002）

| FR-ID | 摘要 | M-* / 层 | Task-ID | Acceptance |
|-------|------|-----------|---------|------------|
| FR-002-I1 | fact_ref 稳定与映射 | M-DATA / 情报 | T-100 | AC-I2.1 |
| FR-002-I2 | 信息不含信号专用字段 | 情报 | T-100, T-101（模型审查） | INV-I1 |
| FR-002-N1 | IntelligenceAssessment 持久化 | 情报 | T-101, T-110, T-111 | AC-I1.1, AC-I2.2 |
| FR-002-N2 | source_agreement | 情报 | T-102, T-120, T-121 | AC-I3.1（若暴露） |
| FR-002-N3 | 供给健康映射 | 情报 | T-123 | AC-I4.1 |
| FR-002-S1 | ActionableSignalView 派生 | M-SIG | T-130 | AC-I3.1, AC-I2.1 |
| FR-002-S2 | 外键/引用 回填 | M-SIG | T-112, T-131 | AC-I1.1, AC-I1.2 |
| FR-002-X1 | 幂等 | 横切 | T-110, T-111 | AC-I2.2 |
| FR-002-X2 | 可观测日志 | 横切 | T-122 | testing.md §1 |
| NFR-002-3 | 文档挂载 | — | T-150 | — |

---

## 按用户故事（US）

| US-ID | Tasks | Acceptance |
|-------|-------|------------|
| US-I1 | T-110, T-111, T-112, T-131 | AC-I1.1, AC-I1.2 |
| US-I2 | T-100～T-102, T-120～T-122, T-130 | AC-I2.1, AC-I2.2, INV-I1 |
| US-I3 | T-140, T-141 | AC-I3.1, AC-I3.2 |
| US-I4 | T-123 | AC-I4.1 |

---

**维护**：002 补遗（Webhook OpenAPI、**`contracts/README`**、**`PYTHON-PACKAGE-MAP`**「契约与网关」、**`api-ts/webhook-outbound`**）见 [tasks.md](tasks.md) 实现锚点表，不要求逐行列 FR-ID。  

**traceability.md 版本**：0.2
