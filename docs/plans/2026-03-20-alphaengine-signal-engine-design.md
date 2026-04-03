# AlphaEngine · Signal Intelligence Engine 设计

> **文档性质**：定义 **「事件 → 信号」** 的核心转化层：分类体系、可实现的评分、去噪与多信号合成策略；与 [产品愿景](../product/PRODUCT-VISION-AND-ROADMAP.md) 中 **P2 信号层** 一一对应。  
> **边界**：推送/告警的 **是否发出** 由 **确定性规则 + 可调阈值** 决定；**不用纯 LLM 当主门控**（与愿景 §9 一致）。LLM 仅允许出现在 **P5 研究层** 的用户主动 Copilot 中，且须带来源。  
> **版本**：v1.0 · **日期**：2026-03-20  

---

## 1. 为什么需要这一层

- **信息可被复制**：多所聚合与 Webhook/API 易被模仿。  
- **信号难以被复制**：取决于 **分类口径、特征工程、去噪策略、跨源合成与迭代数据**，形成累积壁垒。  
- **付费锚点**：用户更易为 **「减少噪音、提升注意力 ROI 的结构化判断」** 付费，而非为原始 feed。

本引擎目标：**把已验证的事实（P1）变成可排序、可解释、可消费的 Signal（P2）**，再进入交付层（P3）。

---

## 2. 信号本体（Signal Record）

每条 **Signal** 建议最小字段（可与现有 `ExchangeAnnouncement` / `ScoredSignal` 映射或并行存储）：

| 字段 | 说明 |
|------|------|
| `signal_id` | 稳定 ID（如 hash(source_event_ids + type + window)） |
| `kind` | 见 §3 分类 |
| `subject` | 归一化主体：`token_symbol` / `contract_id` / `exchange` 等 |
| `severity_tier` | S / A / B / C（产品档，可与 score 映射） |
| `score` | 0–100 或 0–1，见 §4 |
| `evidence` | **证据列表**（事件 ID、URL、抓取时间、parser 版本） |
| `features` | 结构化特征 JSON（供调试与再训练） |
| `created_at` | UTC |
| `schema_version` | 与事实层对齐 |

**硬约束**：任一 Signal 必须 **至少一条可追溯 evidence**；否则不入库、不推送。

---

## 3. 信号分类体系（首期可实现）

### 3.1 一级域

| 域 | 说明 | 典型输入事实 |
|----|------|----------------|
| **EXCHANGE** | 所内规则与名单变更 | listing / delisting / futures up-down |
| **ONCHAIN** | 链上流动性与池子生命周期 | 新池、异常成交量（与现有 Gecko 管线衔接） |
| **RISK** | 供给与账户类 **可结构化** 风险 | unlock 日历（未来接日历源）、所级维护（若接入） |
| **NARRATIVE**（后置） | 热度/声量 **仅作弱特征** | X/KOL 已存在 Apify 层，**不单独作为高敏 signal 主因** |

### 3.2 Kind 示例（枚举可扩展）

- `EXCHANGE_LISTING` / `EXCHANGE_DELISTING` / `EXCHANGE_FUTURES_CHANGE`  
- `ONCHAIN_NEW_POOL` / `ONCHAIN_LIQUIDITY_SPIKE`（后置）  
- `RISK_TOKEN_UNLOCK`（数据源就绪后）  

> 评审中的「巨鲸转入所」等需 **可靠地址标签 + 低延迟链路**，列入 Phase B，首期不画进主路径。

---

## 4. Signal Score（可实现的第一版公式）

### 4.1 原则

- **可解释**：每个因子可拆项给用户或内部运营。  
- **可调**：权重配置化（文件或 DB），**不发版即可收紧/放宽**。  
- **不含黑箱模型**：首期不接深度学习；**不**用 LLM 生成 score。

### 4.2 建议结构（加权 + 封顶）

\[
\text{Score} = 100 \times \text{clip}\Big( \sum_i w_i \cdot f_i \Big),\quad \sum w_i = 1,\ f_i \in [0,1]
\]

**因子示例（EXCHANGE_LISTING）**：

| 因子 \(f_i\) | 含义 | 实现 |
|--------------|------|------|
| \(f_{\text{source}}\) | 来源可信度 | 主所 Binance/OKX/Bybit=1.0，次级所递减（配置表） |
| \(f_{\text{impact}}\) | 影响面 | 现货上新 > 创新区；合约上新按持仓基础分档（可先粗粒度） |
| \(f_{\text{recency}}\) | 时效 | 发布时间越近越高，衰减半衰期可配置 |
| \(f_{\text{xcheck}}\) | 交叉验证 | 已有多所同类 listing 记忆则略升（防假单所谣言的后置，慎用） |

**ONCHAIN_NEW_POOL** 可复用现有 chain score 分量，映射到 \(f_i\) 后与 EXCHANGE 域 **分校准**，避免一档通吃。

### 4.3 Severity 映射

| Score 区间 | Tier |
|------------|------|
| ≥ 70 | S |
| 50–69 | A |
| 35–49 | B |
| < 35 | C 或 drops |

具体阈值 **按品类分别配置**（上所 vs 新池）。

---

## 5. 去噪（Noise Reduction）

1. **证据去重**：同一 `url` / 同一 `(exchange, normalized_title, day)` 只生成一条主 Signal。  
2. **时间窗折叠**：同一 `subject` 在 \(W\) 分钟内多条同类事件，合并为一条 **bundle**，score 取 max 或加权池化（可配置）。  
3. **低分丢弃**：低于 `min_score_publish` 的不进入推送队列（仍可选择入库供分析）。  
4. **用户层过滤**：与现有 Telegram filter 叠加；**引擎层**负责「全局值得被人类注意」的粗筛。

---

## 6. 多信号聚合（Fusion）

**目标**：同一 Token 在短窗口内多事实 → **一条复合叙事信号**（可选产品形态：日报一块 / Pro 专属推送）。

### 6.1 规则示例（确定性）

- 若 `EXCHANGE_LISTING`（≥A）与 `ONCHAIN_NEW_POOL`（≥B）在 \(T\) 小时内同主体 → 提升合成 signal 的 `score`，`kind`=`FUSED_LISTING_ONCHAIN`，evidence 附两条 ID。  
- 合成 **不** 引入新事实陈述，只 **提高排序与展示优先级**。  
- 若证据不足一侧，**不合成**。

### 6.2 与 LLM 的关系

- **合成与排序**：首期 **不用 LLM**。  
- **解释文案**：可由模板生成（「同币种在 N 小时内同时出现 A、B 两类事件」）。

---

## 7. 与 KG / RAG 的结合（后期）

| 组件 | 用途 |
|------|------|
| **知识图谱（轻量）** | 节点：Token、Exchange、Event、Signal；边：`LISTED_ON`、`EVIDENCED_BY`、`FUSED_FROM`。用于助手多跳问答与可视化时间线。 |
| **RAG** | **仅**在 Copilot 中检索 **已入库事件/Signal 卡片 +  snippet**；检索结果必须带 `signal_id` / `url`。 **禁止**用无索引网页做主证据回答高敏问题。 |

---

## 8. 与现有工程的对齐

| 现模块 | 演进方向 |
|--------|----------|
| `parser` + `ExchangeAnnouncement` | P1 输出不变；下游 **Signal Builder** 消费 |
| `signals.py` / chain 评分 | 映射为 ONCHAIN 域的 \(f_i\) 与 tier |
| `pipeline` | 在保存 announcement 后 **upsert Signal**；推送可改为「按 Signal 队列」而非裸事件 |
| Webhook | payload 增加可选 `signal` 块（`kind`, `score`, `tier`, `evidence_ids`） |

---

## 9. MVP 交付清单（Signal Scoring MVP）

1. **Schema**：`signals_v1` 表或 JSON 列 + `schema_version`。  
2. **Builder v1**：EXCHANGE 三类事件 → Signal + score（配置化权重）。  
3. **与链上分整合**：现有 S/A/B/C 与统一 score 口径 **对齐或并列**（文档化映射表）。  
4. **去噪 v1**：URL 去重 + 滑动窗合并（同一所 + 同类 + 短时）。  
5. **指标**：推送 **打开率/点击率**；内部 **误合并率/漏报**（人工抽检）。  
6. **明确不写**：用 LLM 决定推送；无证据的「叙事信号」做主推送。

---

## 10. 风险

| 风险 | 缓解 |
|------|------|
| 过拟合少数用户 | 分层配置 + A/B 权重（仅运营侧） |
| 分数不可信 | 每周抽检 + 权重变更审计日志 |
| 与合规表述冲突 | 对外仍称「情报与信号优先级」，不称收益承诺 |

---

**关联**：[产品愿景 · P2 信号层](../product/PRODUCT-VISION-AND-ROADMAP.md) · [情报分析助手方案](./2026-03-20-alphaengine-intelligence-assistant-product-plan.md)
