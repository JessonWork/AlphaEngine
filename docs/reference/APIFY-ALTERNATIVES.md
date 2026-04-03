# AlphaEngine：Apify 替代方案汇总

> **场景：** 无 Etherscan/Twitter API Key，通过 Apify 实现链上 + 社交信号采集

---

## 一、Apify 平台优势

| 特性 | 说明 |
|------|------|
| **免费额度** | 新用户每月 **$5 平台额度**，自动续期 |
| **无需 API Key** | 各 Actor 自行处理认证，调用仅需 Apify API Token |
| **统一接口** | 链上 + X 均通过同一平台，集成简单 |
| **官方客户端** | Python / JavaScript SDK，REST API |

---

## 二、链上数据（替代 Etherscan）

### 推荐 Actor

| Actor | 功能 | 价格模式 | 适用场景 |
|-------|------|----------|----------|
| **DexScreener Tokens Scraper** | 多链 Token 数据（价格、流动性、成交量、市值） | Pay per event | 新 Token 发现、流动性筛选 |
| **DexScreener Pair Scraper** | 交易对详情（含合约地址、社交链接） | 有 Free Trial | 获取完整 token 地址 |
| **DexScreener Top Traders Scraper** | 某 Token 的顶级交易钱包（买/卖金额、PnL） | Pay per event | Smart Money 候选 |
| **Blockchain Explorers Scraper** | 7 链钱包交易记录 | 按用量 | 钱包行为分析 |
| **Etherscan Wallet Scraper** | 以太坊钱包余额、代币、交易 | 按用量 | 单链钱包监控 |

### 覆盖链与 DEX

- **链：** Ethereum, BSC, Polygon, Arbitrum, Base, Avalanche, Solana 等
- **DEX：** Uniswap, PancakeSwap, Raydium, Pump.fun 等

### 数据字段示例（DexScreener Tokens Scraper）

- `liquidityUsd`, `marketCapUsd`, `volumeUsd`
- `priceUsd`, `priceChange5m`, `priceChange24h`
- `txns`, `uniqueMakers`（交易笔数、独立地址）
- `pairDetailUrl`（可传给 Pair Scraper 取合约地址）

### Python 集成示例

```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")

# 运行 DexScreener Tokens Scraper
run_input = {
    "chainName": "ethereum",
    "maxItems": 50,
    # 可加 filter: sort by liquidity, volume...
}
run = client.actor("crypto-scraper/dexscreener-tokens-scraper").call(run_input=run_input)

for item in client.dataset(run["defaultDatasetId"]).iterate_items():
    # item: liquidityUsd, priceUsd, token symbol, pairDetailUrl...
    pass
```

---

## 三、X (Twitter) 数据（替代 Twitter API）

### 推荐 Actor

| Actor | 功能 | 价格 | 说明 |
|-------|------|------|------|
| **X Scraper Pro** | 推文、Profile、搜索 | ~$0.20/1000 结果 | 性价比高，无最低消费 |
| **Twitter X API Scraper** | 关键词、Hashtag、URL 抓取 | ~$0.50/1000 tweets | 高评分，稳定 |
| **X User Tweets Scraper** | 指定用户时间线 | ~$0.50/1000 tweets | 监控 KOL/官方账号 |

### 采集方式

1. **监控 KOL 账号**：User Tweets Scraper，定期抓取 50 个 KOL 新推
2. **关键词搜索**：搜索 `$TOKEN` 或 token 符号，抓 mention
3. **Hashtag 监控**：如 `#newlisting`, `#altszn` 等

### 输出字段

- `text`, `createdAt`, `likeCount`, `retweetCount`, `replyCount`
- `authorUserName`, `authorUserId`
- 可解析推文中的 token symbol（`$XXX`）或合约地址

### $5 免费额度可做多少？

- 约 25,000 条推文（按 $0.20/1000）
- 或 10,000 条（按 $0.50/1000）
- 每日跑 1–2 次、监控 50 KOL，月内通常够用

---

## 四、AlphaEngine 集成方案（Apify 版）

### 数据流

```
Apify DexScreener Tokens  →  新 Token + 流动性  →  ChainSignal
Apify Top Traders         →  Smart Money 候选    →  增强 ChainSignal
Apify X Scraper           →  KOL 提及           →  XSignal
        ↓
    score_signal()  →  ScoredSignal  →  format_signal_alert()  →  Telegram
```

### 配置项（.env 扩展）

```
APIFY_API_TOKEN=apify_api_xxxxxxxxxxxx
APIFY_DEX_ACTOR=crypto-scraper/dexscreener-tokens-scraper
APIFY_X_ACTOR=xtdata/twitter-x-user-tweets-scraper
```

### 调度策略（控制用量）

| 任务 | 频率 | 预估用量/月 |
|------|------|-------------|
| DexScreener Tokens（ETH + BSC） | 每 2 小时 | 约 $1–2 |
| X KOL 监控（50 账号） | 每日 2 次 | 约 $2–3 |
| Top Traders（仅 S 级 token） | 按需 | < $1 |

**合计：** 约 $4–6/月，在 $5 免费额度内需做优化，或补少量付费。

---

## 五、实施顺序建议

| 阶段 | 内容 | 依赖 |
|------|------|------|
| 1 | 注册 Apify，获取 API Token | 无 |
| 2 | 集成 DexScreener Tokens Scraper → ChainSignal | apify-client |
| 3 | 筛选流动性 ≥ $10k 的新 Token，入库并推送 | 已有评分模型 |
| 4 | 集成 X Scraper，监控 20 个 KOL | 选定 Actor |
| 5 | 融合链上 + X，跑 score_signal，升级推送 | 已有逻辑 |
| 6 | （可选）Top Traders 增强 Smart Money 信号 | 按需 |

---

## 六、与其他方案对比

| 方案 | 链上 | X | 成本 | 需 API Key |
|------|------|---|------|------------|
| **Apify** | ✅ DexScreener 系 | ✅ 多种 Scraper | $5/月免费 + 超量付费 | 仅 Apify Token |
| **GeckoTerminal API** | ✅ 直接 HTTP | ❌ | 免费，~10 req/min | 否 |
| **DexScreener API** | ✅ 直接 HTTP | ❌ | 免费，~60 req/min | 否 |
| **Twitter API** | ❌ | ✅ | $100/月起 | 是 |

**推荐：** 链上优先用 GeckoTerminal/DexScreener 直接调用（零成本）；X 用 Apify 的 X Scraper；若链上也要统一入口，可全走 Apify。

---

**文档版本：** v1.0  
**更新日期：** 2025-03-19
