# AlphaEngine Phase 2: 链上 + X 提前信号层 设计文档

> **版本：** v1.0  
> **日期：** 2025-03-19  
> **依赖：** Phase 1 交易所公告采集已就绪  

---

## 一、设计目标

将 **AlphaEngine**（原 Phase 1 产品叙事中的 SignalX）从「交易所公告推送」升级为「提前发现即将爆发新币」的信号系统。

| 层级 | Phase 1 | Phase 2 |
|------|---------|---------|
| 交易所公告 | ✅ 采集 + 推送 | 作为「确认层」，用于交叉验证 |
| 链上数据 | — | **提前 1–7 天** 发现候选 |
| X (Twitter) | — | 叙事 + KOL 早期信号 |

**核心价值公式：**

```
高价值信号 = 新 Token 创建 + Smart Money 买入 + 流动性 > $100k + X 被提及 + 尚未上主流所
```

---

## 二、Smart Money 识别逻辑

### 2.1 定义

**Smart Money（聪明钱）：** 历史上多次「早期买入 + 高收益退出」的地址，其新买入行为具有参考价值。

### 2.2 筛选逻辑（MVP 版）

| 维度 | 阈值 / 规则 | 说明 |
|------|-------------|------|
| **历史命中率** | 至少 3 次「买入后 7 天内该币上 CEX」 | 筛掉偶然成功 |
| **持仓周期** | 平均持仓 > 24h（非纯套利） | 排除秒进秒出 |
| **资金规模** | 单笔买入 > $1k，或累计买入 > $10k | 排除散户噪音 |
| **链覆盖** | 至少在 ETH 或 BSC 有活跃记录 | 便于采集 |

### 2.3 地址库构建方式

**方案 A：种子 + 回溯扩展（推荐 MVP）**

1. **种子地址**：手工收集 20–50 个公开的「聪明钱」地址（来自 Nansen / Arkham / 社区列表）
2. **回溯验证**：用历史数据验证这些地址的「命中率」，剔除表现差的
3. **动态扩展**：每月根据命中表现，加入新地址或移除失效地址

**方案 B：规则自动发现（Phase 2+）**

- 监控「新 token 首次大额买入（> $5k）」的地址
- 若该 token 7 天内上 CEX → 将该地址加入候选库
- 候选地址累计 3 次命中 → 升级为 Smart Money

### 2.4 数据源依赖

| 数据 | 来源 | 成本 |
|------|------|------|
| 地址交易历史 | Etherscan / BSCScan API | Free tier 有限，需 API key |
| 或使用 | Dune Analytics / Covalent | 按查询量计费 |
| 或使用 | 自建节点 + 索引 | 运维成本高 |

**MVP 建议：** 先用 Etherscan / BSCScan 免费额度，地址库控制在 50 以内，降低请求量。

---

## 三、链上必采数据

### 3.1 新 Token 创建 & 初始流动性（必做）

| 字段 | 说明 | 用途 |
|------|------|------|
| token_address | 合约地址 | 唯一标识 |
| chain | ETH / BSC | 链 |
| created_at | 创建时间 | 时效性 |
| initial_liquidity_usd | 初始流动性（USD） | 过滤垃圾盘 |
| lp_locked | LP 是否锁仓 | 安全信号 |
| dex | Uniswap V2/V3 / Pancake / Raydium | 来源 |

**触发条件：** 新 token + 有流动性 + `initial_liquidity_usd >= 10k`（可调）

### 3.2 Smart Money 买入行为（必做）

| 字段 | 说明 |
|------|------|
| wallet_address | Smart Money 地址 |
| token_address | 买入的 token |
| buy_amount_usd | 买入金额（USD） |
| buy_time | 买入时间 |
| tx_hash | 交易哈希 |

**触发条件：** 地址在 Smart Money 库内 + 买入新 token（创建 < 7 天）

### 3.3 资金流入速度 / DEX 活跃度（必做）

| 指标 | 计算方式 | 阈值示例 |
|------|----------|----------|
| 24h 交易量 | sum(swap volume) | > $50k |
| 24h unique wallets | count(distinct trader) | > 100 |
| holder 增长 | holder_count_d1 / holder_count_d0 | > 1.2 |
| LP 增长 | liquidity_d1 / liquidity_d0 | > 1.1 |

**用途：** 过滤「没人玩的垃圾币」，保留有动量的。

---

## 四、X (Twitter) 必采数据

### 4.1 官方账号（Source of Truth）

| 类型 | 示例 | 监控内容 |
|------|------|----------|
| 项目官方 | 各项目 Twitter | announcement, listing, partnership |
| Launchpad | Binance Launchpad | 上新预告 |
| VC | a16z, Paradigm | 投资/上所相关 |

**MVP 规模：** 20 个精选账号。

### 4.2 KOL（关键影响者）

| 筛选标准 | 说明 |
|----------|------|
| 历史命中 | 曾提前提到过后来上所的项目 |
| 粉丝质量 | 互动率 > 粉丝数/1000 |
| 类型 | Alpha 账号（小号但信息准）优先 |

**MVP 规模：** 50 个精选 KOL。

### 4.3 采集字段

| 字段 | 说明 |
|------|------|
| tweet_id | 推文 ID |
| author_id | 作者 |
| text | 正文 |
| created_at | 时间 |
| mentions | 提及的 token/symbol（解析） |
| engagement | like + retweet + reply 数 |

### 4.4 数据源

| 选项 | 成本 | 限制 |
|------|------|------|
| Twitter API v2 | Basic $100/月 | 有限流 |
| 第三方聚合 | TweetBinder / Brandwatch | 按量 |
| 自建爬虫 | 违规风险 | 不推荐 |

**MVP 建议：** Twitter API Basic，先监控 70 个账号，控制请求频率。

---

## 五、信号评分模型（简单可上线版）

### 5.1 总分构成

```
总分 = 链上得分 × 0.5 + X得分 × 0.3 + 交易所得分 × 0.2
```

（权重可调，建议链上 > X > 交易所）

### 5.2 链上得分（0–100）

| 条件 | 得分 | 说明 |
|------|------|------|
| 新 token + 有流动性 | +20 | 基础分 |
| 初始流动性 ≥ $50k | +20 | |
| 初始流动性 ≥ $100k | +30 | |
| LP 锁仓 | +15 | |
| Smart Money 买入 | +25 | 有 1 个即加 |
| 24h 交易量 > $50k | +15 | |
| holder 增长 > 20% | +10 | |

*注：各项可累加，上限 100*

### 5.3 X 得分（0–100）

| 条件 | 得分 |
|------|------|
| 被 1 个 KOL 提及 | +20 |
| 被 2–3 个 KOL 提及 | +40 |
| 被 4+ 个 KOL 提及 | +60 |
| 被官方账号提及 | +30 |
| mention 7 日增长率 > 50% | +20 |
| mention 7 日增长率 > 100% | +40 |

*注：累加上限 100*

### 5.4 交易所得分（0–100）

| 条件 | 得分 |
|------|------|
| 尚未上 Binance/OKX/Bybit | +50（「即将爆发」潜力） |
| 已上二线所 | +30 |
| 已上一线所 | +10（偏确认，非提前） |

### 5.5 推送阈值

| 等级 | 总分 | 说明 |
|------|------|------|
| S（必推） | ≥ 70 | 多信号交叉验证 |
| A（推） | 50–69 | 值得关注 |
| B（可选推） | 35–49 | Free 用户可收到 |
| C（不推） | < 35 | 过滤噪音 |

---

## 六、Telegram 推送结构

### 6.1 推送格式分层

**S 级（黄金信号）**

```
🔥 GOLDEN SIGNAL 🔥

Token: XXX (0x...)
Chain: Ethereum
Score: 78/100

✅ New token + $120k liquidity
✅ 2 Smart Money wallets bought
✅ 3 KOLs mentioned, 7d +80%
⏳ Not yet on Binance/OKX/Bybit

DEX: Uniswap | 24h Vol: $85k
https://dexscreener.com/eth/0x...

Be early. Do your own research.
```

**A 级（高关注）**

```
📈 ALPHA ALERT

Token: XXX
Score: 58/100

• Liquidity $80k, LP locked
• 1 Smart Money in
• 2 KOL mentions

🔗 [Chart] [Buy]
```

**B 级（简版，Free 用户）**

```
📌 New token: XXX
Liquidity $50k | Smart $ in
Score: 42 | [Details]
```

### 6.2 用户分层推送策略

| 用户等级 | S 级 | A 级 | B 级 | 延迟 |
|----------|------|------|------|------|
| Pro | ✅ 即时 | ✅ 即时 | ✅ | 无 |
| Free | ✅ 延迟 30min | ✅ 延迟 1h | ❌ | 有 |

### 6.3 去噪与限流

| 规则 | 说明 |
|------|------|
| 同一 token 24h 内最多推 2 次 | 避免刷屏 |
| 每日总推送上限 | Pro 30 条，Free 10 条 |
| 用户可订阅过滤 | 仅 S / 仅 S+A / 全部 |

---

## 七、MVP 数据源与实现顺序

### 7.1 数据源（够用即可）

| 类型 | 范围 | 规模 |
|------|------|------|
| 链上 | Ethereum + BSC | Uniswap + Pancake |
| X | Twitter API v2 | 50 KOL + 20 官方 |
| 交易所 | 现有 | Binance / OKX / Bybit |

### 7.2 实现顺序

| 阶段 | 内容 | 预估 |
|------|------|------|
| 1 | Smart Money 种子库（20–50 地址） | 1 周 |
| 2 | 链上：新 token + 流动性采集 | 1–2 周 |
| 3 | 链上：Smart Money 买入监控 | 1 周 |
| 4 | 评分模型 v0.1（仅链上） | 3 天 |
| 5 | X：账号监控 + token 提及解析 | 1–2 周 |
| 6 | 评分模型 v0.2（链上 + X） | 3 天 |
| 7 | Telegram 推送结构升级 | 2 天 |
| 8 | 「尚未上主流所」交叉验证 | 2 天 |

---

## 八、技术选型建议

| 组件 | 推荐 | 备选 |
|------|------|------|
| 链上索引 | The Graph / Covalent | 自建 Subgraph |
| 链上 RPC | Alchemy / QuickNode | Infura 免费 |
| X 数据 | Twitter API v2 | — |
| 存储 | 现有 SQLite → 可迁 PostgreSQL | — |
| 调度 | 现有 APScheduler | — |

---

## 九、风险与应对

| 风险 | 应对 |
|------|------|
| 链上 API 限流/收费 | 控制地址库规模，缓存聚合 |
| X API 成本 | 先用 Basic，按需升级 |
| Smart Money 失效 | 定期回溯，移除表现差的地址 |
| 评分模型过噪 | 提高 S 级阈值，用户反馈迭代 |

---

## 十、下一步

1. **确认 Smart Money 种子库来源**（社区列表 / Nansen 公开 / 自建）
2. **选定链上数据提供商**（The Graph vs Covalent vs 直接 RPC）
3. **申请 Twitter API** 并测试 70 账号监控可行性
4. **按实现顺序拆分为开发任务**

---

**文档版本：** v1.0  
**下一步：** 依本设计拆解为具体实现任务（Task 列表）
