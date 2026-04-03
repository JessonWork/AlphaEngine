# AlphaEngine — Spec Kit Constitution

> **作用**：`/speckit.specify`、`plan`、`tasks`、`implement` 全过程的 **最高准则**。与产品法律文本冲突时，以 **法务裁定** 为准。

## 1. 质量与可维护性

- **可读性优先**：模块边界清晰（见 `docs/architecture/ARCHITECTURE.md` §10），避免「全能单文件」。  
- **可测试性**：核心业务逻辑须有 **自动化测试** 或可重复的 CLI/契约校验步骤；无测试的 PR 需标注原因与风险。  
- **版本与契约**：对外 API、Signal JSON 须带 `schema_version`；破坏性变更走 **显式版本** 与迁移说明。

## 2. 架构边界（不可破坏）

- **用户与会话入口**：对外优先 **TypeScript**（`services/api-ts`）；浏览器 **不长期直连** Python API Key。  
- **信号门控**：是否入库/推送/档位由 **Python 规则/引擎** 决定；**LLM/Agent 不得覆盖**事实字段（URL、时间、链上主键等）。  
- **Execution**：默认 **不托管用户资产**；执行能力须 **独立服务或明确半自动** + 风险披露（对齐 PRD §12）。  
- **存储**：事实与信号等 **运行时数据** 仅 **PostgreSQL**（`DATABASE_URL`）；**Redis** 与 **分析库（时序/OLAP/Feature Store）** 按负载分阶段引入。**pytest** 须连可写测库（`ALPHAENGINE_TEST_DATABASE_URL` / `DATABASE_URL`）。**一次性迁移脚本** `migrate_sqlite_to_postgres.py` 可读旧 SQLite **仅作源**，不作为运行主库。禁止「一篇 PR 上齐 ClickHouse + Feature Store」而无数据量与运维依据。

## 3. 安全与合规

- **密钥**：交易所/API 密钥 **加密存储或使用用户自持模式**；禁止写入仓库与日志明文。  
- **披露**：涉及回测/执行的功能须有 **非投顾、历史不代表未来** 的可见文案。  
- **依赖**：第三方数据与抓取遵守 ToS；禁止已知违规采集路径进入主分支。

## 4. 规格驱动工作流

- 需求变更：**先改 `specs/` 下对应 `spec.md` / `tasks.md` 与验收条款**，再改代码（紧急热修可事后补文档，48h 内补齐）。  
- **每个用户故事**须在 `tasks.md` 有可勾选任务，并在 `acceptance.md` 有可验证条件。

## 5. 与仓内文档关系

| 文档 | 角色 |
|------|------|
| `docs/product/PRD-AlphaEngine.md` | 产品范围与 KPI 边界（唯一 PRD） |
| `docs/architecture/*` | 分层与模块划分 |
| `specs/001-alphaflow-platform/*` | **Spec Kit 可执行规格**（本 constitution 约束） |

**修订**：架构委员会或 Tech Lead 提议，产品经理确认后更新本文件，并 bump `specs/.../plan.md` 中的「对齐 constitution 版本」脚注。
