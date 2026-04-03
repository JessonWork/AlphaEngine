# AlphaEngine — 项目梳理与导航

> **用途**：在 monorepo 里快速建立**同一套心智模型**（产品 → 架构 → 目录 → 命令 → 规格），避免「文档散、入口多、001/002 叠在一起」造成的混乱。  
> **读完耗时**：约 10～15 分钟；日常只需记本文 **§2 三张表** + **§4 命令矩阵**。

---

## 1. 这是什么项目？

**AlphaEngine** 是面向加密市场的 **可溯源情报 + 统一信号** 软件，并把 **Web / 只读 HTTP API / 平台 Agent /（可选）执行与风控闸门** 串成一条价值链。  
Telegram 与出站 Webhook 是 **投递渠道之一**，不是唯一产品形态。

权威产品叙述：**[PRD-AlphaEngine.md](product/PRD-AlphaEngine.md)**（唯一现行 PRD）。  
权威架构叙事：**[architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md)**（四层 · 三链 · Harness；**勿**再并行第二套架构故事）。

---

## 2. 三张「地图」（日常只认这些）

| 你想解决 | 打开 |
|----------|------|
| **产品做什么、不做什么** | [PRD-AlphaEngine.md](product/PRD-AlphaEngine.md) |
| **分层、价值流、谁主责哪条链** | [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md)（**先读 §1.1 极简视图** 再展开 §2） |
| **Python / harness / 契约 / TS 子路径落在哪里** | [architecture/PYTHON-PACKAGE-MAP.md](architecture/PYTHON-PACKAGE-MAP.md) + 根目录 [contracts/README.md](../contracts/README.md) |
| **改代码该进哪个文件、哪里该拆** | [CODEMAP.md](CODEMAP.md)（**`harness.verification` / `harness.runtime`**、入口表、大文件优先级） |

---

## 3. 仓库物理结构（monorepo）

| 路径 | 角色 |
|------|------|
| **`core/`** | 主域：**情报**（采集、入库、投递）、**分析**（信号/策略/回测）、**API**（FastAPI）、**执行/风控** 等与架构映射见 PACKAGE-MAP |
| **`harness/`** | Runtime / Agent 编排、与 Assurance 相关能力（与 ARCHITECTURE §2.4 一致） |
| **`apps/`** | 可安装入口包装（如 CLI）；**`apps/web/`** 为 Vite/React 前端 |
| **`services/api-ts/`** | TypeScript **网关/BFF**：转发 Python `alphaengine-api`；出站 Webhook 的 **TS 类型**见包内 `webhook-outbound` |
| **`contracts/`** | HTTP/OpenAPI 等与实现对齐的契约副本、双份镜像说明（TS YAML 与 `.specify` 镜像须一致） |
| **`.specify/specs/`** | **Spec Kit** 特性包：`001` 平台总规格、`002` I²S 增量等（见 [.specify/specs/README.md](../.specify/specs/README.md)） |
| **`infra/`** | 本地/CI 同类 **PostgreSQL**（如 `infra/postgres/docker-compose.yml`） |
| **`scripts/`** | `ci.sh`、`quick-verify.sh`、`pytest*.sh`、`check-openapi-mirror.sh` 等 |

**测试**：`tests/unit`、`tests/integration`（`@postgres` 集成测须 `ALPHAENGINE_TEST_DATABASE_URL`）；勿依赖系统全局 `pytest`，用 **`uv run python -m pytest`** 或 **`scripts/pytest.sh`**（见根 `README.md`）。

---

## 4. 日常命令矩阵（减少「该跑哪个」的混乱）

| 目的 | 命令 |
|------|------|
| **提交前轻量门禁**（OpenAPI 镜像 + Python 单元 + `api-ts` **`npm test`** + Web 烟测；**不**跑 `api-ts` `tsc` 全量） | `bash scripts/quick-verify.sh` |
| **与 CI 接近的全量**（pytest + `api-ts` build/test + Web build + Playwright） | `bash scripts/ci.sh` |
| **本机起 PG 再全量 CI** | `bash scripts/ci-with-local-postgres.sh` |
| **仅 PostgreSQL 集成测**（与 GitHub `postgres-integration` job 同参） | 设置 `ALPHAENGINE_TEST_DATABASE_URL` 后 **`bash scripts/pytest-integration-postgres.sh`** |
| **OpenAPI 双份镜像** | `bash scripts/check-openapi-mirror.sh` |

---

## 5. 规格分层：PRD · 001 · 002（避免两套需求打架）

| 层级 | 内容 | 位置 |
|------|------|------|
| **PRD** | 产品范围、US、§5 契约族（工程对照 OpenAPI） | [PRD-AlphaEngine.md](product/PRD-AlphaEngine.md) |
| **001** | **AlphaEngine 全平台** spec / plan / tasks / acceptance；与 SPEC-SYNC、契约流程 | [.specify/specs/001-alphaflow-platform/](../.specify/specs/001-alphaflow-platform/) |
| **002** | **信息 → 情报 → 信号（I²S）**：`IntelligenceAssessment`、追溯字段、API/Webhook 摘要等；**增量**挂在 001 上 | [.specify/specs/002-information-intelligence-signal/](../.specify/specs/002-information-intelligence-signal/) |

**记一句**：先 **001 底盘**，**002** 只在情报域补「评估与可追溯」；讨论功能优先对齐 **ARCHITECTURE** 与 **001**，再看 002 是否触碰。

---

## 6. 命名与兼容（signalx / SIGNALX_*）

- **发行名与主入口**：**`alphaengine`**（`pyproject.toml`）；控制台 **`alphaengine`** / **`alphaengine-api`** / **`alphaengine-web`**。
- **`signalx` / `SIGNALX_*`**：历史兼容别名（环境变量、旧文档、脚本参数）；**新文档与对外沟通优先写 `alphaengine`**，避免两套名字散的全文都是。

---

## 7. 推荐阅读顺序

| 角色 | 顺序 |
|------|------|
| **新人 / 接手全盘** | 根 `README.md`（环境）→ 本文 → **`ARCHITECTURE.md` §1.1**（极简三条线）→ **[CODEMAP.md](CODEMAP.md)** → `ARCHITECTURE.md` §2～§3 → `PYTHON-PACKAGE-MAP.md` 情报/分析两节 → `contracts/README.md` |
| **做 002 / 情报追溯** | `002` 包内 `README.md` → `data-model.md` → `testing.md`；代码从 `core/intelligence/assessment/`、`core/intelligence/storage/` 下钻 |
| **改契约或 TS/Python 对齐** | `contracts/README.md` → `check-openapi-mirror.sh`；`.specify` 侧契约变更流程见 001 包说明 |
| **发版 / 合规** | `.specify/specs/001-alphaflow-platform/SPEC-SYNC.md`（含人工复查项）→ `docs/operations/` 下清单与 Runbook |

---

## 8. 维持整洁的约定（可做团队守则）

1. **架构**：新概念必须能指到 **`ARCHITECTURE.md` 某一节**；禁止口头第二套分层。  
2. **契约**：动 OpenAPI 须跑 **`check-openapi-mirror.sh`**，并更新 `contracts/` 与 `.specify` 镜像策略（见 `contracts/README.md`）。  
3. **入口**：业务开发默认 **`quick-verify.sh`**；合并前至少一次 **`ci.sh`** 或 CI 绿。  
4. **规格**：新特性新开 `00N-*` 包；**001** 与 **002** 职责不混写进同一 README 长篇。

---

## 9. 相关索引

| 文档 | 说明 |
|------|------|
| [CODEMAP.md](CODEMAP.md) | **代码**入口、易混模块、大体量文件拆分建议 |
| [docs/specs/README.md](specs/README.md) | 规格目录入口（链到 `.specify/specs`） |
| [architecture/PRODUCT-ITERATION.md](architecture/PRODUCT-ITERATION.md) | 迭代波次与自检 |
| [product/WEB-BOT-DUAL-ENTRY.md](product/WEB-BOT-DUAL-ENTRY.md) | Web / Bot 双入口与密钥策略 |
| [.specify/specs/001-alphaflow-platform/SPEC-SYNC.md](../.specify/specs/001-alphaflow-platform/SPEC-SYNC.md) | 规格交叉自检（含 002 子规格行） |

---

**文档版本**：1.2 · 维护：与根 `README.md`、 `ARCHITECTURE.md` 顶栏、**CODEMAP**、**§1.1 极简视图** 互链；重大目录或命令变更时请同步本节。
