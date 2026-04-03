# 规格交叉同步（T-080）

> **目的**：`/speckit.analyze` 级自检清单；更新功能或契约后打勾并改日期。

## 一致性检查

- [x] **`docs/architecture/ARCHITECTURE.md` 为唯一架构叙事**；**§9** 含 OpenAPI / `contracts/README.md` / 出站 Webhook · **`webhook-outbound`** 索引；**`PYTHON-PACKAGE-MAP.md`** 含 **「契约与网关」** 表；`spec.md` / `plan.md` / `acceptance.md`（含 **INV**）/ `testing.md` / `traceability.md` / `tasks.md` 页眉约束与其 **四层·三链·Harness、§9 契约、§11 H-1/H-2** 无矛盾  
- [x] `spec.md`（v1.5）FR 与 `traceability.md` 表仍覆盖主要交付；**§2** 与 `acceptance.md` A-1.4/1.5、A-2.2 交叉引用；`traceability.md` 已含 **层/链 / M-\*** 列与 `ARCHITECTURE.md` §4、§10 对齐；`spec.md` §6 工程快照与 `plan.md` §2 一致  
- [x] `tasks.md`（v2.1）与仓库实现：US-1～US-6 关键路径已落地；**US-4** 含 T-060 INTENT HTTP + 守卫（实盘仍 `live_trading_allowed()` 默认关）；文末 **实现锚点** 表与 **`core/`** 包路径、**`ci.sh`**（含 Playwright、OpenAPI 镜像校验）一致  
- [x] `acceptance.md` v1.7 证据列与 `ci.sh`、`verify-us1.sh`、`quickstart.md` 对齐（含 A-1.4 `valid_to`/ULID、A-1.5 harness）；**INV-1～4** 已勾选纳入全局门禁  
- [x] `contracts/openapi-ts.yaml`（0.1.14）与 **根目录 `contracts/schemas/openapi-ts.yaml` 字节一致**（`./scripts/check-openapi-mirror.sh`）；根目录 **`contracts/README.md`** 索引双份镜像、Webhook 与 **`@alphaengine/api-gateway/webhook-outbound`**；含 **`WebhookOutboundPayload`** 出站 JSON 契约；`python-v1-alignment.md` 覆盖 `/health`（TS · `gateway_ok`/`python_health`）、`/v1/*`（含 signals 单条、execution intents）、`POST /agent/invoke`（含 **`submit_backtest`**）  
- [x] **002 子规格**（信息→情报→信号）：`.specify/specs/002-information-intelligence-signal/`（`IntelligenceAssessment`、I2S 管道、`UnifiedSignalItem.intelligence_summary`）；与 001 M-SIG 契约并行维护  
- [x] `plan.md` §观测 指向 `permissions-matrix.md` 附录 A  
- [x] `research.md` R-02/R-04/R-05 关闭态与代码一致  
- [x] 特性包入口 [`README.md`](README.md) 与 [`specs/README.md`](../README.md) 互链完整  
- [x] `testing.md` §2 与现有 `tests/test_*` 路径一致  
- [x] `verify-us1.sh`：`/v1/signals` 在非空列表时校验 **`valid_to`**（与 `quickstart` / `traceability` FR-S1 一致）  

## PRD §5 ↔ v1 `UnifiedSignalItem`（盒 2 程序化追溯）

PRD：`docs/product/PRD-AlphaEngine.md` **§5**。OpenAPI：`contracts/schemas/openapi-ts.yaml` · **`UnifiedSignalItem`**（及 `GET /v1/signals?signal_id=`）。

| PRD §5 / 契约族（摘录） | 工程落地 | 备注 |
|-----------------|----------|------|
| `signal_id`（ULID） | `UnifiedSignalItem.signal_id`；库列 `public_signal_id`（`scored_signals` / `engine_signals`）；`GET /v1/signals?signal_id=` | Agent `search_signals` 同源 ULID |
| `schema_version` | 响应 envelope 根级 `schema_version`；条目中 **`contract_schema_version`** | 命名刻意区分 envelope vs 信号契约 |
| `type` | `listing_flow` / `listing_event` | 情报线 **Flow/Event** 与 PRD §3.2 全量 enum 的 **子集**；扩展走 backlog |
| `symbol` / `asset_id` | `symbol`、`asset_id` | |
| `direction` | `direction`（默认 `neutral` 等） | |
| `confidence` | `confidence` ∈ [0,1] | 由分数归一 |
| `horizon` | `horizon` | |
| `risk_level` | `risk_level` | |
| `features[]` | `features[]`（`name` / `version` / `value`） | |
| `evidence[]` | `evidence` | |
| `valid_from` / `valid_to` | `valid_from`；`valid_to`：`listing_flow` 为 `valid_from`+24h（UTC Z），不可解析或 `listing_event` 为 null | 见 `core/api/api_server.py` · `_valid_to_for_listing_flow` |
| `provenance` | `provenance`（JSON 对象） | |
| `intelligence_summary`（可选） | 002：`source_agreement`、`confidence`、`fact_refs` 子集；库行带 `intelligence_assessment_id` 时出现 | 非投资建议表述 |

**Harness（盒 3）**：示例夹具与可 POST 体见 **`harness/assurance/scenarios/`**（含 `examples/replay_trace_create.full.json`）；单测 **`tests/unit/test_harness_h2_trace.py`**。

## 发版前人工复查

- [ ] **G-01**：[**宪章/合规终审清单**](../../../docs/operations/CONSTITUTION-REVIEW-CHECKLIST.md) **表 A**（触碰执行/收益表述时含 **表 B**）；签批日期写入发版说明或本节脚注  
- [ ] **`constitution.md`** 全文与本次变更无未评审冲突（以清单勾选为**已覆盖**记录）  
- [x] PRD §9.3：`apps/web/src/App.tsx` 页脚披露 + 列表无收益承诺用语（与 `constitution.md` §3 一致）  
- [x] US-4：`live_trading_allowed()` 默认关闭；T-060 INTENT API（`test_execution_intent_t060.py`）

**版本**：3.1 · 2026-04-03（`PYTHON-PACKAGE-MAP`「契约与网关」；002 `quickstart` 0.4；余同 v3.0；G-01 仍待人工复查）
