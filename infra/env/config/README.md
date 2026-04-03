# 运行时配置示例（可选 JSON）

本目录仅存 **可与仓库一起版本管理** 的示例文件；生产密钥与真实策略请放在安全位置，经环境变量 **`SIGNALX_ENGINE_CONFIG`** 等指向绝对路径。

| 文件 | 用途 |
|------|------|
| `signal_engine.example.json` | Signal Engine v1 权重与融合相关示例；复制后按需修改，再在 `.env` 中设置 `SIGNALX_ENGINE_CONFIG` |
| `smart_money_addresses.example.json` | 链上聪明钱地址列表示例（若按 Phase 2 方案落地） |

数据库路径、API Key、Bot Token 等仍通过项目根目录 **`.env`** 配置（参见根目录 `.env.example`）。
