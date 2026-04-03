# AlphaEngine 数据源说明

## 交易所与实现方式

| 交易所 | 实现方式 | 说明 |
|--------|----------|------|
| **Bybit** | **API** | 使用官方 `GET /v5/announcements/index`，`type=new_crypto`，无需爬虫 |
| Binance | 爬虫 | 解析 support/announcement 页面 |
| OKX | 爬虫 | 解析 help/section/announcements-new-listings 页面 |
| Bitget | 爬虫 | 解析 support/sections 新币列表页 |
| Gate.io | 爬虫 | 解析 announcements/newlisted 页面 |
| Huobi (HTX) | 爬虫 | 解析 htx.com 公告页（若页面结构变化需调整选择器） |

## 架构说明

- **统一接口**：所有数据源实现 `fetch() -> List[Dict]`，返回 `{url, title, [published_at]}`
- **API 优先**：Bybit 使用官方 API，更稳定、无需适配页面改版
- **Parser 通用**：`parse_listing_from_item()` 支持各交易所标题格式，支持从 item 中读取 `published_at`

## 扩展新交易所

1. **若有官方 API**：新建 `api_xxx.py`，实现 `fetch()` 返回标准化 item
2. **若无 API**：新建 `xxx.py` 继承 `BaseScraper`，实现 `fetch()`
3. 在 `pipeline.py` 的 `FETCHERS` 中注册

## 已知限制

- **Huobi/HTX**：公告页结构可能变化，若抓取为空需检查选择器
- **Gate.io**：`newlisted` 页面可能包含非新币公告，依赖 parser 过滤
