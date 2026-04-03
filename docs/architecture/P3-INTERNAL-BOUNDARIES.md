# P3 内部边界（M1 工程锚点）

> **用途**：M1 要求 **Python 重逻辑边界清晰**（[`MILESTONES.md`](../product/MILESTONES.md) · [`ITERATION-PLAN`](../product/ITERATION-PLAN.md) 盒 1）；本文列出 **主入口与责任**，不是全盘模块图。完整索引见 [`PYTHON-PACKAGE-MAP.md`](PYTHON-PACKAGE-MAP.md)。

## 情报采集与管道

| 边界 | 路径 | 职责摘要 |
|------|------|----------|
| 交易所轮询管线 | `core/intelligence/ingestion/pipeline.py` · `run_pipeline` | 公告抓取 → 规范化 → 入库；失败与 `source_health` 可观测 |
| 链上 / Geck 管线 | 同文件 · `run_chain_pipeline` | 链上 fetcher、链上评分写库 |
| 异步 ingest 重试 | `core/intelligence/runtime/ingest.py` | D-01 方向：幂等键、`ingest_runs`、退避 |
| 调度 | `core/intelligence/ingestion/scheduler.py` | 与 bot / 常驻进程绑定的触发周期 |

## HTTP 与对外契约

| 边界 | 路径 | 职责摘要 |
|------|------|----------|
| 只读 + 回测 + Agent + INTENT API | `core/api/api_server.py` | **唯一** FastAPI v1 聚合；`/health` 字段与 G-04 探活对齐 |
| 控制台（若启用） | `core/api/web_console.py` | 运维/演示 HTML，**不**替代 v1 契约 |

## 存储

| 边界 | 路径 | 职责摘要 |
|------|------|----------|
| SQLite / PG 统一访问 | `core/intelligence/storage/storage.py` | 信号、策略、回测、INTENT、ingest 幂等、管道轮次快照 |

**约定**：跨进程幂等与「是否曾成功 ingest」以 `Storage.ingest_*` 与表 `ingest_runs` 为准；新增 Worker 时 **复用或扩展同一表语义**，避免第二套幂等状态机。

## 变更纪律

- 修改 `/health` 形状时：同步 [`HEALTH-RUNBOOK.md`](../operations/HEALTH-RUNBOOK.md)、[`scripts/health_export_prom_metrics.py`](../../scripts/health_export_prom_metrics.py)、OpenAPI（若对外字段）。
- 新增「重」子系统时：在本表 **增一行** + `PYTHON-PACKAGE-MAP.md` 索引。

**版本**：1.0 · 2026-04
