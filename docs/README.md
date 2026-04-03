# AlphaEngine 文档导航

**对外/新人**：先读 **[architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md)**（唯一架构叙事）→ 愿景与排期 — 叙事补充见 [architecture/PRODUCT-ITERATION.md](architecture/PRODUCT-ITERATION.md) §0～§1。

## Spec Kit（Speckit）— 全系统规格

| 资源 | 说明 |
|------|------|
| [specs/README.md](../specs/README.md) | 特性包目录与标准文件说明 |
| [specs/001-alphaflow-platform/](../specs/001-alphaflow-platform/) | **AlphaEngine · Spec 001**（目录名 `alphaflow` 为历史标识）：`spec` / `plan` / `tasks` / `testing` / `acceptance` |
| [.specify/memory/constitution.md](../.specify/memory/constitution.md) | 项目宪章（spec/plan/tasks 约束） |

## `product/` — 产品与规划

| 文档 | 说明 |
|------|------|
| **[PRD-AlphaEngine.md](product/PRD-AlphaEngine.md)** | **唯一现行产品需求（PRD）** |
| [PROJECT-PLAN.md](product/PROJECT-PLAN.md) | **执行规划**：闭环、阶段 A–C、验收与发布纪律 |
| [ITERATION-PLAN.md](product/ITERATION-PLAN.md) | **项目迭代计划**：波次 P0–P6 / P3.5 × M-*、退出标准、与阶段 A–C 叠加 |
| [MILESTONES.md](product/MILESTONES.md) | **里程碑计划**：M0–M4 与波次/PRD §3～§4/G-xx 的映射与退出标准 |
| [PRODUCT-VISION-AND-ROADMAP.md](product/PRODUCT-VISION-AND-ROADMAP.md) | 愿景、双目标、能力支柱 P1–P6、长期窗口、SKU |
| [PRD-AlphaEngine-Phase1.md](product/PRD-AlphaEngine-Phase1.md) | 已归档指针（旧 Phase1 稿 → git 历史） |
| [PRD-AlphaFlow-AI.md](product/PRD-AlphaFlow-AI.md) | 已归档指针（旧 AlphaFlow 稿 → git 历史） |
| [ALPHAFLOW-ALPHAENGINE-GAP-ANALYSIS.md](product/ALPHAFLOW-ALPHAENGINE-GAP-ANALYSIS.md) | 已归档指针 |
| [ALPHAENGINE-ENGINEERING-BACKLOG.md](product/ALPHAENGINE-ENGINEERING-BACKLOG.md) | **工程拆解**：模块、API、表、首周启动包（从属 PRD-AlphaEngine） |
| [WEB-BOT-DUAL-ENTRY.md](product/WEB-BOT-DUAL-ENTRY.md) | Web × Bot 双入口、**BFF（G-02）** 与上线自查 |

## `architecture/` — 架构（单一正文）

| 文档 | 说明 |
|------|------|
| **[ARCHITECTURE.md](architecture/ARCHITECTURE.md)** | **唯一架构叙事**：四层×三链×Harness、价值流与闭环、拓扑、M-*、**H-1/H-2**、存储与落地阶段 |
| [PRODUCT-ITERATION.md](architecture/PRODUCT-ITERATION.md) | **执行手册**：对外叙事壳；P-1～P-8、波次 P0～P6 / P3.5、双轨、清单 |
| [PYTHON-PACKAGE-MAP.md](architecture/PYTHON-PACKAGE-MAP.md) | **`core`** / **`harness`** / **`apps`** 子路径索引（导入 `core.*`） |
| [P3-INTERNAL-BOUNDARIES.md](architecture/P3-INTERNAL-BOUNDARIES.md) | **M1/P3**：采集、ingest、API、存储主入口边界 |
| [FEATURE-MANIFEST-BACKTEST-PATH.md](architecture/FEATURE-MANIFEST-BACKTEST-PATH.md) | **M2/P4**：特征 manifest → 回测路径（测试锚点 + `verify-us1` 可选 F-04） |
| [TARGET-REPO-LAYOUT.md](architecture/TARGET-REPO-LAYOUT.md) | **目标 Monorepo 目录树**（apps / services / core / harness / contracts）与当前仓映射 |
| [EXECUTION-LAYER-DESIGN.md](architecture/EXECUTION-LAYER-DESIGN.md) | 执行层接口与 INTENT 草案 |

## `operations/` — 运维与演练

| 文档 | 说明 |
|------|------|
| [M1-CHECKLIST.md](operations/M1-CHECKLIST.md) | **M1** 工程验收清单（G-01～G-04、P3） |
| [HEALTH-RUNBOOK.md](operations/HEALTH-RUNBOOK.md) | `/health` 探活、排障、告警思路（G-04） |
| [alerting/README.md](operations/alerting/README.md) | Prometheus textfile 导出 + 规则索引（G-04） |
| [STAGING-DRILL-TEMPLATE.md](operations/STAGING-DRILL-TEMPLATE.md) | Staging 演练步骤 + 记录表（G-04） |
| [CONSTITUTION-REVIEW-CHECKLIST.md](operations/CONSTITUTION-REVIEW-CHECKLIST.md) | 宪章/合规终审勾选（G-01） |
| [infra/postgres/README.md](../infra/postgres/README.md) | 本地 Postgres；**[`scripts/ci-with-local-postgres.sh`](../scripts/ci-with-local-postgres.sh)** 一键全量回归含 PG |

## `reference/` — 事实与集成参考

| 文档 | 说明 |
|------|------|
| [ANNOUNCEMENT-SCHEMA.md](reference/ANNOUNCEMENT-SCHEMA.md) | 统一公告 / 事件字段说明 |
| [EXCHANGE-SOURCES.md](reference/EXCHANGE-SOURCES.md) | 各交易所数据源与抓取方式 |
| [APIFY-ALTERNATIVES.md](reference/APIFY-ALTERNATIVES.md) | X / Apify 相关替代与配置备忘 |

## `plans/` — 设计与实现备忘

按文件名日期与主题浏览；与 [产品愿景](product/PRODUCT-VISION-AND-ROADMAP.md) 附录索引一致。

重点示例：

- [Phase 1 设计](plans/2025-03-19-alphaengine-phase1-design.md)
- [Phase 2 链上+X 设计](plans/2025-03-19-alphaengine-phase2-chain-x-signal-design.md)
- [Signal Engine 设计](plans/2026-03-20-alphaengine-signal-engine-design.md)

---

返回 [项目 README](../README.md)（安装、环境变量、部署）。
