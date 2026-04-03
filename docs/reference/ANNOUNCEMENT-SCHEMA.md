# 交易所公告统一标准结构

> **版本：** v1.0  
> **日期：** 2025-03-19

---

## 一、事件类型（EventType）

| 类型 | 英文 Key | 说明 |
|------|----------|------|
| 新币/币对上线 | `spot_listing` | 现货交易对上线 |
| 币对下线 | `spot_delisting` | 现货交易对下线 |
| 合约上线 | `futures_listing` | 永续/交割合约上线 |
| 合约下线 | `futures_delisting` | 永续/交割合约下线 |

---

## 二、统一字段定义

### 2.1 必有字段（所有事件共通）

| 字段 | 类型 | 说明 |
|------|------|------|
| `exchange` | string | 交易所标识（Binance, OKX, Bybit, Bitget, Gate.io, Huobi） |
| `event_type` | string | 事件类型枚举值 |
| `url` | string | 公告原文链接 |
| `published_at` | string | 发布时间，ISO 8601（如 `2025-03-19T10:00:00Z`） |
| `raw_title` | string | 原始标题 |

### 2.2 按事件类型的可选字段

| 字段 | 类型 | 适用事件 | 说明 |
|------|------|----------|------|
| `token` | string | spot_listing, spot_delisting | 代币符号（如 BTC, ETH） |
| `symbol` | string | 全部 | 交易对/合约代码（如 BTCUSDT, BTC/USDT） |
| `contract_type` | string | futures_listing, futures_delisting | 合约类型：perpetual, quarterly, delivery 等 |
| `effective_at` | string | spot_delisting, futures_delisting | 下线生效时间，ISO 8601 |
| `market` | string | 全部 | 市场分类：spot, futures, margin 等 |

---

## 三、各事件类型的典型结构

### 3.1 spot_listing（新币上线）

```json
{
  "exchange": "Binance",
  "event_type": "spot_listing",
  "url": "https://...",
  "published_at": "2025-03-19T10:00:00Z",
  "raw_title": "Binance Will List XXX (XXX) with Seed Tag",
  "token": "XXX",
  "symbol": "XXX/USDT",
  "market": "spot"
}
```

### 3.2 spot_delisting（币对下线）

```json
{
  "exchange": "Binance",
  "event_type": "spot_delisting",
  "url": "https://...",
  "published_at": "2025-03-18T08:00:00Z",
  "raw_title": "Binance Will Delist XXX/USDT Spot Trading",
  "token": "XXX",
  "symbol": "XXX/USDT",
  "effective_at": "2025-03-25T08:00:00Z",
  "market": "spot"
}
```

### 3.3 futures_listing（合约上线）

```json
{
  "exchange": "Bybit",
  "event_type": "futures_listing",
  "url": "https://...",
  "published_at": "2025-03-19T10:00:00Z",
  "raw_title": "Bybit to List XXXUSDT Perpetual Contract",
  "symbol": "XXXUSDT",
  "contract_type": "perpetual",
  "market": "futures"
}
```

### 3.4 futures_delisting（合约下线）

```json
{
  "exchange": "Bybit",
  "event_type": "futures_delisting",
  "url": "https://...",
  "published_at": "2025-03-18T08:00:00Z",
  "raw_title": "Delisting of XXXUSDT Perpetual Contract",
  "symbol": "XXXUSDT",
  "contract_type": "perpetual",
  "effective_at": "2025-03-25T08:00:00Z",
  "market": "futures"
}
```

---

## 四、数据库表结构（announcements）

```sql
CREATE TABLE announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    event_type TEXT NOT NULL,        -- spot_listing | spot_delisting | futures_listing | futures_delisting
    url TEXT NOT NULL UNIQUE,
    published_at TEXT NOT NULL,
    raw_title TEXT NOT NULL,
    token TEXT,
    symbol TEXT,
    contract_type TEXT,
    effective_at TEXT,
    market TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 便于按事件类型查询
CREATE INDEX idx_announcements_event_type ON announcements(event_type);
CREATE INDEX idx_announcements_exchange ON announcements(exchange);
CREATE INDEX idx_announcements_published_at ON announcements(published_at);
```

---

## 五、去重与唯一性

- **唯一键：** `(exchange, url)` 或 `url` 全局唯一
- **去重逻辑：** 同一 URL 仅入库一次，重复抓取时跳过

---

## 六、与各交易所原始格式的映射

| 交易所 | 原始分类 | 映射到 event_type |
|--------|----------|-------------------|
| Binance | New Cryptocurrency Listing | spot_listing |
| Binance | Delist | spot_delisting / futures_delisting |
| Bybit API | type=new_crypto | spot_listing |
| Bybit API | type=delistings | spot_delisting / futures_delisting |
| OKX | New listings | spot_listing / futures_listing |
| OKX | Delisting | spot_delisting / futures_delisting |
| 通用 | perpetual / futures / contract | futures_listing / futures_delisting |

---

## 七、扩展说明

- 新增事件类型时，在 `EventType` 枚举中增加，并在 parser 中实现识别逻辑
- `market` 可用于后续筛选（如仅推送 spot 或仅推送 futures）
- `effective_at` 对下线类公告尤为重要，可用于提前提醒
