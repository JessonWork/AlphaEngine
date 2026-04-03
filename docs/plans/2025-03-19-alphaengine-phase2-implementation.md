# AlphaEngine Phase 2 实施计划

> **For Claude:** 按任务顺序执行，每完成一批汇报验证结果。  
> **依据：** docs/plans/2025-03-19-alphaengine-phase2-chain-x-signal-design.md  
> **前置：** Phase 1 交易所公告采集已就绪

---

## Goal

将 **AlphaEngine** 升级为「链上 + X + 交易所」多信号交叉验证系统，实现提前 1–7 天发现即将爆发的新币。

## 实现阶段概览

| 阶段 | 内容 | 依赖 |
|------|------|------|
| **Phase 2a** | 数据模型 + 评分逻辑 + 推送结构 | 无 |
| **Phase 2b** | Smart Money 地址库 + 链上采集骨架 | Etherscan API key |
| **Phase 2c** | X 采集 + 融合评分 | Twitter API |
| **Phase 2d** | 交叉验证 + 去噪限流 | 2a–2c |

---

## Phase 2a：基础架构（本次执行）

### Task 1: 链上/X 信号数据模型

**Files:**
- Create: `core/analysis/signals/（规划模块，已融入 scoring 等）`
- Modify: `core/intelligence/storage/storage.py`（新增 signal 表）

**内容：**
- `ChainSignal`: token_address, chain, liquidity_usd, lp_locked, smart_money_buys, created_at
- `XSignal`: token_symbol, mention_count, kol_count, official_mention, growth_rate
- `ScoredSignal`: 综合信号，含总分与 S/A/B/C 等级

---

### Task 2: Smart Money 地址配置

**Files:**
- Create: `config/smart_money_addresses.json`（示例）
- Create: `core/analysis/signals/scoring.py（load_smart_money_addresses）`（加载与校验）

**内容：**
- 支持 JSON/YAML 配置的地址列表
- 链类型标识（ETH/BSC）
- 预留扩展：等级、备注

---

### Task 3: 信号评分模型

**Files:**
- Create: `core/analysis/signals/scoring.py`
- Create: `tests/test_scorer.py`

**内容：**
- `score_chain(chain_signal) -> 0-100`
- `score_x(x_signal) -> 0-100`
- `score_exchange(token_on_cex) -> 0-100`（未上主流所加分）
- `score_fusion(chain, x, exchange) -> (total, tier: S|A|B|C)`

---

### Task 4: Bot 推送格式升级（S/A/B 分级）

**Files:**
- Modify: `core/intelligence/delivery/bot.py`
- Create: `core/foundation/i18n.py`

**内容：**
- `format_golden_signal(signal)` - S 级
- `format_alpha_alert(signal)` - A 级
- `format_brief_signal(signal)` - B 级
- 推送时根据 tier 选择格式

---

### Task 5: Pipeline 集成信号入口（骨架）

**Files:**
- Create: `core/intelligence/ingestion/pipeline.py`（占位）
- Modify: `core/foundation/config.py`（Phase 2 开关）

**内容：**
- 当有 ChainSignal/XSignal 时，调用 scorer 计算总分与等级
- 达阈值则构造 ScoredSignal 并入推送队列
- 配置项：`PHASE2_ENABLED`, `SIGNAL_MIN_SCORE`

---

## Phase 2b–2d（后续）

- **2b**: Etherscan 新 token 采集、Smart Money 买入监控
- **2c**: Twitter API 集成、token 提及解析
- **2d**: 交易所已上币表、交叉验证、去噪限流

---

## 完成检查清单（Phase 2a）

- [ ] models_signals.py 定义完整
- [ ] scorer 单元测试通过
- [ ] Bot 支持 S/A/B 格式
- [ ] 配置与 pipeline 骨架可运行（无真实链上/X 数据时跳过推送）
- [ ] 文档更新
