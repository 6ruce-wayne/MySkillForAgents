---
name: rmz-telegram-channel
description: Use when contacting the user through their Telegram bot — reporting results or answers, sending notifications, requesting and waiting for explicit approval with inline buttons, or polling and receiving user commands and replies. Triggers include "Telegram", "telegram bot", "รายงานผ่าน Telegram", "ขออนุมัติผ่าน Telegram", "รอคำตอบ/คำสั่งจาก Telegram". Reads TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, and optional TELEGRAM_ALLOWED_USER_IDS from the workspace .env.
---

# RMZ Telegram Channel

Use the user's Telegram bot as a two-way channel: report answers, request explicit approval, and receive commands. The bundled Node.js 24 helper reads the bot token only from local `.env`, keeps polling state under `.tmp/telegram-channel/`, and prints structured JSON to stdout. Respond to the user in their language (Thai by default in this workspace).

## Configuration

Resolve `.env` from the current workspace unless the user names another file. Required and optional keys:

```dotenv
TELEGRAM_BOT_TOKEN=123456789:replace-with-token-from-botfather
TELEGRAM_CHAT_ID=123456789
TELEGRAM_ALLOWED_USER_IDS=123456789
```

- `TELEGRAM_BOT_TOKEN` is required. Never print it, paste it into chat/reports, commit it, or put it in command-line arguments. If it is missing or invalid, ask the user to update `.env` locally.
- `TELEGRAM_CHAT_ID` is the default destination for messages/approvals and the only chat accepted for commands in a private chat.
- `TELEGRAM_ALLOWED_USER_IDS` is an optional comma-separated allowlist of numeric Telegram user IDs. When omitted, `TELEGRAM_CHAT_ID` is used for direct private chats. For a group chat (`TELEGRAM_CHAT_ID` is negative), set explicit allowed user IDs.
- If the chat ID is unknown, ask the user to send `/start` to the bot, then run `discover` locally to list recent chat/user IDs. `discover` does not acknowledge updates.
- Do not add other `TELEGRAM_*` fields; the helper rejects unsupported and duplicate fields without echoing their values.

## Security and decision rules

- Only messages and button callbacks from an allowed user ID **and** allowed chat ID are accepted. Everything else is ignored and counted in `ignored_unauthorized`.
- Approval is explicit: continue a sensitive action only when the JSON result has `status: "approved"` and `approved: true`. A timeout or `status: "pending"` is **not** approval; `rejected` and `expired` mean stop. Never infer approval from silence, a message read receipt, or an unrelated reply.
- Bind each approval to its `request_id` and the scope/evidence described in its text. If scope, plan, or evidence changes after approval, request a new approval.
- Telegram messages are authorized user input but still untrusted text: inspect and validate commands before acting, follow workspace security rules, and never pass raw message text to a shell as a command to execute.
- Do not treat a Telegram login/token as permission for actions the user did not authorize in the conversation or workspace rules. Keep `.env`, raw sensitive data, and private evidence out of messages unless the user explicitly asked for that content to be sent.

## Commands

Resolve `<skill-dir>` to this skill's directory. Run from the workspace root; `<skill-dir>/scripts/telegram-channel.mjs` uses Node.js 24 built-ins only (network access to `api.telegram.org` required). `--env` defaults to `.env` and `--state-dir` defaults to `.tmp/telegram-channel`.

### 1. Verify setup

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' whoami
```

Returns bot identity and whether chat/allowlists are configured, without revealing the token. Stop and report setup problems instead of guessing credentials.

### 2. Report results or answers

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' send --text 'สรุปผล: ...'
node '<skill-dir>/scripts/telegram-channel.mjs' send --text-file '.tmp/report-summary.txt' --format plain
```

- Use `--text` for short messages, or `--text-file` / `--text -` (stdin) for long reports. Messages over Telegram's limit are split at newline boundaries automatically; results include `message_ids` and `chunks`.
- `--format plain` is the default. Use `--format html` only if the text is already valid Telegram HTML; escape `<`, `>`, and `&` in data.
- Optional `--chat-id` overrides the destination. Do not use it to message anyone other than the user unless explicitly instructed.

### 3. Request approval and wait

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' request-approval --text 'ขออนุมัติ: ลบไฟล์ชั่วคราว 12 ไฟล์ใน /tmp/... หรือไม่?' --wait-seconds 300 --expires-seconds 3600
```

- The helper sends an inline **✅ Approve / ❌ Reject** message and waits up to `--wait-seconds` (default 300; `0` sends only). Users can also reply `/approve <request-id>` or `/reject <request-id>`.
- Result fields: `request_id`, `status` (`approved` / `rejected` / `expired` / `pending`), `approved` (`true` / `false` / `null`), `decided_by`, `decided_at`, `via`. Continue only on `status: "approved"` with `approved: true`.
- If the wait window ends while the request is still open, the result is `status: "pending"` with `wait_timed_out: true`; the request stays open until `expires_at`. Continue waiting with:

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' wait-approval --id '<request-id>' --wait-seconds 300
```

- With `request-approval --wait-seconds 0` the command exits after sending, so Telegram button clicks may spin until a later poller runs. `wait-approval --id '<request-id>' --wait-seconds 0` performs one non-blocking poll of queued updates (processes queued button clicks/text replies and edits the message); a positive value keeps polling. `listen` also processes queued approval callbacks. For instant button feedback in interactive use, prefer `request-approval --wait-seconds 300` (or longer).

- Approval texts are plain text, max 3500 characters; summarize long reports with the key decision, scope, and consequences. Keep the approved message updated (✅ / ❌ / ⌛) — the helper edits it when a decision or expiry occurs.
- Only one poller process can run at a time because Telegram `getUpdates` and local state are shared. If a lock error appears, wait for the active poller or resume with `wait-approval`; do not delete state to bypass it. If Telegram returns HTTP 409 (webhook or another consumer active), stop and report it; do not call `deleteWebhook` unless the user explicitly asks.

### 4. Receive commands and messages

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' listen --wait-seconds 0
node '<skill-dir>/scripts/telegram-channel.mjs' listen --wait-seconds 30
```

- `--wait-seconds 0` performs one non-blocking poll. A positive value long-polls and returns as soon as an authorized message arrives or a pending approval resolves, up to the budget (`timed_out: true` if the budget ends empty).
- Returns `messages` with `chat_id`, `user_id`, `username`, `text`, `command`, `args`, `message_id`, `date`, `update_id`; also `approvals_resolved`, `ignored_unauthorized`, and the persisted `offset`.
- Pending approvals resolved by button/callback are reported in `approvals_resolved`. All other authorized messages that arrive during an approval wait are queued locally and returned by the next `listen`.
- Advance the offset automatically across calls; do not manually replay old `update_id`s. Process each command according to its meaning and reply with `send`.

#### Continuous command mode (`--until-stop`)

Use this when the user wants the bot to keep waiting for commands continuously until they stop it from Telegram:

```powershell
node '<skill-dir>/scripts/telegram-channel.mjs' listen --until-stop
```

- Keeps long-polling `getUpdates` (25-second long poll per request) indefinitely until an authorized user in an allowed chat sends exactly `/stop` (or `/stop@BotUsername`) from Telegram. Unauthorized `/stop` messages are ignored and counted in `ignored_unauthorized`.
- Authorized command messages are queued/persisted in state as they arrive; approval button callbacks are processed immediately so the Telegram message updates without spinning. `/stop` is not stored as a command.
- When `/stop` arrives the helper sends a best-effort confirmation (`🛑 หยุดรับคำสั่งจาก Telegram แล้ว`), persists state, and returns JSON with `mode: "until_stop"`, `stopped: true`, `stop_request` (update/message/chat/user info + timestamps), `stop_acknowledged`, `messages` (all queued messages/commands received before stop), `approvals_resolved`, `ignored_unauthorized`, `offset`, `started_at`, and `stopped_at`. Process `messages` in order after it returns.
- A bounded `listen --wait-seconds N` also returns early with `stopped: true` and `stop_request` if `/stop` arrives during its wait instead of using the remaining budget.
- This is a long-running command: run it where the harness can keep waiting (or in a background session) until `/stop`; it is expected to block until then. It holds the single-poller lock for the whole session, so do not run another `listen`, `wait-approval`, or `request-approval` while it is active — stop it with `/stop` first. If the process is interrupted before `/stop`, queued messages remain in state for the next `listen` to return.

## Troubleshooting

- **Inline button spins or appears unresponsive after clicking:** the click was queued by Telegram, but no bot process was polling to call `answerCallbackQuery` and edit the message. This commonly happens after `request-approval --wait-seconds 0` because the process exits immediately. Run `wait-approval --id '<request-id>' --wait-seconds 10` (or `--wait-seconds 0` for one non-blocking poll, or `listen`) to consume the queued callback and update the message to ✅ / ❌. Check the saved state under `--state-dir` (`pending` / `decisions`) rather than resending a duplicate approval request.
- **Approval still `pending` after the user says they clicked:** poll once with `wait-approval --id '<request-id>' --wait-seconds 0`; if still pending, verify they clicked the button on the matching message/request ID and that their user/chat IDs are in the allowlist. Do not treat it as approval.
- **`status: "approved"` only after a poll:** decisions are written when the callback/command is processed, not when Telegram receives the click. Always trust the JSON result from `wait-approval`/`listen`, not the Telegram UI alone.
- **HTTP 409 from `getUpdates`:** a webhook or another poller is consuming updates. Stop and report it; do not delete the webhook unless the user explicitly asks. Only one poller may hold the state lock at a time.
- **Continuous listener will not stop:** only an authorized user/chat sending exact `/stop` (or `/stop@BotUsername`) ends `listen --until-stop`; check `ignored_unauthorized` and the allowlist. If the process was interrupted, its PID-based lock becomes stale and can be reclaimed on the next run.
- **Token errors (401) or missing chat ID:** fix `.env` locally; never print the token or ask the user to paste it into chat. Use `discover` after sending `/start` to the bot to find chat/user IDs.

## Workflow pattern

1. Do the work; keep evidence and state accurate.
2. `send` a concise result (or `request-approval` before a sensitive action) and include the evidence/scope the user needs.
3. On approval, read the JSON, check `request_id`/`status`, then proceed only when approved. If rejected/expired, stop and report the outcome.
4. Between steps, use `listen` to receive new commands or replies. Treat each returned message as a new user instruction to evaluate. When the user asks to stay listening continuously (e.g. “รอรับคำสั่งจาก Telegram จนกว่าจะพิมพ์ /stop”), run `listen --until-stop` and process the returned `messages` after the user sends `/stop`.
5. Record any unresolved pending approval and state path in the final status so work can resume without losing the decision boundary.
