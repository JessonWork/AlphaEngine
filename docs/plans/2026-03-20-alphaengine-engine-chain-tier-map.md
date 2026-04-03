# 链上档位 (ScoredSignal) 与 Signal Engine 分数口径对照

> **目的**：链上域仍使用 `total_score`（0–100）与 **S/A/B/C** 档（`signals.score_signal`）；交易所域新增 **engine_signals.score**（0–100）与 **severity_tier**（S/A/B/C）。两域 **分校准**，不在 v1 强行统一为一套权重。

## 链上（现有 Gecko + CEX 交叉）

| `tier` | 典型 `total_score` 区间（实现依赖 `signals.py`，非严格边界） |
|--------|----------------------------------------------------------------|
| S | 高总分 + 主所印证等强特征 |
| A | 中高 |
| B | 中等 |
| C | 低或边缘 |

## 交易所（engine_signals v1）

| `severity_tier` | `score` 下限（默认配置，可调 `severities`） |
|-----------------|----------------------------------------------|
| S | ≥ 70 |
| A | ≥ 50 |
| B | ≥ 35 |
| C | &lt; 35 |

## 与 Telegram「即时档位」的关系

- **`exchange_instant_priority_tier`**（`event_priority.py`）：仍决定是否发 **Telegram 即时**（S/A/B/C）。  
- **`engine_signals.severity_tier`**：产品化排序/Webhook/API 用，**不替代**上述即时门控（符合设计文档「不用 LLM 做主门控」、首期确定性规则）。

后续若要将「即时推送」与引擎分数统一，应在配置层显式切换门控来源，并做回归评测。
