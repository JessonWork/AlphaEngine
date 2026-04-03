"""
Harness 顶层包（与 `core` 并列安装）。

- **`harness.verification`** — H-2 留痕、`replay`/`simulation`/`risk_check` 的 **payload 约定**（API 与 `Storage` 共用；原 **`core/harness`** 已迁入此处）。
- **`harness.runtime`** — Agent、工具循环、`/agent/invoke` 相关编排。
- **`harness/assurance/scenarios/`** — Assurance 场景库与示例 JSON（物理目录，非 Python 子包「assurance」）。
"""
