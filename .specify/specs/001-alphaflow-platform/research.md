# Phase 0 — Research（001-alphaflow-platform）

> Spec Kit：`/speckit.plan` 之前的 **研究与未定项**。结论变更须同步 `plan.md` 与 `tasks.md`。

## 1. 已决议（baseline）

| 主题 | 结论 | 依据 |
|------|------|------|
| 前后端边界 | TS 对外网关 + Python 计算 | `docs/architecture/ARCHITECTURE.md` |
| 现有采集复用 | 保留 `core/intelligence/ingestion/scrapers/`、`…/fetchers/`，扩展新源 | `PYTHON-PACKAGE-MAP.md` |
| 主库 | **PostgreSQL**：运行时与 pytest 均须 **`DATABASE_URL` / `ALPHAENGINE_TEST_DATABASE_URL`**；SQLite 仅 **`migrate_sqlite_to_postgres.py`** 读源 | `core/foundation/config.py`、`Storage`、`tests/conftest.py` |
| R-01（关闭 · 2026-04） | 原「共用 SQLite 增表」已废止；新表与既有表同在 **PG**，由 `init_db` / `init_signals_db` 建表 | 与 constitution 渐进存储不矛盾 |
| R-04（关闭） | 首版 Web：**Vite + React**（US-2 P1 无 SSR 刚需；CI 简单）；Next 留作 SSR/营销站后续 | `tasks.md` T-030 |
| R-05（关闭） | **并行**：浏览器入口仅 **TS `POST /agent/invoke`**；Python `llm/research_agent` 保持 **库内研究/批处理**，不替代对外 Agent 契约 | constitution §2 |
| R-02（关闭） | 策略 **DSL** 首版采用 **受限 JSON-Logic 子集**（`jsonlogic_sandbox` + T-040 单测）；WASM/Python 沙箱留作 R-02 后续对比项 | `core/analysis/strategies/jsonlogic_sandbox.py`（2026-04） |

## 2. 待研究项（R-）

| ID | 问题 | 候选方案 | 负责人 | 目标日期 |
|----|------|----------|--------|----------|
| R-03 | **链上数据**：自建索引 vs 商业 API vs 混合 | 成本/延迟/合规 | TBD | |

## 3. 技术栈快照（当前仓库）

- Python 3.11+，`httpx`，FastAPI（Python API），`python-telegram-bot`  
- TS：`services/api-ts`（Fastify）  
- 测试：`pytest`（Python）、`npm run build`（TS）

## 4. 参考链接

- [ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) — 唯一架构正文（四层·三链·Harness、M-*、H-1/H-2）  
- [PRD-AlphaEngine.md](../../docs/product/PRD-AlphaEngine.md)  
- [ALPHAENGINE-ENGINEERING-BACKLOG.md](../../docs/product/ALPHAENGINE-ENGINEERING-BACKLOG.md)
