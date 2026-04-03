"""User-facing copy: Chinese (zh) and English (en)."""
from __future__ import annotations

from datetime import datetime, timezone
from datetime import timezone as dt_timezone

from ..intelligence.normalization.models import EventType, ExchangeAnnouncement

# type ScoredSignal imported only for typing in formatters
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..analysis.signals.scoring import ScoredSignal


def normalize_locale(raw: str | None) -> str:
    s = (raw or "zh").strip().lower().replace("_", "-")
    if s in ("zh", "zh-cn", "chinese", "cn"):
        return "zh"
    if s in ("en", "en-us", "en-gb", "english"):
        return "en"
    return "zh"


_MSG = {
    "zh": {
        "cmd_start_already": (
            "你已在本渠道订阅 AlphaEngine 投递。有新交易所公告时会推送；链上即时依套餐与 /filter_chain。"
            "统一信号与更多能力见 Web/API；发送 /help 查看本对话内命令。"
        ),
        "cmd_start_welcome": (
            "订阅成功。本对话将接收**新入库**公告与（视套餐）链上类推送摘要；已存在 URL 不会重复推送。"
            "完整机会流与工具请用 Web/API；此处也可私聊发文字使用助手（若已配置）。"
            "发送 /help 查看命令；升级 Pro 可发 **/upgrade**；问题反馈私聊 **/feedback**。"
        ),
        "cmd_stop": "已取消订阅。",
        "cmd_recent_need_start": "请先发送 /start 订阅。",
        "cmd_research_need_start": "请先 /start 后再使用投研助手。",
        "cmd_feedback_private_only": "反馈请在**与本 Bot 的私聊**中发送 /feedback …",
        "cmd_feedback_need_start": "请先 /start 订阅后再使用 /feedback。",
        "cmd_feedback_usage": (
            "用法：/feedback 你的说明…\n\n"
            "可选首词分类（须带正文）：\n"
            "• miss_exchange — 漏所/某所公告未抓到\n"
            "• wrong_push — 误推或与原文不符\n"
            "• link_broken — 链接打不开\n"
            "• suggestion — 功能建议\n"
            "• other — 其它\n\n"
            "示例：/feedback miss_exchange OKX 某公告好像没入库\n\n"
            "说明：写入数据库供运营周会排查；非实时客服。"
        ),
        "cmd_feedback_tag_need_text": "分类词后请写上具体说明，例如：/feedback miss_exchange OKX …",
        "cmd_feedback_too_long": "正文过长，请缩短到约 3500 字以内再发。",
        "cmd_feedback_fail": "暂时无法保存反馈，请稍后重试。",
        "cmd_feedback_ok": "已记录，感谢反馈（编号 #{fid}）。",
        "cmd_research_private_only": "投研助手仅在私聊中可用，请打开与本 Bot 的一对一对话后发送 /research …",
        "cmd_research_disabled": (
            "投研助手未开启：请在 .env 设置 OPENAI_API_KEY，并确认 SIGNALX_RESEARCH_AGENT_ENABLED=1（默认开启）。"
        ),
        "cmd_research_usage": (
            "用法：/research 你的问题…\n"
            "示例：/research 过去24小时 Binance 有哪些 listing 公告要点？\n"
            "私聊里也可**直接发文字**继续同一话题（与 /research 共用会话，记最近若干轮）。\n"
            "清空记忆：/newchat\n"
            "说明：助手可检索本库公告与链上评分快照，并在允许清单内抓取官网 URL 做摘要；"
            "不构成投资建议；**每轮模型回复**计一次配额（UTC 日）。"
        ),
        "cmd_newchat_ok": "已清空与本助手的多轮对话记忆。仍可继续发 /research 或直接提问。",
        "cmd_research_quota": "今日投研次数已用完（{used}/{limit}，UTC 日）。升级 Pro 可提高配额。",
        "cmd_research_fail": "投研助手暂时无响应（API 故障或超时）。请稍后重试。",
        "cmd_recent_empty": "数据库里还没有公告记录。",
        "cmd_fallback_plain_text": (
            "未开启 **私聊 LLM**（需 OPENAI_API_KEY，且 SIGNALX_RESEARCH_AGENT_ENABLED=1、"
            "SIGNALX_LLM_PRIVATE_CHAT_ENABLED=1）。\n\n"
            "请用命令：/help、/start、/research …\n\n"
            "在**群组**里：隐私模式下普通消息常收不到；请私聊或用 `/命令@机器人用户名`。"
        ),
        "cmd_test_need_start": "请先发送 /start 订阅后再 /test。",
        "cmd_test_fail_tg_hint": (
            "若在用代理，可尝试 .env 中 TELEGRAM_HTTPX_TRUST_ENV=0"
        ),
        "cmd_test_ok": (
            "若已收到上一条与「现货上新」相同格式的消息，"
            "说明与调度任务相同的 send_message 链路正常。"
        ),
        "recent_header": "📌 最近已入库的公告（这些不会在之后再单独推送）：",
        "recent_footer": "之后只要有新公告入库，会第一时间推给你。",
        "ex_exchange": "交易所",
        "ex_asset": "资产",
        "ex_contract": "合约类型",
        "ex_time": "时间",
        "ex_footer": "尽早布局，行情不等人。",
        "ex_priority": "即时优先级：{tier}（S 最高；低档位仅日报/Webhook，不发本条即时）",
        "sig_token": "代币",
        "sig_chain": "链",
        "sig_address": "地址",
        "sig_score": "评分",
        "sig_liquidity": "流动性",
        "sig_vol24h": "24h 成交额",
        "sig_dex": "DEX",
        "sig_chart": "图表",
        "sig_footer": "抢先于 CEX。请自行调研（DYOR）。",
        "digest_title": "📅 AlphaEngine 日报",
        "digest_window": "窗口",
        "digest_section_ex": "【交易所公告】",
        "digest_section_ch": "【链上信号】",
        "digest_empty_ex": "（本窗口暂无新公告入库）",
        "digest_empty_ch": "（本窗口暂无新评分入库）",
        "digest_more_ex": "… 另有 {n} 条未展开，可发 /recent 查看近期摘要",
        "digest_more_ch": "… 另有 {n} 条未展开",
        "digest_footer": "实时推送关闭时仅本报；链上为高阶档位摘要。DYOR。",
        "cmd_help": (
            "📖 命令与说明\n\n"
            "/start — 订阅推送（仅 **新入库** URL 会实时推；历史见 /recent）\n"
            "/stop — 取消订阅\n"
            "/recent — 最近已入库公告摘要\n"
            "/research … — 投研助手（私聊；**与下文直接发文字共用会话**；须 OPENAI_API_KEY；有每日配额）\n"
            "/newchat — 清空与助手的**多轮对话记忆**（不断开 /start 订阅）\n"
            "/test — 测一条交易所格式推送（不入库）\n"
            "/status — 各数据源最近一次成功/错误（需已 /start）\n"
            "/feedback … — 私聊反馈漏所/误推/链接等（入库 SLI；配置管理员时可抄送）\n"
            "/settings — 当前套餐与过滤条件\n"
            "/upgrade — **付费升 Pro** 三步说明（省掉自己猜顺序）\n"
            "/pay — USDT 收款说明（OKX 等；需配置 SIGNALX_USDT_DEPOSIT_ADDRESS）\n"
            "/bind_wallet 0x…|clear — 绑定 **ERC20 付款钱包**（链上自动开通 Pro 时按 Transfer 的 from 匹配；须先 /start）\n"
            "/plan free|pro — 套餐：free 无链上 **即时** 推送；pro 可按档位接收链上即时（若配置 SIGNALX_ADMIN_CHAT_IDS 则仅管理员可设 pro）\n"
            "/locale zh|en|reset — 个人简报/模板语言（覆盖 BOT_LOCALE；reset 恢复默认）\n"
            "/cap N|off — 每日 **即时** 条数上限（UTC 日，0=关）；off=不限制\n"
            "/brief template|llm — template=跳过 LLM 只用模板；llm=跟随全局 TELEGRAM_PUSH_STYLE\n"
            "/digest_size short|standard|long — 日报 LLM/正文输入长度档位（standard=默认）\n"
            "/filter_exchanges all|Binance,OKX,… — 仅 **实时** 推送这些所（空或 all=全部）\n"
            "/filter_events all|spot_listing,… — 事件类型过滤（仅实时）\n"
            "/filter_chain S,A,B,C|all — pro 链上即时档位；默认 S,A；all=四档\n\n"
            "说明：**日报也会套用**你的 filter_exchanges、filter_events；链上段套用 filter_chain（未设置则用 DIGEST_CHAIN_TIERS）。链上即时仍依套餐与 filter_chain。\n"
            "即时 Telegram：仅 **INSTANT_EXCHANGE_TIERS / INSTANT_CHAIN_TIERS** 允许档会立刻推送；低档仍入库、Webhook、日报。\n"
            "静默：**.env QUIET_HOURS**（如 22-8）仅暂停 **Telegram 即时**，仍入库/Webhook。\n"
            "正文：设 **TELEGRAM_PUSH_STYLE=llm** 且配置 **OPENAI_API_KEY** 时，交所/链上即时与日报将经模型生成「简报+分析与观点」（非投顾；须含来源链接）。失败则回退模板。"
        ),
        "cmd_status_need_start": "请先 /start 后再查看状态。",
        "status_title": "📡 数据源状态",
        "status_intervals": "交易所任务：每 {ex} 分钟；链上任务：每 {ch} 分钟；模式：{mode}",
        "status_gecko": "GeckoTerminal 网络：{nets}",
        "status_row_ok": "• {source}：上次成功 {ok}",
        "status_row_err": "• {source}：上次成功 {ok} · 最近尝试 {run} · 错误 {err}",
        "status_stats_pair": " · 上轮 {raw} 条，新入库 {new}",
        "status_stats_raw": " · 上轮 {raw} 条",
        "status_stats_new": " · 新入库 {new}",
        "status_backoff_until": " · 退避至 {t}",
        "status_note": "尚无记录的来源表示首轮调度尚未写入或从未成功。",
        "cmd_settings_need_start": "请先 /start。",
        "cmd_settings_title": "⚙️ 当前设置",
        "cmd_settings_plan": "套餐：{plan}",
        "cmd_settings_filters": "过滤（仅影响实时）：\n{filters}",
        "cmd_settings_filters_empty": "（未设置过滤＝全部）",
        "cmd_filter_ex_usage": (
            "用法：/filter_exchanges all\n"
            "或：/filter_exchanges Binance,OKX,Bybit\n"
            "所名须与内置列表一致。"
        ),
        "cmd_filter_ev_usage": (
            "用法：/filter_events all\n"
            "或：/filter_events spot_listing,futures_listing\n"
            "可选：spot_listing, spot_delisting, futures_listing, futures_delisting"
        ),
        "cmd_filter_ch_usage": "用法：/filter_chain all 或 /filter_chain S,A",
        "cmd_filter_ok": "已更新。",
        "cmd_filter_bad_ex": "无法识别交易所名，请对照 /settings 或帮助中的列表。",
        "cmd_filter_bad_ev": "包含无效事件类型键。",
        "cmd_filter_bad_ch": "档位须为 S、A、B、C 或 all。",
        "cmd_plan_usage": "用法：/plan free 或 /plan pro",
        "cmd_plan_ok": "套餐已设为：{plan}",
        "cmd_plan_need_start": "请先 /start。",
        "cmd_plan_unknown": "套餐只能是 free 或 pro。",
        "cmd_plan_admin_only": "当前环境限制：仅管理员可将套餐设为 pro。",
        "cmd_pay_not_configured": (
            "当前未配置任何 USDT 收款展示地址。请在 .env 设置 "
            "<code>SIGNALX_USDT_DEPOSIT_ADDRESS</code>（EVM）和/或 "
            "<code>SIGNALX_PAY_USDT_SOLANA</code>、<code>SIGNALX_PAY_USDT_TON</code> 等。"
        ),
        "cmd_pay_network_unset": (
            "<i>未填写 SIGNALX_USDT_NETWORK — 请与 OKX（或收款平台）"
            "「充值 USDT」页所选<b>网络</b>一致后在 .env 中配置</i>"
        ),
        "cmd_pay_body": (
            "💳 <b>USDT 收款</b>（{provider}）\n\n"
            "<b>网络：</b>{network_line}\n\n"
            "<b>地址（请整段复制）：</b>\n<pre>{address}</pre>\n\n"
            "{footer}"
        ),
        "cmd_pay_head": (
            "💳 <b>USDT 收款</b>（{provider}）\n\n"
            "请选择与 OKX / 钱包 <b>完全一致</b>的网络；错链可能丢币。"
        ),
        "cmd_pay_note_network_hint": "<b>备注：</b>{hint}",
        "cmd_pay_line_evm": "<b>以太坊 ERC20 USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_polygon": "<b>Polygon USDT</b>（与上方以太坊地址相同时）\n<pre>{addr}</pre>",
        "cmd_pay_line_solana": "<b>Solana USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_ton": "<b>TON USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_tron": "<b>TRON TRC20 USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_footer": (
            "若已开启链上监听：请先 <b>/bind_wallet</b> 绑定你的 <b>以太坊 0x</b> 付款地址，"
            "再用该地址向 <b>以太坊 ERC20</b> 一栏地址转 USDT，达到门槛且确认数足够后会自动开通 Pro。\n"
            "OKX 充值 API 成功时也会按流水匹配绑定的地址。\n"
            "<b>Solana / TON / Polygon</b>：/pay 仅作展示；自动开通是否覆盖这些链取决于后台配置与 OKX 返回字段，"
            "不熟请转账后联系管理员核对。\n"
            "未开启监听时：转账后请在本对话中联系管理员并附上凭证。\n"
            "<b>注意：</b>网络必须与平台充值页一致，<b>错链可能导致资产丢失</b>。"
        ),
        "cmd_settings_pay_wallet": "付款钱包（链上匹配）：{wallet}",
        "cmd_bind_wallet_need_start": "请先 /start 后再绑定钱包。",
        "cmd_bind_wallet_usage": (
            "用法：/bind_wallet 0x你的以太坊地址\n"
            "须与你在钱包里 **转出 USDT（ERC20）** 的地址一致，系统才能按链上记录自动开通 Pro。\n"
            "清除绑定：/bind_wallet clear\n\n"
            "（监听需服务器配置 SIGNALX_PAYMENT_WATCH=1 与 SIGNALX_ETH_RPC_URL；"
            "充值地址须为 **0x** 格式的 ERC20 地址。）"
        ),
        "cmd_bind_wallet_ok": "已绑定付款钱包：{wallet}",
        "cmd_bind_wallet_cleared": "已清除付款钱包绑定。",
        "cmd_bind_wallet_bad": "地址须为 0x + 40 位十六进制（以太坊主网常用格式）。",
        "cmd_bind_wallet_in_use": "该地址已被其他用户绑定，请换用另一个付款地址或联系管理员。",
        "cmd_bind_wallet_db": "绑定失败，请稍后再试。",
        "cmd_upgrade_need_start": "请先 /start，再发 /upgrade。",
        "cmd_upgrade": (
            "🚀 **付费升 Pro（最短步骤）**\n\n"
            "共用充值地址时，系统必须知道「哪张钱包在付款」，所以要先绑钱包——看起来多一步，是为了能自动对上账。\n\n"
            "1️⃣ **/bind_wallet 0x你的以太坊地址**\n"
            "　必须与转出 USDT 的钱包一致（解绑：/bind_wallet clear）\n\n"
            "2️⃣ **/pay**\n"
            "　按显示的网络与地址，用第 1 步的钱包完成转账\n\n"
            "3️⃣ **等待**\n"
            "　若服务器已开链上/OKX 监听，到账达标后会自动升为 Pro 并私信你；也可联系管理员手动 /plan pro。\n\n"
            "──\n"
            "**推送**与**套餐**是两件事：/start 只决定收不收推送；Pro 决定链上即时等权限。\n"
            "当前自动对账仅匹配 **0x** 以太坊地址；若你用 **Tron TRC20（T 开头）** 收款，自动开通需另做适配或改用 ERC20。"
        ),
        "cmd_settings_locale": "语言（简报/模板）：{locale}",
        "cmd_locale_usage": "用法：/locale zh 或 /locale en；/locale reset 恢复为 BOT_LOCALE。",
        "cmd_locale_ok": "语言已设为：{locale}",
        "cmd_locale_reset": "已恢复为默认语言（与 BOT_LOCALE 一致）。",
        "cmd_locale_unknown": "仅支持 zh、en 或 reset。",
        "cmd_cap_usage": "用法：/cap 30（每天最多 30 条即时）或 /cap off（不限制）。",
        "cmd_cap_bad": "请给 1–5000 的整数，或 off。",
        "cmd_cap_ok": "已更新每日即时上限。",
        "cmd_brief_usage": "用法：/brief template（仅模板）或 /brief llm（跟随全局简报设置）。",
        "cmd_brief_bad": "请使用 template 或 llm。",
        "cmd_brief_ok": "已更新简报偏好。",
        "cmd_digest_size_usage": "用法：/digest_size short | standard | long",
        "cmd_digest_size_bad": "仅支持 short、standard、long。",
        "cmd_digest_size_ok": "已设日报长度为：{size}",
    },
    "en": {
        "cmd_start_already": (
            "You're subscribed to AlphaEngine on this channel. Exchange alerts follow your filters; "
            "on-chain instant depends on plan and /filter_chain. "
            "Use Web/API for unified signals; send /help for chat commands."
        ),
        "cmd_start_welcome": (
            "Subscribed. This chat receives **newly saved** exchange alerts and (by plan) on-chain digests; existing URLs won't repeat. "
            "Use Web/API for the full signal surface; plain-text here can use the assistant when configured. "
            "Send /help for commands; **/upgrade** for Pro; **/feedback** in private for ops review."
        ),
        "cmd_stop": "You've been unsubscribed.",
        "cmd_recent_need_start": "Send /start to subscribe first.",
        "cmd_research_need_start": "Send /start before using the research assistant.",
        "cmd_feedback_private_only": "Use /feedback in a **private** chat with this bot.",
        "cmd_feedback_need_start": "Send /start to subscribe before /feedback.",
        "cmd_feedback_usage": (
            "Usage: /feedback your message…\n\n"
            "Optional first token (must include details after it):\n"
            "• miss_exchange — missed listing on an exchange\n"
            "• wrong_push — incorrect alert vs source\n"
            "• link_broken — link won't open\n"
            "• suggestion — product suggestion\n"
            "• other — misc\n\n"
            "Example: /feedback miss_exchange OKX listing not in DB\n\n"
            "Stored for weekly ops review; not live support."
        ),
        "cmd_feedback_tag_need_text": "Add details after the tag, e.g. /feedback miss_exchange OKX …",
        "cmd_feedback_too_long": "Message too long; please stay under ~3500 characters.",
        "cmd_feedback_fail": "Couldn't save feedback right now; try again later.",
        "cmd_feedback_ok": "Thanks—recorded as #{fid}.",
        "cmd_research_private_only": "Research assistant works in private chat only. Open a 1:1 chat with this bot and send /research …",
        "cmd_research_disabled": (
            "Research assistant is off: set OPENAI_API_KEY and keep SIGNALX_RESEARCH_AGENT_ENABLED=1 (default on)."
        ),
        "cmd_research_usage": (
            "Usage: /research your question…\n"
            "Example: /research Summarize Binance spot listings in the DB from the last 24h.\n"
            "In private chat you can also **send plain text** to continue the same thread (recent turns kept).\n"
            "Clear memory: /newchat\n"
            "Each **model reply** counts toward your daily quota (UTC day). Not investment advice."
        ),
        "cmd_newchat_ok": "Cleared multi-turn chat memory with the assistant. You can use /research or just type your next question.",
        "cmd_research_quota": "Daily research quota reached ({used}/{limit}, UTC day). Pro has a higher limit.",
        "cmd_research_fail": "Research assistant failed (API error or timeout). Try again later.",
        "cmd_recent_empty": "No announcements in the database yet.",
        "cmd_fallback_plain_text": (
            "Private LLM chat is **off** (needs OPENAI_API_KEY; "
            "SIGNALX_RESEARCH_AGENT_ENABLED=1; SIGNALX_LLM_PRIVATE_CHAT_ENABLED=1).\n\n"
            "Use commands: /help, /start, /research …\n\n"
            "In **groups**, privacy mode often blocks normal messages—DM the bot or use `/cmd@BotName`."
        ),
        "cmd_test_need_start": "Send /start before /test.",
        "cmd_test_fail_tg_hint": (
            "If you use a proxy, try TELEGRAM_HTTPX_TRUST_ENV=0 in .env."
        ),
        "cmd_test_ok": (
            "If you received the listing-style message above, "
            "the same send_message path as the scheduler is working."
        ),
        "recent_header": (
            "📌 Recent announcements saved (these won't be pushed again individually):"
        ),
        "recent_footer": "You'll be notified as soon as new announcements are saved.",
        "ex_exchange": "Exchange",
        "ex_asset": "Asset",
        "ex_contract": "Contract",
        "ex_time": "Time",
        "ex_footer": "Be early. Markets move fast.",
        "ex_priority": "Instant priority: {tier} (S highest; lower tiers → digest/webhook only)",
        "sig_token": "Token",
        "sig_chain": "Chain",
        "sig_address": "Address",
        "sig_score": "Score",
        "sig_liquidity": "Liquidity",
        "sig_vol24h": "Vol 24h",
        "sig_dex": "DEX",
        "sig_chart": "Chart",
        "sig_footer": "Alpha before CEX. DYOR.",
        "digest_title": "📅 AlphaEngine Daily Digest",
        "digest_window": "Window",
        "digest_section_ex": "【Exchange】",
        "digest_section_ch": "【On-chain】",
        "digest_empty_ex": "(No new exchange announcements in this window.)",
        "digest_empty_ch": "(No new scored on-chain rows in this window.)",
        "digest_more_ex": "… {n} more not shown; use /recent for a short summary.",
        "digest_more_ch": "… {n} more on-chain rows not shown",
        "digest_footer": "Digest-only mode sends this summary; on-chain lines are tier-filtered. DYOR.",
        "cmd_help": (
            "📖 Commands\n\n"
            "/start — Subscribe (only **newly saved** URLs are pushed live; use /recent for history)\n"
            "/stop — Unsubscribe\n"
            "/recent — Recent saved announcements\n"
            "/research … — Research assistant (private; **same thread as plain-text messages**; OPENAI_API_KEY; daily quota)\n"
            "/newchat — Clear multi-turn **chat memory** (subscription unchanged)\n"
            "/test — Test listing-style push (not saved)\n"
            "/status — Last ok/error per data source (requires /start)\n"
            "/feedback … — Private: missed exchange, wrong push, bad links… (stored for SLI; optional admin copy)\n"
            "/settings — Plan and filters\n"
            "/upgrade — **Paid Pro** in 3 short steps (recommended)\n"
            "/pay — USDT payment details (requires SIGNALX_USDT_DEPOSIT_ADDRESS)\n"
            "/bind_wallet 0x…|clear — bind **ERC20 payer wallet** (auto-pro matches Transfer `from`; /start first)\n"
            "/plan free|pro — free: **no instant on-chain**; pro: tiers per /filter_chain (if SIGNALX_ADMIN_CHAT_IDS set, only admins may choose pro)\n"
            "/locale zh|en|reset — Briefing/template language (overrides BOT_LOCALE; reset = default)\n"
            "/cap N|off — Max **instant** pushes per UTC day; off = unlimited\n"
            "/brief template|llm — template = skip LLM; llm = follow TELEGRAM_PUSH_STYLE\n"
            "/digest_size short|standard|long — Digest LLM input length tier\n"
            "/filter_exchanges all|Binance,OKX,... — realtime exchange filter\n"
            "/filter_events all|spot_listing,... — event-type filter (realtime only)\n"
            "/filter_chain S,A,B,C|all — pro on-chain instant tiers; default S,A; all=four tiers\n\n"
            "Note: **Digest also applies** your exchange/event filters; the on-chain section uses /filter_chain "
            "(or DIGEST_CHAIN_TIERS if unset). On-chain *instant* still depends on plan + /filter_chain.\n"
            "Telegram instant: only tiers allowed by **INSTANT_EXCHANGE_TIERS** / **INSTANT_CHAIN_TIERS**; "
            "lower tiers still hit DB, webhook, digest.\n"
            "Quiet: **QUIET_HOURS** in .env (e.g. 22-8) pauses **Telegram instant** only; DB/webhook still run.\n"
            "Body: **TELEGRAM_PUSH_STYLE=llm** + **OPENAI_API_KEY** → LLM briefing + analysis (not advice; must keep source URLs). Fallback on error."
        ),
        "cmd_status_need_start": "Send /start first to view status.",
        "status_title": "📡 Data source status",
        "status_intervals": "Exchange job: every {ex} min; chain job: every {ch} min; mode: {mode}",
        "status_gecko": "GeckoTerminal networks: {nets}",
        "status_row_ok": "• {source}: last ok {ok}",
        "status_row_err": "• {source}: last ok {ok} · last attempt {run} · error {err}",
        "status_stats_pair": " · last run {raw} raw, {new} new in DB",
        "status_stats_raw": " · last run {raw} raw items",
        "status_stats_new": " · {new} new announcements saved",
        "status_backoff_until": " · backoff until {t}",
        "status_note": "Missing entries mean no successful run recorded yet.",
        "cmd_settings_need_start": "Send /start first.",
        "cmd_settings_title": "⚙️ Your settings",
        "cmd_settings_plan": "Plan: {plan}",
        "cmd_settings_filters": "Filters (realtime only):\n{filters}",
        "cmd_settings_filters_empty": "(no filters = everything)",
        "cmd_filter_ex_usage": (
            "Usage: /filter_exchanges all\n"
            "or: /filter_exchanges Binance,OKX,Bybit\n"
            "Names must match the built-in list."
        ),
        "cmd_filter_ev_usage": (
            "Usage: /filter_events all\n"
            "or: /filter_events spot_listing,futures_listing\n"
            "Allowed: spot_listing, spot_delisting, futures_listing, futures_delisting"
        ),
        "cmd_filter_ch_usage": "Usage: /filter_chain all or /filter_chain S,A",
        "cmd_filter_ok": "Updated.",
        "cmd_filter_bad_ex": "Unknown exchange name(s).",
        "cmd_filter_bad_ev": "Invalid event type key(s).",
        "cmd_filter_bad_ch": "Tiers must be S, A, B, C, or all.",
        "cmd_plan_usage": "Usage: /plan free or /plan pro",
        "cmd_plan_ok": "Plan set to: {plan}",
        "cmd_plan_need_start": "Send /start first.",
        "cmd_plan_unknown": "Plan must be free or pro.",
        "cmd_plan_admin_only": "Pro is restricted to admin chat IDs in this deployment.",
        "cmd_pay_not_configured": (
            "No USDT deposit addresses are configured. Set "
            "<code>SIGNALX_USDT_DEPOSIT_ADDRESS</code> (EVM) and/or "
            "<code>SIGNALX_PAY_USDT_SOLANA</code>, <code>SIGNALX_PAY_USDT_TON</code>, etc. in .env."
        ),
        "cmd_pay_network_unset": (
            "<i>SIGNALX_USDT_NETWORK is unset — set it to match the <b>network</b> "
            "shown on your exchange’s USDT deposit page (e.g. OKX).</i>"
        ),
        "cmd_pay_body": (
            "💳 <b>USDT deposit</b> ({provider})\n\n"
            "<b>Network:</b> {network_line}\n\n"
            "<b>Address (copy as a whole):</b>\n<pre>{address}</pre>\n\n"
            "{footer}"
        ),
        "cmd_pay_head": (
            "💳 <b>USDT deposit</b> ({provider})\n\n"
            "Pick the <b>exact</b> network shown in your exchange/wallet; wrong chain can lose funds."
        ),
        "cmd_pay_note_network_hint": "<b>Note:</b> {hint}",
        "cmd_pay_line_evm": "<b>Ethereum ERC20 USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_polygon": "<b>Polygon USDT</b> (same address as Ethereum when applicable)\n<pre>{addr}</pre>",
        "cmd_pay_line_solana": "<b>Solana USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_ton": "<b>TON USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_line_tron": "<b>TRON TRC20 USDT</b>\n<pre>{addr}</pre>",
        "cmd_pay_footer": (
            "If on-chain watcher is enabled: run <b>/bind_wallet</b> with your <b>Ethereum 0x</b> payer, "
            "then send USDT to the <b>Ethereum ERC20</b> line above. Auto-Pro applies after min + confirmations.\n"
            "OKX deposit polling can also match bound addresses when the API exposes them.\n"
            "<b>Solana / TON / Polygon</b>: shown for convenience; auto-credit depends on deployment and OKX fields—"
            "ask the admin if unsure.\n"
            "If watcher is off: send proof in this chat after paying.\n"
            "<b>Important:</b> Network must match the exchange deposit page."
        ),
        "cmd_settings_pay_wallet": "Payer wallet (on-chain match): {wallet}",
        "cmd_bind_wallet_need_start": "Send /start before binding a wallet.",
        "cmd_bind_wallet_usage": (
            "Usage: /bind_wallet 0xYourEthereumAddress\n"
            "Must match the wallet you **send ERC20 USDT from**.\n"
            "Clear binding: /bind_wallet clear\n\n"
            "(Watcher needs SIGNALX_PAYMENT_WATCH=1 and SIGNALX_ETH_RPC_URL; "
            "deposit address must be a **0x** ERC20 address.)"
        ),
        "cmd_bind_wallet_ok": "Bound payer wallet: {wallet}",
        "cmd_bind_wallet_cleared": "Cleared payer wallet binding.",
        "cmd_bind_wallet_bad": "Address must be 0x + 40 hex chars.",
        "cmd_bind_wallet_in_use": "That address is already bound to another user.",
        "cmd_bind_wallet_db": "Binding failed. Try again later.",
        "cmd_upgrade_need_start": "Send /start first, then /upgrade.",
        "cmd_upgrade": (
            "🚀 **Upgrade to Pro (shortest path)**\n\n"
            "With a **shared** deposit address, we must know **which wallet pays**, so binding is one extra step — "
            "that’s how auto-matching works.\n\n"
            "1️⃣ **/bind_wallet 0xYourEthereumAddress**\n"
            "　Must match the wallet you send USDT **from** (clear: /bind_wallet clear)\n\n"
            "2️⃣ **/pay**\n"
            "　Copy network + address; pay from the wallet in step 1\n\n"
            "3️⃣ **Wait**\n"
            "　If on-chain or OKX watcher is enabled, we’ll set Pro and DM you when it clears; "
            "or ask an admin for /plan pro.\n\n"
            "──\n"
            "**Pushes** vs **plan**: /start only controls alerts; Pro controls on-chain instant tiers.\n"
            "Auto-match is **0x / Ethereum** today. **Tron TRC20 (T…)** needs extra work or use ERC20."
        ),
        "cmd_settings_locale": "Language (briefing/template): {locale}",
        "cmd_locale_usage": "Usage: /locale zh | /locale en | /locale reset (reset = BOT_LOCALE).",
        "cmd_locale_ok": "Language set to: {locale}",
        "cmd_locale_reset": "Reverted to default language (BOT_LOCALE).",
        "cmd_locale_unknown": "Only zh, en, or reset.",
        "cmd_cap_usage": "Usage: /cap 30 (max instant/day) or /cap off (unlimited).",
        "cmd_cap_bad": "Use 1–5000 or off.",
        "cmd_cap_ok": "Daily instant cap updated.",
        "cmd_brief_usage": "Usage: /brief template or /brief llm",
        "cmd_brief_bad": "Use template or llm.",
        "cmd_brief_ok": "Briefing preference updated.",
        "cmd_digest_size_usage": "Usage: /digest_size short | standard | long",
        "cmd_digest_size_bad": "Only short, standard, or long.",
        "cmd_digest_size_ok": "Digest length set to: {size}",
    },
}

_STATUS_ORDER = [
    "Binance",
    "OKX",
    "Bybit",
    "Bitget",
    "Gate.io",
    "Huobi",
    "GeckoTerminal",
    "ApifyX",
]

_EVENT_ALERT = {
    "zh": {
        EventType.SPOT_LISTING: "[新现货上线]",
        EventType.SPOT_DELISTING: "[现货下架]",
        EventType.FUTURES_LISTING: "[新合约上线]",
        EventType.FUTURES_DELISTING: "[合约下架]",
    },
    "en": {
        EventType.SPOT_LISTING: "[NEW SPOT LISTING]",
        EventType.SPOT_DELISTING: "[SPOT DELISTING]",
        EventType.FUTURES_LISTING: "[NEW FUTURES LISTING]",
        EventType.FUTURES_DELISTING: "[FUTURES DELISTING]",
    },
}

_EVENT_DIGEST = {
    "zh": {
        "spot_listing": "现货上新",
        "spot_delisting": "现货下架",
        "futures_listing": "合约上新",
        "futures_delisting": "合约下架",
    },
    "en": {
        "spot_listing": "Spot listing",
        "spot_delisting": "Spot delisting",
        "futures_listing": "Futures listing",
        "futures_delisting": "Futures delisting",
    },
}


def t(locale: str, key: str, **fmt: object) -> str:
    loc = normalize_locale(locale)
    s = _MSG[loc].get(key) or _MSG["en"].get(key, key)
    return s.format(**fmt) if fmt else s


def _status_backoff_suffix(loc: str, entry: dict) -> str:
    bu = entry.get("backoff_until")
    if not bu:
        return ""
    try:
        raw = str(bu).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= dt.astimezone(timezone.utc):
            return ""
    except Exception:
        return ""
    return t(loc, "status_backoff_until", t=str(bu))


def _status_fetch_stats(loc: str, entry: dict) -> str:
    li = entry.get("last_items")
    ln = entry.get("last_new")
    if isinstance(li, int) and isinstance(ln, int):
        return t(loc, "status_stats_pair", raw=li, new=ln)
    if isinstance(li, int):
        return t(loc, "status_stats_raw", raw=li)
    if isinstance(ln, int):
        return t(loc, "status_stats_new", new=ln)
    return ""


def format_status_text(
    health: dict,
    *,
    scrape_min: int,
    chain_min: int,
    alert_mode: str,
    gecko_networks: list[str],
    locale: str,
) -> str:
    loc = normalize_locale(locale)
    nets = ", ".join(gecko_networks) if gecko_networks else "—"
    lines = [
        t(loc, "status_title"),
        t(loc, "status_intervals", ex=scrape_min, ch=chain_min, mode=alert_mode),
        t(loc, "status_gecko", nets=nets),
        "",
    ]
    h = health if isinstance(health, dict) else {}
    for src in _STATUS_ORDER:
        entry = h.get(src)
        if not isinstance(entry, dict):
            entry = {}
        ok_at = entry.get("last_ok_at") or "—"
        run_at = entry.get("last_run_at") or "—"
        err = entry.get("last_error")
        stats = _status_fetch_stats(loc, entry)
        if err:
            bo = _status_backoff_suffix(loc, entry)
            lines.append(
                t(
                    loc,
                    "status_row_err",
                    source=src,
                    ok=ok_at,
                    run=run_at,
                    err=str(err)[:180],
                )
                + bo
            )
        else:
            lines.append(t(loc, "status_row_ok", source=src, ok=ok_at) + stats)
    lines.extend(["", t(loc, "status_note")])
    return "\n".join(lines)


def format_exchange_alert(
    ann: ExchangeAnnouncement,
    locale: str,
    *,
    priority_tier: str | None = None,
) -> str:
    loc = normalize_locale(locale)
    tstamp = ann.published_at.replace("T", " ").replace("Z", " UTC")[:19]
    label = _EVENT_ALERT[loc].get(ann.event_type, _EVENT_ALERT["en"].get(ann.event_type, "[ALERT]"))
    L = _MSG[loc]
    asset = ann.token or ann.symbol or "—"
    lines: list[str] = [label, ""]
    if priority_tier:
        pt = str(priority_tier).strip().upper()[:1]
        if pt in ("S", "A", "B", "C"):
            lines.append(t(loc, "ex_priority", tier=pt))
            lines.append("")
    lines.append(f"{L['ex_exchange']}: {ann.exchange}")
    lines.append(f"{L['ex_asset']}: {asset}")
    if ann.contract_type:
        lines.append(f"{L['ex_contract']}: {ann.contract_type}")
    lines.extend(
        [
            f"{L['ex_time']}: {tstamp}",
            "",
            L["ex_footer"],
        ]
    )
    return "\n".join(lines)


def format_chain_signal_alert(signal: "ScoredSignal", locale: str) -> str:
    loc = normalize_locale(locale)
    L = _MSG[loc]
    tier = signal.tier.value
    symbol = signal.symbol or "—"
    chain = signal.chain
    addr = signal.token_address or ""
    if len(addr) > 20:
        addr_display = f"{addr[:10]}...{addr[-6:]}"
    else:
        addr_display = addr or "—"

    header = f"[CHAIN SIGNAL {tier}]" if loc == "en" else f"[链上信号 {tier}]"
    lines = [
        header,
        "",
        f"{L['sig_token']}: {symbol}",
        f"{L['sig_chain']}: {chain}",
        f"{L['sig_address']}: {addr_display}",
        (
            f"{L['sig_score']}: {signal.total_score:.1f} "
            f"(Chain {signal.chain_score:.0f} | X {signal.x_score:.0f} | CEX {signal.exchange_score:.0f})"
        ),
    ]
    if signal.chain_signal:
        cs = signal.chain_signal
        lines.append(f"{L['sig_liquidity']}: ${cs.initial_liquidity_usd:,.0f}")
        if cs.volume_24h_usd > 0:
            lines.append(f"{L['sig_vol24h']}: ${cs.volume_24h_usd:,.0f}")
        if cs.dex:
            lines.append(f"{L['sig_dex']}: {cs.dex}")
    if signal.dex_url:
        lines.append(f"{L['sig_chart']}: {signal.dex_url}")
    lines.extend(["-" * 20, L["sig_footer"]])
    return "\n".join(lines)


def format_recent_list_digest(rows: list, limit: int, locale: str) -> str:
    loc = normalize_locale(locale)
    if not rows:
        return ""
    L = _MSG[loc]
    lines = [L["recent_header"], ""]
    for r in rows[:limit]:
        d = dict(r) if not isinstance(r, dict) else r
        asset = d.get("token") or d.get("symbol") or "—"
        exch = d.get("exchange", "—")
        url = d.get("url", "")
        lines.append(f"• [{exch}] {asset}\n  {url}")
    lines.extend(["", L["recent_footer"]])
    return "\n".join(lines)


def format_daily_digest(
    announcements: list[dict],
    scored_rows: list[dict],
    *,
    period_start,
    period_end,
    timezone_name: str,
    max_exch: int,
    max_chain: int,
    locale: str,
) -> str:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    loc = normalize_locale(locale)
    L = _MSG[loc]
    ED = _EVENT_DIGEST[loc]
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        tz = dt_timezone.utc
    ps = period_start.astimezone(tz).strftime("%Y-%m-%d %H:%M")
    pe = period_end.astimezone(tz).strftime("%Y-%m-%d %H:%M")
    lines = [
        L["digest_title"],
        f"{L['digest_window']}: {ps} → {pe} ({timezone_name})",
        "",
    ]

    lines.append(L["digest_section_ex"])
    if not announcements:
        lines.append(L["digest_empty_ex"])
    else:
        n = len(announcements)
        for r in announcements[:max_exch]:
            et_key = r.get("event_type") or ""
            et = ED.get(et_key, et_key)
            ex = r.get("exchange", "—")
            asset = r.get("token") or r.get("symbol") or "—"
            title = (r.get("raw_title") or "")[:80]
            lines.append(f"• [{ex}] {et} {asset} — {title}")
        if n > max_exch:
            lines.append(L["digest_more_ex"].format(n=n - max_exch))

    lines.extend(["", L["digest_section_ch"]])
    if not scored_rows:
        lines.append(L["digest_empty_ch"])
    else:
        n = len(scored_rows)
        for r in scored_rows[:max_chain]:
            tier = r.get("tier", "?")
            sym = r.get("symbol") or "—"
            ch = r.get("chain", "—")
            score = r.get("total_score")
            sc = f"{float(score):.1f}" if score is not None else "—"
            du = r.get("dex_url") or ""
            line = f"• [{tier}] {sym} @ {ch}  score={sc}"
            if du:
                line += f"\n  {du}"
            lines.append(line)
        if n > max_chain:
            lines.append(L["digest_more_ch"].format(n=n - max_chain))

    lines.extend(["", "---", L["digest_footer"]])
    return "\n".join(lines)
