# AlphaEngine — 里程碑计划

> **用途**：把开发节奏拆成 **少数可宣布的里程碑（M-）**，每一里程碑有 **退出标准**与 **验收证据**；与架构 **波次 P0–P6 / P3.5**（[`PRODUCT-ITERATION.md`](../architecture/PRODUCT-ITERATION.md) §3）、商业阶段 A–B–C（[`PROJECT-PLAN.md`](PROJECT-PLAN.md)）及 PRD（[`PRD-AlphaEngine.md`](PRD-AlphaEngine.md) §3～§4）**对齐但不混写**。  
> **细则排期**：时间盒与「盒 1～4」仍见 [`ITERATION-PLAN.md`](ITERATION-PLAN.md)；工程任务见 [`ALPHAENGINE-ENGINEERING-BACKLOG.md`](ALPHAENGINE-ENGINEERING-BACKLOG.md)。

---

## 1. 术语

| 概念 | 含义 |
|------|------|
| **里程碑（本文 M0…）** | **发布或阶段关口**：可对内/外说明「到某条线可用的程度」；粗粒度、少数量。 |
| **波次 P*** | **架构演进顺序**：多里程碑可能仍处在同一波次（例如加厚 P3.5）。 |
| **时间盒（盒 n）** | **迭代执行单位**：见 `ITERATION-PLAN.md` §5；每迭代 **≤2 条主轴**（`PRODUCT-ITERATION` **P-5**）。 |

---

## 2. 里程碑总览

| ID | 名称 | 目标一句话 | 主要对齐 |
|----|------|------------|----------|
| **M0** | **情报与分析基线** | 只读数据经 TS、Web 机会流、策略/回测门面、Agent 工具、INTENT/纸面执行审计 **可测可发** | PRD **§3**；Spec 001 **tasks 全勾选**；**P0～P2** + US-3～US-6 |
| **M1** | **可运营与可证明（持续）** | 健康与管道可观测、Harness/P3.5 加深、Web 密钥与 BFF 策略收口、合规清单可追溯 | **G-01～G-04**；**P3** 边界 + **P3.5** 加深 |
| **M2** | **数据与特征纵深** | 采集幂等与血缘文档化；**线上一套特征构建路径** 与回测锁版本一致 | **P4**；Backlog **D-01/S-03/B-03** 等 |
| **M3** | **规模化数据面（按需）** | PG/Redis/只读副本等按负载落地；**不超前** OLAP | **P5**；`ARCHITECTURE.md` §6 |
| **M4** | **可成交执行（可选 · 独立立项）** | 仅合规与 PRD 执行章节就绪后；**H-1/H-2** 与 `live_trading_allowed()` **双控** | **P6**；INV-2/3、**P-8** |

**PRD §4（全链 TX、生产多内核回测、真交易所默认路径、ClickHouse…）不纳入上表默认范围**；若产品升级为「里程碑内承诺」，须 **单独立项** 并回写 `PRD-AlphaEngine.md` §3/§4，避免口头扩大范围。

---

## 3. 各里程碑退出标准（Definition of Done）

### M0 — 情报与分析基线（**当前默认已达成**）

- `./scripts/ci.sh` 绿（OpenAPI 双份、`pytest`、`api-ts`、`apps/web` 含 E2E）。
- `./scripts/verify-us1.sh` 可演示经 TS 的 health、signals、harness、agent。
- **验收**：[`acceptance.md`](../../.specify/specs/001-alphaflow-platform/acceptance.md) **INV-1～4** 与 US-1～6 表内条件；以测试与脚本为证据。

### M1 — 可运营与可证明（**进行中 / 持续迭代**）

- **工程清单（勾选即进度）**：[`docs/operations/M1-CHECKLIST.md`](../operations/M1-CHECKLIST.md)。
- **运维**：`HEALTH-RUNBOOK.md` + **Prometheus 指标/规则**（`docs/operations/alerting/`、`scripts/health_export_prom_metrics.py`）；staging 演练 **G-04**。
- **Harness**：INTENT 与留痕、场景库、**H-1** 策略见 [`harness/assurance/scenarios/README.md`](../../harness/assurance/scenarios/README.md)（**G-03**）。
- **P3 边界**：[`docs/architecture/P3-INTERNAL-BOUNDARIES.md`](../architecture/P3-INTERNAL-BOUNDARIES.md)。
- **安全与发布**：Web 与 BFF（**G-02**）；宪章签批 **G-01**。
- **退出口径**：TL + PM 确认 **M1-CHECKLIST** 中 G-04～G-02、P3 已闭合；G-01 按发版职能审核。

### M2 — 数据与特征纵深

- **特征**：注册表与 `feature_manifest_hash` 与线上一致；至少一条 **Release note 级**「同版本特征 → 回测」叙述路径（见 `ITERATION-PLAN` 盒 2）。
- **信号**：对外 `UnifiedSignalItem` 与 PRD §5、OpenAPI **无未解决漂移**。
- **采集**：ingest 幂等/可观测与 Backlog **D-01** 方向一致（以代码与监控为准）。

### M3 — 规模化数据面

- 多实例/API 压力下，会话、限流、锁、只读副本等 **按架构 §6 择项落地**；Schema 变更带迁移说明。
- **不将** ClickHouse/全量 Feature Store 作为 M3 默认必达项（属 PRD §4 类扩展）。

### M4 — 可成交执行（可选）

- **前置**：PRD 执行与披露、法务、运维 policy；**P-8** 满足或书面豁免登记。
- **实现边界**：独立服务与密钥模型（见 `EXECUTION-LAYER-DESIGN.md`）；**默认不托管**。

---

## 4. 映射速查

```text
里程碑        波次（主要）     PRD        迭代计划
─────────────────────────────────────────────────────
M0            P0～P2 + Spec   §3 现行    ITERATION §5.1 已具备行
M1            P3、P3.5+      §3 + 运维   ITERATION §5 盒1～3、§6 G-xx
M2            P4             §3 加深     ITERATION 盒2
M3            P5             §3 基础设施  ITERATION 盒4（P5 部分）
M4            P6             §3 扩展须   独立 PR + 合规
              （合规后）      改写 PRD
```

---

## 5. 维护

| 动作 | 建议 |
|------|------|
| 每季或每大版本 | 在表 2 中更新「当前主攻关」里程碑（通常 **M1→M2**）；日期写入提交说明或 `ITERATION-PLAN` §5.1。 |
| 若增加 M5+ | 须说明与 `PRODUCT-VISION-AND-ROADMAP` 哪条支柱对应，避免与 §4「非目标」静默冲突。 |

**版本**：1.1 · 2026-04-02（M1：清单 + Prometheus 导出 + P3 边界文）
