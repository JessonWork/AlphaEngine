# FR → Task → AC 追溯表 — 001-alphaflow-platform

> **维护**：`spec.md` 增删 FR 或 task/acceptance 变更时同步本表。  
> **符号**：`—` 表示无单独 AC（由全局门禁或其它 US 间接覆盖）。  
> **架构映射**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **§10**（M-\*）、**§4**（层×链）；下表 **层/链** 便于评审时挂载正文。

## 按功能需求（FR）

| FR-ID | 摘要 | 层 / 链（ARCHITECTURE） | M-* | Task-ID | Acceptance |
|-------|------|------------------------|-----|---------|------------|
| FR-D1 | 多源采集 | ① 情报 · **A** | M-DATA | T-030, T-031 | A-2.x（读路径间接） |
| FR-D2 | Raw→Structured→Feature | ① → ② · **A** | M-DATA / M-FEAT | T-013, T-045 | — |
| FR-D3 | 幂等、可重试、可观测 | ① · **A** | M-DATA | T-001, T-013, T-090 | — |
| FR-F1 | 特征注册表 | ② 分析 · **A** | M-FEAT | T-042, T-045 | A-3.2 |
| FR-F2 | 特征值 entity+时间 | ② · **A** | M-FEAT | T-042, T-044 | A-3.2, A-3.3 |
| FR-S1 | Signal 契约（schema_version、`signal_id` ULID、`valid_to` 等） | ② · **A** | M-SIG | T-010～T-022, T-031～T-033 | A-1.x, A-2.2；`test_v1_signals_contract.py`；`verify-us1.sh` |
| FR-S2 | signal `type` 多类 | ② · **A** | M-SIG | T-030～T-032, T-050, T-070, T-071 | A-2.2, A-5.1, A-6.1 |
| FR-S3 | Rule-based/ML 版本 | ② · **A** | M-SIG | T-040, T-045, T-071 | A-6.1 |
| FR-T1 | 策略沙箱表达式 | ② · **A** | M-STR | T-040 | A-3.1 |
| FR-T2 | 策略生命周期 | ② · **A** | M-STR | T-040, T-043 | A-3.1 |
| FR-B1 | 回测指标 ROI 等 | ② · **A** / Harness | M-BT | T-041, T-043, T-044 | A-3.3 |
| FR-B2 | 版本锁定/警告 | ② · **A** / §9 | M-BT | T-041, T-042 | A-3.2, A-3.3 |
| FR-E1 | 用户 Key / 审批托管 | ③ 执行 · **C** | M-EXE | T-061, T-062 | A-4.x |
| FR-E2 | 半自动 INTENT | ④ 风控 + ③ · **C** | M-EXE | T-060, T-061 | A-4.0～A-4.4 |
| FR-A1 | Router、计费、限流 | ② · **B** Runtime Harness | M-AGT | T-003, T-010, T-020, T-050, T-051 | A-5.2 |
| FR-A2 | 禁止无来源事实 | ② · **B** | M-AGT | T-050, T-052 | A-5.1 |
| FR-U1 | Free/Pro/Institutional | 横切 | M-USR | T-014 | —（实现后接 A-x 扩展） |
| FR-C1 | 订阅与用量可观测 | 横切 | M-COMM | T-015, T-051 | — |

## 按用户故事（US）

| US-ID | Tasks | Acceptance 章节 |
|-------|-------|-----------------|
| US-1 | T-010～T-022 | §US-1 |
| US-2 | T-030～T-033 | §US-2 |
| US-3 | T-040～T-045 | §US-3 |
| US-4 | T-060～T-062 | §US-4 |
| US-5 | T-050～T-052 | §US-5 |
| US-6 | T-070～T-071 | §US-6 |

## 跨 cutting 任务

| Task-ID | 说明 |
|---------|------|
| T-001～T-003 | 基线 CI / 文档 / 契约目录 |
| T-012 | research 收口 |
| T-080～T-081 | 规格自检与 acceptance 勾选 |
| T-090 | D-01 幂等表 + 日报 + `retry_async` |

**维护**：发版或大功能合并后更新 `SPEC-SYNC.md`（T-080）。**代码路径**以 `tasks.md` 文末 **实现锚点** 表为准。

**版本**：1.6（FR-S1 补 **`valid_to` / verify-us1** 证据）
