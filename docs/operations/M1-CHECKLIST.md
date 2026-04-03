# M1 工程验收清单（可运营与可证明）

> **定义**：[`MILESTONES.md`](../product/MILESTONES.md) **M1**；**非代码项**（G-01 签批）由 TL/PM 人工勾选。

## G-04 可观测 → 告警

- [ ] **Runbook**：[`HEALTH-RUNBOOK.md`](HEALTH-RUNBOOK.md) 团队可读（探活层级、排障表、jq 片段）。
- [ ] **指标**：已选型 **Prometheus textfile**（或其它）— 见 [`alerting/README.md`](alerting/README.md) 与 `scripts/health_export_prom_metrics.py`；`pytest tests/unit/test_health_export_prom_metrics.py tests/unit/test_m1_ci_docs_contract.py` 绿（含 `main`/`urlopen` 与告警示例对齐）。
- [ ] **规则**：已将 [`alerting/prometheus-health-alerts.example.yml`](alerting/prometheus-health-alerts.example.yml) 合并到环境内 Prom 或等价云监控（阈值可按 staging 调整）。
- [ ] **演练**：[`STAGING-DRILL-TEMPLATE.md`](STAGING-DRILL-TEMPLATE.md) 至少 **一次** pass 记录（或登记计划日期）。
- [ ] **（可选）烟测 + Prom**：双进程已起时 `VERIFY_US1_RUN_PROM_EXPORT=1 ./scripts/verify-us1.sh`；自动化分层见 [`alerting/README.md`](alerting/README.md) **测试策略**。
- [ ] **（可选）烟测 + 执行 INTENT 列表（F-05）**：`VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1 ./scripts/verify-us1.sh`（经 TS **`GET /v1/execution/intents`**；与 [`HEALTH-RUNBOOK.md`](HEALTH-RUNBOOK.md) 其它 `VERIFY_US1_*` 可叠加）。

## G-03 Harness / H-1（INTENT confirm）

- [ ] **场景库**：[`harness/assurance/scenarios/README.md`](../../harness/assurance/scenarios/README.md) 与 `examples/*.full.json` 可提交留痕。
- [ ] **策略**：预发/生产是否在 INTENT `confirm` 前强制留痕 — 见 **`SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM`**（同 README **§H-1**）；与产品 **P-8** 口径一致。

## G-02 Web 密钥 / BFF

- [ ] 生产构建不长期内联 **`VITE_*` 生产 Key**（`VITE_USE_BFF_SESSION`、[`apps/web/README`](../../apps/web/README)）。
- [ ] CI 使用 **`VITE_ENFORCE_NO_BROWSER_KEY=1`**（`scripts/ci.sh`）。

## G-01 合规与宪章

- [ ] [`CONSTITUTION-REVIEW-CHECKLIST.md`](CONSTITUTION-REVIEW-CHECKLIST.md) 表 A/B 已审（**人审**）。

## P3 边界（工程）

- [ ] 团队知悉 [`P3-INTERNAL-BOUNDARIES.md`](../architecture/P3-INTERNAL-BOUNDARIES.md) 或等价 onboarding 链接。

---

**关闭 M1（工程侧建议）**：上表 **G-04～G-02、P3** 项勾满；**G-01** 按发版节奏由职能审核。完成后可在 [`ITERATION-PLAN.md`](../product/ITERATION-PLAN.md) §5.1 更新「当前迭代」描述。

**版本**：1.3 · 2026-04（可选 F-05 烟测；`VERIFY_US1_RUN_PROM_EXPORT` + `test_verify_us1_contract`）
