# 特性包 001 — AlphaEngine 平台（工程分解包；目录名 `001-alphaflow-platform` 为历史标识）

本目录为 **[Spec Kit](https://github.com/github/spec-kit)** 规格包：需求 → 研究 → 计划 → 契约 → 任务 → 验证 → 验收，与仓库 `/speckit.*` 工作流及 `scripts/ci.sh` 门禁对齐。

## 阅读顺序

| 顺序 | 文档 | 说明 |
|------|------|------|
| 1 | [`spec.md`](spec.md) | 用户故事、FR、自检清单 |
| 2 | [`research.md`](research.md) | Plan Phase 0 决议（R-*） |
| 3 | [`plan.md`](plan.md) | 技术栈与模块 → 代码映射 |
| 4 | [`data-model.md`](data-model.md) | 实体与 PRD §5 / OpenAPI 对照 |
| 5 | [`contracts/`](contracts/) | OpenAPI 真源、`python-v1-alignment` |
| 6 | [`tasks.md`](tasks.md) | 依赖有序任务（含 `[FR-*]`）；文末 **实现锚点** 表 = 任务 ↔ 代码审计 |
| 7 | [`quickstart.md`](quickstart.md) | 手工/命令验证步骤 |
| 8 | [`testing.md`](testing.md) | pytest / CI / E2E 入口 |
| 9 | [`acceptance.md`](acceptance.md) | US 级 Given/When/Then 与证据 |
| 10 | [`traceability.md`](traceability.md) | FR → Task → AC |
| 11 | [`SPEC-SYNC.md`](SPEC-SYNC.md) | 发版前交叉自检（T-080） |

支撑：`permissions-matrix.md`（PRD §5 摘录）、`REVIEW-2026-04-01.md`（历史评审 + §9 闭包）。

## 维护约定

- **契约变更**：先改 Python `api_server` / TS 代理，再改 `contracts/openapi-ts.yaml` 与 `python-v1-alignment.md`，最后在 `quickstart` / `acceptance` 证据列补链接。
- **任务闭合**：`tasks.md` 勾选须与合并的代码、测试一致；大功能合并后更新 `SPEC-SYNC.md` 日期与勾选。
- **版本脚注**：各文件末尾 **版本号** 在语义变更时 bump；`openapi-ts.yaml` 的 `info.version` 与 `contracts/README.md` 保持一致说明。

## 上游文档

- 产品 PRD：[`docs/product/PRD-AlphaEngine.md`](../../docs/product/PRD-AlphaEngine.md)（唯一需求真源）
- 架构（**唯一正文**，spec/plan/tasks/acceptance/testing/traceability 均须与之对齐）：[`docs/architecture/ARCHITECTURE.md`](../../docs/architecture/ARCHITECTURE.md)
- 迭代执行手册（P-1～P-8、P3.5）：[`docs/architecture/PRODUCT-ITERATION.md`](../../docs/architecture/PRODUCT-ITERATION.md)
- 宪章：[`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)
