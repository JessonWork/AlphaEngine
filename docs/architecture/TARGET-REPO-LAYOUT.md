# 目标 Monorepo 目录（参考树 · 演进 North Star）

> **性质**：**物理布局目标态**，与 [ARCHITECTURE.md](ARCHITECTURE.md) 的 **四层 × 三链 × Harness** 叙事 **一致**，仅将「放哪个文件夹」说清。  
> **现状**（2026-04）：本仓 **`core/`**、**`harness/`**、**`apps/`**、**`services/`** 已与参考树对齐；下表 **「当前落点」** 反映该快照。后续迁入仍须走 [PRODUCT-ITERATION.md](PRODUCT-ITERATION.md) / [ITERATION-PLAN.md](../product/ITERATION-PLAN.md)，并同步本文与 `PYTHON-PACKAGE-MAP.md`。

---

## 1. 参考目录树（AlphaEngine 单仓根；示例根目录名 `alphaengine/`）

```text
alphaengine/
├── apps/                          # 用户入口（UI / Bot / Client）
│   ├── web/                       # Web（示例：Next.js；技术栈以实现为准）
│   ├── telegram-bot/
│   └── cli/
│
├── services/                      # 对外服务层（边界层）
│   ├── api-ts/                    # BFF / Gateway（鉴权、限流、Agent 入口）
│   ├── agent-runtime/             # Runtime Harness（可拆）
│   └── execution-gateway/          # 执行链网关（未来）
│
├── core/                          # 核心域（严格按四层 × 三链）
│   ├── intelligence/              # ① 情报层（事实链主入口）
│   │   ├── ingestion/             # scrapers / fetchers
│   │   ├── normalization/       # schema 标准化
│   │   ├── storage/             # DB 写入（唯一写事实入口）
│   │   └── delivery/            # 推送（受控）
│   │
│   ├── analysis/                  # ② 分析层（认知链主域）
│   │   ├── features/
│   │   ├── signals/
│   │   ├── strategies/
│   │   ├── backtest/
│   │   └── evaluation/
│   │
│   ├── risk/                      # ④ 风控层（横切）
│   │   ├── rules/
│   │   ├── limits/
│   │   ├── intent/                # INTENT 状态机（关键）
│   │   └── validators/
│   │
│   └── execution/                 # ③ 执行层（执行链）
│       ├── router/
│       ├── order_manager/
│       ├── connectors/
│       └── settlement/
│
├── harness/                       # 独立验证层（第三轴落地）
│   ├── runtime/                   # Runtime Harness（Agent 编排）
│   │   ├── agent/
│   │   ├── tools/
│   │   ├── planner/
│   │   └── executor/
│   └── assurance/                 # Assurance Harness
│       ├── scenario/
│       ├── simulation/
│       ├── replay/
│       ├── benchmark/
│       └── metrics/
│
├── contracts/                     # 契约层（版本化核心）
│   ├── schemas/
│   ├── features/
│   ├── strategies/
│   └── intents/
│
├── data/                            # 物理存储
│   ├── db/
│   ├── cache/
│   └── lake/
│
├── infra/
│   ├── docker/
│   ├── k8s/
│   └── env/
│
├── docs/
│   ├── architecture/
│   ├── product/
│   └── specs/
│
└── tests/
    ├── unit/
    ├── integration/
    └── harness/
```

---

## 2. 参考树 × 当前仓库映射（做了什么 · 差什么）

| 参考路径 | 当前落点（AlphaEngine 仓） | 差距 / 备注 |
|----------|-----------------------------|-------------|
| `apps/web/` | `apps/web/`（Vite + React） | 边界 **只接 TS** |
| `apps/telegram-bot/` | 目录占位；实现：`core/intelligence/delivery/bot.py`，进程入口 `core/cli.py` / `apps/cli` | 独立 Bot 包可后续拆分 |
| `apps/cli/` | `apps/cli/`（`python -m apps.cli`）+ `pyproject` `alphaengine` | 已对齐 |
| `services/api-ts/` | `services/api-ts/`（包名 `@alphaengine/api-gateway`） | 已对齐 |
| `services/agent-runtime/` | 占位 `package.json`；逻辑在 TS + Python `POST /agent/invoke`、`harness/runtime/agent/` | 独立进程 P3+ |
| `services/execution-gateway/` | 占位 | P6 |
| `core/intelligence/ingestion/` | `core/intelligence/ingestion/`（scrapers、fetchers、pipeline、scheduler、ingest） | 已对齐 |
| `core/intelligence/normalization/` | `core/intelligence/normalization/`（models、parser） | 已对齐 |
| `core/intelligence/storage/` | `core/intelligence/storage/` | 已对齐 |
| `core/intelligence/delivery/` | `core/intelligence/delivery/` | 已对齐 |
| `core/analysis/features/` | `core/analysis/features/` | 已对齐 |
| `core/analysis/signals/` | `core/analysis/signals/` | 已对齐 |
| `core/analysis/strategies/` | `core/analysis/strategies/` | 已对齐 |
| `core/analysis/backtest/` | `core/analysis/backtest/` | 已对齐 |
| `core/analysis/evaluation/` | `core/analysis/evaluation/`（占位） | 与 Assurance metrics 深对齐：Backlog |
| `core/risk/` | `core/risk/`（intent、rules、validators、limits） | 已对齐 |
| `core/execution/` | `core/execution/`（connectors 等） | router / 订单 / 结算：远期 |
| `harness/runtime/` | `harness/runtime/agent/` + tools/planner/executor 占位 | 已对齐 |
| `harness/assurance/` | `harness/assurance/*` 占位包 | P3.5 填充能力 |
| `contracts/` | 仓库根 `contracts/`（`schemas/openapi-ts.yaml` 等） | 与 `.specify/.../contracts` 变更需手动同步 |
| `data/db/` | `data/db/` + 运行时默认 `./data/alphaengine.db` | 见 ARCHITECTURE §6 |
| `infra/` | `infra/docker`、`infra/k8s`、`infra/env`（含示例 JSON） | 已对齐 |
| `docs/` | `docs/` + `docs/specs/` 占位 | 深度规格仍以 `.specify/specs/` 为主时可双链 |
| `tests/harness/` | `tests/harness/` 占位；单测在 `tests/unit/` | H-1/H-2 用例迁入此处 |

---

## 3. 迁移原则（避免一次大爆炸）

1. **叙事单一**：目录可以动，**不得**引入与 [ARCHITECTURE.md](ARCHITECTURE.md) 冲突的第二套故事。  
2. **先映射后搬家**：每一大挪仓对应「波次」项（见 [ITERATION-PLAN.md](../product/ITERATION-PLAN.md)），并同步本表「当前落点」。  
3. **`core/risk` 与 `harness/assurance` 优先序**：在宣称 **可成交 / production-eligible** 前，参考树中的 **risk/intent** 与 **assurance/*** 须在工程上可指认（不必一次填满子目录）。  
4. **Python 包名**：顶层包为 **`core`** / **`harness`** / **`apps`**（发行名 **`alphaengine`**）；导入 `core.*`，勿使用已移除的 `signalx` 包根。  

---

## 4. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| 1.0 | 2026-04-02 | 采纳外部参考树，与当时代码树 **intelligence / analysis** 重组方向对齐（现落地为 `core/intelligence`、`core/analysis`） |
| 1.1 | 2026-04-02 | 仓库更名为 AlphaEngine；物理目录 `core/`/`harness/` 落地；映射表更新为当前落点 |
