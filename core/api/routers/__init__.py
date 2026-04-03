"""FastAPI APIRouter 子模块（按域拆分，减轻 api_server 体量）。

- **`health`** — `/health`
- **`signals_feed`** — `/v1/announcements` … `/v1/signals*`
- **`strategies_backtests`** — `/v1/strategies*`, `/v1/backtests*`
- **`agent_invoke`** — `/agent/invoke`
- **`harness_verification`** — `/v1/harness/verification-traces*`
- **`execution_intents`** — `/v1/execution/intents*`
"""
