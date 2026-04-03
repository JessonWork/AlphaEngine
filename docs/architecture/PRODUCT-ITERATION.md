# 按目标架构迭代产品 — 执行手册

> **用途**：团队**默认按本文排期、验收与拆任务**；战略优先级仍以 [项目规划](../product/PROJECT-PLAN.md) 与 [产品愿景](../product/PRODUCT-VISION-AND-ROADMAP.md) 为准。  
> **对外叙事**：投资人与高级候选人可先读 **§1**，再读愿景与 **[ARCHITECTURE.md](ARCHITECTURE.md)**（唯一架构正文，含 H-1/H-2）。  
> **架构**：[ARCHITECTURE.md](ARCHITECTURE.md) · Python 子路径：[PYTHON-PACKAGE-MAP.md](PYTHON-PACKAGE-MAP.md)

---

## 0. 文档体系中的位置

本文件 **后半部分（§2 起）** 是工程执行规则；**§1** 承担 **Narrative Layer（项目叙事壳）**，补齐「外人一眼能懂我们在做什么级别」的一层。

推荐阅读顺序：

```text
Narrative（为什么存在、解决什么问题）
    ↓
Vision（我们要去哪里）
    ↓
Architecture（系统怎么构建）
    ↓
Execution Manual（团队如何迭代 — 本文 §2 起）
```

| 层级 | 主要载体 |
|------|----------|
| **Requirements** | **[PRD-AlphaEngine.md](../product/PRD-AlphaEngine.md)**（唯一产品需求） |
| **Narrative** | **本文 §1**、[ARCHITECTURE.md](ARCHITECTURE.md)（能力与约束） |
| **Vision** | [PRODUCT-VISION-AND-ROADMAP.md](../product/PRODUCT-VISION-AND-ROADMAP.md)、[PROJECT-PLAN.md](../product/PROJECT-PLAN.md) |
| **Architecture** | **[ARCHITECTURE.md](ARCHITECTURE.md)**（唯一正文：价值流、拓扑、M-*、H-1） |
| **Execution** | 本文 **§2 起**（原则、波次 **P0–P6 / P3.5**、双轨、清单）；汇总排期表见 [迭代计划](../product/ITERATION-PLAN.md) |

---

## 1. 项目叙事（Project Narrative）

### 1.1 我们在解决什么问题

传统结构里 **信息 — 决策 — 执行** 往往断层：

- **信息**（链上、公告、市场与社交数据）分散，难以与决策同源；
- **决策**依赖人工或孤立量化脚本，难以与策略版本、回测口径统一；
- **执行**与策略脱节，滑点、深度与路由损耗使**名义收益**与**可实现收益**偏离。

同时，生成式 AI 多停留在 **建议层**：若不能与 **可验证、可审计、可闸门** 的工程层衔接，就无法形成 **金融级** 的闭环，反而放大误用与合规风险。

### 1.2 我们在构建什么

我们在构建 **AlphaEngine**：以 **情报（Intelligence）→ 分析（Analysis）→ 执行（Execution）→ 风控（Risk）** 四层叙事，把 **市场理解、策略生成、（在授权下的）交易执行意图与风险控制** 接到同一套 **可版本化契约** 上（**需求真源**见 [PRD-AlphaEngine.md](../product/PRD-AlphaEngine.md)）。

与「科幻全自动」的表述区分：**执行链默认不托管、不默认实盘**；**半自动 INTENT、风控闸门与合规 PRD** 是产品定义的一部分（见 [ARCHITECTURE.md](ARCHITECTURE.md) 与 Execution 设计文档），闭环是 **可控闭环**，而非模型直连交易所。

### 1.3 为什么需要这套架构

- **策略与执行长期解耦** → 回测与实盘口径漂移，收益不可归因。  
- **缺少执行与风险工程** → 滑点、费率、深度与路由无法入账。  
- **仅堆模型、不设边界** → AI 无法 **落地为可验证系统**，只能停留在分析工具。

因此我们采用 **四层 × 三链 × Harness 轴**（见 [ARCHITECTURE.md](ARCHITECTURE.md) §2～§3、§11）：Runtime **编排**，Assurance 与 **H-1 / H-2** **可证明可靠**。

### 1.4 为什么需要 Harness

在传统或纯 Demo 架构中，常见：**策略难以证明正确、模型输出难约束、回测与实盘严重偏离**。

**Harness** 是 **第三轴**（见 [ARCHITECTURE.md](ARCHITECTURE.md) §2.4～§3）：**唯一可跨层观察、记录与验证的控制中枢**。其中 **Assurance** 包括但不限于：

- **场景 / Scenario**（可复现输入）；  
- **策略与回测评估**（与线上一致特征 / 版本）；  
- **执行仿真**（滑点、费率、延迟等最小模型）；  
- **风险验证**（与风控层规则对齐的指标）；  
- **回放与对标**（Replay & Benchmark）。

**Runtime Harness**（工具编排、网关、配额）服务 Copilot；**Assurance Harness** 服务金融级 **可验证性**，并在波次上以 **P3.5** 显式占位（见 §3），避免团队默认「永远不优先」。

### 1.5 本文 §2 起的作用

自 **§2** 起的章节 **不是产品白皮书**，而是：

> **将目标架构转化为可执行的团队协作规则** — 约束迭代顺序、架构边界与工程路径。  
> 对外 **融资级长叙事 / 10 页白皮书** 可另起文档，但须与本节及 [ARCHITECTURE.md](ARCHITECTURE.md) **不自相矛盾**。

---

## 2. 迭代原则（违反则回滚讨论）

| # | 原则 |
|---|------|
| P-1 | **对外用户路径**：浏览器 / 第三方集成 **优先走 `services/api-ts`**，不长期直连 Python `alphaengine-api`（兼容别名 `signalx-api`；过渡期允许并存，需在迭代列里写明下线条件） |
| P-2 | **事实与信号**：是否入库、档位、是否进推送队列，**仅由 Python 管道 + 可版本化配置**决定；TS Agent 只能编排调用，**不得用模型输出覆盖库内事实**（URL/时间/主 Key 等） |
| P-3 | **每层单一职责**：TS 管鉴权/会话/产品策略；Python 管采集/特征/信号/回测；存储按 [ARCHITECTURE.md §6](ARCHITECTURE.md) 渐进，**不超前引入 OLAP/Feature Store** |
| P-4 | **Execution 独立**：不接托管下单；若做执行能力，**单独服务 + 单独 PRD**，不与情报主进程混布 |
| P-5 | **每迭代最多 2 个能力主轴**（与项目规划一致），其余仅维护与修 bug |
| P-6 | **架构先于拍脑袋功能**：默认对照 [ARCHITECTURE.md](ARCHITECTURE.md)（**四层**、**三链**、**Harness 轴**）；跨链/跨层或「模型代行门控/实盘」类需求**须先更新 `ARCHITECTURE.md` 并通过评审**，再写实现 |
| P-7 | **AI 权限边界**：AI / Agent **仅可**产出**策略建议、自然语言解释、以及受控结构化输出**（如回测任务、经 API 定义的意图草稿）；**不得**冒充采集管道**直接写入事实层**或篡改已入库事实；**不得**绕过 **Risk 闸门、INTENT 状态机与 Harness 门禁** 触发真实下单；受控写仅限**白名单接口**（如 `POST /v1/backtests`、合规下的 execution intents） |
| P-8 | **可成交路径与 H-1**：凡 **production-eligible** 的执行能力，**须**满足 [ARCHITECTURE.md §11.1](ARCHITECTURE.md) **H-1 / H-2**；**P3.5** 为 **H-1** 的 **最低工程集**。未完成 P3.5 且无 **书面豁免** 的，**不得**宣称「生产执行就绪」 |

---

## 3. 架构波浪与产品交付对照

以下「波次」是**推荐顺序**；日历可压缩/拉伸，但**不建议跳步**跳过 P0–P1（否则 Web/TS 与 Python 会长期双轨失控）。

| 波次 | 架构焦点 | 主要交付（可验收） | 与 [项目规划](../product/PROJECT-PLAN.md) 的叠加 |
|------|-----------|-------------------|----------------------------------|
| **P0** | TS 网关 + Python 只读 API | `api-ts`：`/health` + `GET /v1/*` 稳定代理；文档写明环境变量与部署顺序 | 覆盖 **A5** 中「对外 API」的**网关形态** |
| **P1** | Web 最小可用 + TS 鉴权 | `apps/web`：登录或 API Key 会话；所有数据请求经 TS；Python Key **不暴露给浏览器** | **A1/A2** 主路径在 Web 侧有等价动线；对齐 **B1** 雏形 |
| **P2** | TS Agent 首条闭环 | `POST /agent/invoke`：至少 **1 条**可调 Python 的 tool；限流 + 配额 | 与 **分析层 Copilot**、愿景中「工具输出 grounded」一致 |
| **P3** | Python 内部服务化（可选 gRPC） | 「重逻辑」收束为可单独扩缩的 HTTP/内部接口；契约版本化 | 为 **信号 MVP、去噪、融合** 规模化做准备 |
| **P3.5** | **Harness System（必须 · 验证轴最小集）** | **支撑 H-1**：① **Replay**；② **执行仿真**；③ **风险指标** 可导出并与 INTENT/策略 id **关联（H-2）** | **可成交前必经**（除非豁免）；见 [ARCHITECTURE.md](ARCHITECTURE.md) §3.2、§11 |
| **P4** | Feature / Strategy / Backtest（按数据量启用） | 共享特征定义；回测与线上同一套特征构建逻辑；文档记录口径 | 对齐愿景 **窗口 1 信号 MVP**；为 **Replay/对账** 提供内核 |
| **P5** | 存储升级 | **事实层 PostgreSQL 已默认**；余下按 [ARCHITECTURE.md §6](ARCHITECTURE.md) 扩 **Redis**（会话/锁等）、**时序/OLAP** | 对齐 **B3**、规模化 |
| **P6** | Execution（可选） | 仅在有合规与 PRD 时启动独立服务 | 默认 **不做**；须符合 **C 链**、**P-7**、**P-8** 与 **H-1 / H-2** |

---

## 4. 双轨兼容期（过渡期）

在 **P0～P1** 未结束之前，允许：

- Telegram Bot、`alphaengine`（及兼容别名 `signalx`）、`alphaengine-api`、`alphaengine-web` **继续运行**；
- 新功能默认规则：**若存在 Web/对外 REST，则经 `api-ts`**；仅 Bot 独用的可暂时直连 Python。

**结束双轨的判据**（建议写进发布说明）：

- Web 侧核心只读场景 **100%** 经 TS；  
- 或产品决定 **不做 Web**，则明确撤回 P1 并在架构文档标注「TS 仅 BFF 给第三方」。

---

## 5. 每迭代开工清单（复制使用）

```markdown
## 迭代周期：____ / 负责：____

### 本迭代主轴（≤2）
- [ ] 主轴 1：____（对应波次 Px 或 P3.5）
- [ ] 主轴 2：____（对应波次 Px 或 P3.5）

### 架构合规（自检）
- [ ] 未让 LLM 决定「推不推」
- [ ] 符合 P-7：无 Agent 直写事实层、无绕过 Risk/INTENT 的下单路径
- [ ] 若动 **可成交执行 / P6**：符合 **P-8** 与 [ARCHITECTURE.md §11.1](ARCHITECTURE.md) **H-1 / H-2**（或已有评审豁免）
- [ ] 未在浏览器暴露 Python API Key
- [ ] 未默认引入 Execution / 新存储层而不在 [ARCHITECTURE.md §6](ARCHITECTURE.md) 阶段内
- [ ] 跨链/跨层改动已对照 [ARCHITECTURE.md](ARCHITECTURE.md)

### 交付与验收
- [ ] 文档：README 或 services/*/README 已更新
- [ ] 部署：`BUILD_INFO` 或 tag 可核对
- [ ] 测试：Python `uv run pytest`；TS `npm run build`（若改 api-ts）
```

---

## 6. 季度复盘（建议 30 分钟）

1. 对照 [项目规划 §5 检查清单](../product/PROJECT-PLAN.md) 与 **P0–P2** 完成度。  
2. 评估 **P3.5（Harness 最小集）** 与 **H-1** 差距 — 凡计划 **可成交路径**，P3.5 为 **硬性前置**（无豁免不得宣称就绪）。  
3. 决定是否进入 **P3 服务化** 或继续加厚 **P1 Web**。  
4. 更新 [ARCHITECTURE.md](ARCHITECTURE.md) **§5.2** 物理映射（若目录或进程有变）。

---

## 7. 相关入口

| 资源 | 路径 |
|------|------|
| TS 网关 | [services/api-ts/README.md](../../services/api-ts/README.md) |
| Web 占位 | [apps/web/README.md](../../apps/web/README.md) |
| Python 包布局 | [PYTHON-PACKAGE-MAP.md](PYTHON-PACKAGE-MAP.md) |

**版本**：1.4 · 架构 **合并为 [ARCHITECTURE.md](ARCHITECTURE.md)**；**P-8 / H-1**；**P3.5** 可成交前 **必须**
