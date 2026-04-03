# Spec Kit 规格目录

本目录按 **[GitHub Spec Kit](https://github.com/github/spec-kit)** 习惯组织 **可执行规格**，与代码仓 `/speckit.*` 工作流对齐。

**与代码仓的对应关系**（物理树、日常命令、PRD 指针）：[`docs/PROJECT-GUIDE.md`](../../docs/PROJECT-GUIDE.md) · **代码入口与拆分坐标**：[`docs/CODEMAP.md`](../../docs/CODEMAP.md)。

## 当前特性包

| ID | 目录 | 说明 |
|----|------|------|
| **001** | [001-alphaflow-platform/](001-alphaflow-platform/)（[README](001-alphaflow-platform/README.md)） | **AlphaEngine 全系统**（目录名 `alphaflow` 为历史标识）：`spec` → `plan` → `tasks` → `quickstart` / `acceptance`；术语与分层须与 **[ARCHITECTURE.md](../docs/architecture/ARCHITECTURE.md)** 一致；交叉评审见 [REVIEW-2026-04-01.md](001-alphaflow-platform/REVIEW-2026-04-01.md)、权威自检 [SPEC-SYNC.md](001-alphaflow-platform/SPEC-SYNC.md) |
| **002** | [002-information-intelligence-signal/](002-information-intelligence-signal/)（[README](002-information-intelligence-signal/README.md)） | **信息 → 情报 → 信号（I²S）**：情报域内三级抽象、`IntelligenceAssessment` 持久化与追溯；与 **001** / **[ARCHITECTURE.md](../docs/architecture/ARCHITECTURE.md)** §3 价值流兼容；交付物见该目录下 `spec` / `plan` / `data-model` / `tasks` / `testing` / `acceptance` / `traceability` |

## 标准文件

| 文件 | Speckit 阶段 |
|------|----------------|
| `spec.md` | `/speckit.specify` — 需求与用户故事 |
| `research.md` | `/speckit.plan` Phase 0 |
| `plan.md` | `/speckit.plan` — 技术方案 |
| `data-model.md` | `/speckit.plan` — 实体与约束 |
| `contracts/` | OpenAPI（`openapi-ts.yaml`）/ Python 对齐表 |
| `tasks.md` | `/speckit.tasks` — 依赖有序任务 |
| `quickstart.md` | 验证步骤 |
| `acceptance.md` | 验收矩阵 |
| `traceability.md` | FR → Task → AC 追溯（001） |
| `SPEC-SYNC.md` | 规格交叉自检清单（001，T-080） |
| `permissions-matrix.md` | PRD §5 工程摘录（001） |
| `001-*/README.md` | 特性包导读与维护约定（001 已提供） |

## 宪章

全局原则：[`.specify/memory/constitution.md`](../.specify/memory/constitution.md)

## 新增特性包

建议命名 `00N-short-name`，从 `spec.md` 起稿，再跑 plan → tasks；或使用官方 `specify init` 生成脚本（勿覆盖已有 `001`）。
