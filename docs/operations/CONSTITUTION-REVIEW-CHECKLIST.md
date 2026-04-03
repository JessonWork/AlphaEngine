# Constitution / 合规终审清单（G-01）

> **目的**：把 [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md) 的 **法务 / TL 人工终审**落到可勾选、可留痕的一页纸。  
> **关联**：[`SPEC-SYNC.md`](../../.specify/specs/001-alphaflow-platform/SPEC-SYNC.md)「待人工复查」、[`PRD-AlphaEngine.md`](../product/PRD-AlphaEngine.md) §7～8。

**发布 / 对外可成交能力变更前**：建议至少完成**表 A**；若触碰执行、托管或对外收益表述，追加**表 B**。

---

## 表 A — 常规发版（最小集）

| # | 项 | 审查要点 | 通过 | 备注 / 跟踪单 |
|---|----|-----------|------|----------------|
| A1 | **Constitution §1～2** | 入口仍为 TS 网关；Agent 不覆盖事实门控；Execution 默认不托管 | [ ] | |
| A2 | **Constitution §3** | 密钥不入库明文；披露文案（Web/ Bot）仍可见；抓取 ToS | [ ] | |
| A3 | **PRD-AlphaEngine.md §3～4** | 本次变更未把 §4「未做」能力**冒充**为已交付对外承诺 | [ ] | |
| A4 | **对外 API / OpenAPI** | 破坏性变更已走版本或迁移说明；`schema_version` 约定未被静默打破 | [ ] | |
| A5 | **验收 INV** | 与 [`acceptance.md`](../../.specify/specs/001-alphaflow-platform/acceptance.md) **INV-1～4**无冲突（尤其浏览器密钥、Execution 默认关） | [ ] | |

**签批**

| 角色 | 姓名 | 日期 |
|------|------|------|
| Tech Lead | | |
| 产品 | | |
| 法务 / 合规（如需） | | |

---

## 表 B — 触碰执行、托管或投资表述时追加

| # | 项 | 审查要点 | 通过 | 备注 |
|---|----|-----------|------|------|
| B1 | **实盘 / 报单** | `live_trading_allowed()`、PRD §12、**G-07** 是否已单独立项；默认仍关 | [ ] | |
| B2 | **用户密钥** | 加密、轮换、审计字段是否与 [`EXECUTION-LAYER-DESIGN.md`](../architecture/EXECUTION-LAYER-DESIGN.md) 一致 | [ ] | |
| B3 | **收益 / 胜率** | 用户面无收益承诺；回测页有「历史不代表未来」类比披露 | [ ] | |

---

## 归档

- 完成表 A（及需要的表 B）后，可将本页 **导出 PDF 或粘贴会议纪要**，链接记入发版说明或 `SPEC-SYNC.md` 脚注日期。

**版本**：1.0 · 2026-04
