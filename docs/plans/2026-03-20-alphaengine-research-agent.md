# AlphaEngine 投研 Agent（Telegram `/research`）

> **Goal：** 在私聊中提供与推送主链路解耦的投研对话：只读库内交易所/链上信号 + 受控 HTTPS 抓取，输出带来源边界（非投资建议）。

**Architecture：** `research_agent.run_research_agent` 循环调用 OpenAI Chat Completions（`tools`）；工具实现在 `storage` 与 `fetch_document_url`（allowlist）。配额记在 `subscriber_research_daily`。

**Tech：** 现有 `httpx` + `OPENAI_*` 配置；模型可用 `OPENAI_RESEARCH_MODEL` 覆盖。

---

## 已实现范围（MVP）

- 命令：`/research …`（仅 `ChatType.PRIVATE`；须先 `/start`）；私聊**直发文字**与 `/research` 共用多轮 transcript（`/newchat` 清空）。
- 工具：`get_exchange_announcement_by_id`、`get_exchange_signal_by_id`、`get_scored_signal_by_id`、`search_exchange_announcements`、`search_exchange_signals`、`search_scored_signals`、`fetch_document_url`。
- 环境变量：见 `README.md` 表中 `SIGNALX_RESEARCH_*` 与 `OPENAI_RESEARCH_MODEL`。

## 刻意未做（后续）

- 群聊 @bot、语音、图片；持久化跨进程会话（当前仅内存、随进程清空）。
- 非 allowlist 任意爬网、下单/跟单。
