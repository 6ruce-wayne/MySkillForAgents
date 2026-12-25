import fs from 'node:fs/promises';
import path from 'node:path';
import { randomBytes } from 'node:crypto';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';

const TELEGRAM_API_BASE = 'https://api.telegram.org';
const allowedEnvFields = new Set([
  'TELEGRAM_BOT_TOKEN',
  'TELEGRAM_CHAT_ID',
  'TELEGRAM_ALLOWED_USER_IDS',
]);
const approvalPrefix = 'rmz-approval';
const maxMessageLength = 4000;
const maxApprovalTextLength = 3500;
const maxInboxLength = 100;
const maxStoredDecisions = 50;

function redact(text, token = '') {
  let value = String(text ?? '');
  if (token) value = value.split(token).join('[redacted]');
  value = value.replace(/bot\d+:[A-Za-z0-9_-]+/g, 'bot[redacted]');
  return value.replace(/[\r\n]+/g, ' ').trim().slice(0, 300);
}

function parseTelegramEnv(text) {
  const values = {};
  for (const raw of text.replace(/^\uFEFF/, '').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const match = line.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/);
    if (!match) {
      if (/^(?:export\s+)?TELEGRAM_/.test(line)) {
        throw new Error('Malformed Telegram field in environment file.');
      }
      continue;
    }
    const name = match[1];
    if (!name.startsWith('TELEGRAM_')) continue;
    if (!allowedEnvFields.has(name)) throw new Error(`Unsupported Telegram field: ${name}`);
    if (Object.hasOwn(values, name)) throw new Error(`Duplicate Telegram field: ${name}`);
    let value = match[2].trim();
    if (
      value.length >= 2 &&
      ((value.startsWith('"') && value.endsWith('"')) ||
        (value.startsWith("'") && value.endsWith("'")))
    ) {
      value = value.slice(1, -1);
    }
    values[name] = value;
  }

  const token = values.TELEGRAM_BOT_TOKEN;
  if (!token) throw new Error('Missing required setting: TELEGRAM_BOT_TOKEN');
  if (!/^\d+:[A-Za-z0-9_-]+$/.test(token)) {
    throw new Error('TELEGRAM_BOT_TOKEN format is invalid');
  }

  const parseIds = (name, value) => {
    if (!value) return [];
    const ids = value.split(',').map((item) => item.trim()).filter(Boolean);
    for (const id of ids) {
      if (!/^-?\d+$/.test(id)) throw new Error(`${name} must contain numeric Telegram IDs`);
    }
    return ids;
  };

  const defaultChatId = values.TELEGRAM_CHAT_ID || null;
  if (defaultChatId && !/^-?\d+$/.test(defaultChatId)) {
    throw new Error('TELEGRAM_CHAT_ID must be a numeric Telegram chat ID');
  }
  const explicitUsers = parseIds('TELEGRAM_ALLOWED_USER_IDS', values.TELEGRAM_ALLOWED_USER_IDS);
  const allowedUserIds =
    explicitUsers.length > 0
      ? explicitUsers
      : defaultChatId && /^\d+$/.test(defaultChatId)
        ? [defaultChatId]
        : [];
  const allowedChatIds = defaultChatId ? [defaultChatId] : [...allowedUserIds];

  return { token, defaultChatId, allowedUserIds, allowedChatIds };
}

async function loadConfig({ envFile = '.env', cwd = process.cwd() } = {}) {
  const envPath = path.resolve(cwd, envFile);
  let text;
  try {
    text = await fs.readFile(envPath, 'utf8');
  } catch (error) {
    if (error.code === 'ENOENT') throw new Error(`Environment file not found: ${envFile}`);
    throw new Error(`Environment file could not be read: ${envFile}`);
  }
  return parseTelegramEnv(text);
}

function resolveChatId(config, explicitChatId) {
  const chatId = explicitChatId ?? config.defaultChatId;
  if (!chatId) throw new Error('TELEGRAM_CHAT_ID or --chat-id is required');
  if (!/^-?\d+$/.test(String(chatId))) throw new Error('Chat ID must be numeric');
  return String(chatId);
}

function isAuthorized(config, userId, chatId) {
  return (
    config.allowedUserIds.includes(String(userId)) &&
    config.allowedChatIds.includes(String(chatId))
  );
}

async function callApi(config, method, payload, { fetchImpl = fetch, timeoutMs = 30000 } = {}) {
  const url = `${TELEGRAM_API_BASE}/bot${config.token}/${method}`;
  let response;
  try {
    response = await fetchImpl(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
      redirect: 'manual',
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (error) {
    const type = error?.name && /^[A-Za-z]+Error$/.test(error.name) ? error.name : 'Error';
    throw new Error(`Telegram ${method} request failed (${type})`);
  }

  if (response.status >= 300 && response.status < 400) {
    throw new Error(`Telegram ${method} refused redirect (HTTP ${response.status})`);
  }
  let data;
  try {
    data = JSON.parse(await response.text());
  } catch {
    throw new Error(`Telegram ${method} returned non-JSON (HTTP ${response.status})`);
  }
  if (!data || data.ok !== true) {
    const code = data?.error_code ?? response.status;
    const description = redact(data?.description || 'request rejected', config.token);
    throw new Error(`Telegram ${method} failed (${code}): ${description}`);
  }
  return data.result;
}

function splitMessage(text, max = maxMessageLength) {
  if (typeof text !== 'string' || text.length === 0) return [];
  if (text.length <= max) return [text];
  const chunks = [];
  let rest = text;
  while (rest.length > max) {
    let cut = rest.lastIndexOf('\n', max);
    if (cut < Math.floor(max / 2)) cut = max;
    const previous = rest.charCodeAt(cut - 1);
    if (previous >= 0xd800 && previous <= 0xdbff) cut -= 1;
    if (cut <= 0) cut = max;
    chunks.push(rest.slice(0, cut));
    rest = rest.slice(cut).replace(/^\n/, '');
  }
  if (rest.length > 0) chunks.push(rest);
  return chunks;
}

export async function whoami({ config, fetchImpl = fetch }) {
  const result = await callApi(config, 'getMe', {}, { fetchImpl });
  return {
    ok: true,
    id: result?.id ?? null,
    is_bot: Boolean(result?.is_bot),
    first_name: result?.first_name ?? null,
    username: result?.username ?? null,
    chat_configured: Boolean(config.defaultChatId),
    authorized_user_count: config.allowedUserIds.length,
    authorized_chat_count: config.allowedChatIds.length,
  };
}

export async function sendMessage({
  config,
  chatId,
  text,
  format = 'plain',
  fetchImpl = fetch,
}) {
  const target = resolveChatId(config, chatId);
  if (typeof text !== 'string' || text.trim().length === 0) {
    throw new Error('Message text is required');
  }
  const normalizedFormat = String(format || 'plain').toLowerCase();
  if (!['plain', 'html'].includes(normalizedFormat)) {
    throw new Error('Unsupported format; use plain or html');
  }
  const chunks = splitMessage(text);
  const messageIds = [];
  for (const chunk of chunks) {
    const payload = { chat_id: target, text: chunk, disable_web_page_preview: true };
    if (normalizedFormat === 'html') payload.parse_mode = 'HTML';
    const result = await callApi(config, 'sendMessage', payload, { fetchImpl });
    messageIds.push(result?.message_id ?? null);
  }
  return {
    ok: true,
    chat_id: target,
    chunks: chunks.length,
    message_ids: messageIds,
  };
}

export async function discoverChats({ config, limit = 100, fetchImpl = fetch }) {
  const updates = await callApi(
    config,
    'getUpdates',
    { offset: 0, limit, timeout: 0, allowed_updates: ['message', 'callback_query'] },
    { fetchImpl },
  );
  const chats = new Map();
  for (const update of Array.isArray(updates) ? updates : []) {
    const message = update.message ?? update.callback_query?.message;
    const from = update.message?.from ?? update.callback_query?.from;
    if (!message?.chat || !from) continue;
    const chatId = String(message.chat.id);
    if (!chats.has(chatId)) {
      chats.set(chatId, {
        chat_id: chatId,
        chat_type: message.chat.type ?? null,
        user_ids: [],
        usernames: [],
      });
    }
    const entry = chats.get(chatId);
    if (!entry.user_ids.includes(String(from.id))) entry.user_ids.push(String(from.id));
    if (from.username && !entry.usernames.includes(from.username)) {
      entry.usernames.push(from.username);
    }
  }
  return {
    ok: true,
    note: 'Only recent unconfirmed updates are visible; send /start to the bot, then run discover again.',
    chats: [...chats.values()],
  };
}

function defaultState() {
  return { schema_version: 1, offset: 0, pending: {}, decisions: {}, inbox: [] };
}

async function loadState(stateDir) {
  const file = path.join(stateDir, 'state.json');
  let text;
  try {
    text = await fs.readFile(file, 'utf8');
  } catch (error) {
    if (error.code === 'ENOENT') return defaultState();
    throw new Error('Telegram channel state file could not be read');
  }
  let state;
  try {
    state = JSON.parse(text);
  } catch {
    throw new Error('Telegram channel state file is not valid JSON');
  }
  if (
    !state ||
    state.schema_version !== 1 ||
    !Number.isInteger(state.offset) ||
    typeof state.pending !== 'object' ||
    state.pending === null ||
    typeof state.decisions !== 'object' ||
    state.decisions === null ||
    !Array.isArray(state.inbox)
  ) {
    throw new Error('Telegram channel state file has an unsupported shape');
  }
  return state;
}

async function saveState(stateDir, state) {
  await fs.mkdir(stateDir, { recursive: true });
  const file = path.join(stateDir, 'state.json');
  const temp = path.join(
    stateDir,
    `state.json.${process.pid}.${randomBytes(4).toString('hex')}.tmp`,
  );
  await fs.writeFile(temp, JSON.stringify(state, null, 2));
  await fs.rename(temp, file);
}

function isProcessAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    return error.code === 'EPERM';
  }
}

async function acquireLock(stateDir) {
  await fs.mkdir(stateDir, { recursive: true });
  const lockPath = path.join(stateDir, 'poll.lock');
  const token = randomBytes(8).toString('hex');
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const handle = await fs.open(lockPath, 'wx');
      await handle.writeFile(
        JSON.stringify({ pid: process.pid, token, created_at: new Date().toISOString() }),
      );
      await handle.close();
      return async () => {
        try {
          const current = JSON.parse(await fs.readFile(lockPath, 'utf8'));
          if (current.token !== token) return;
        } catch {
          return;
        }
        await fs.rm(lockPath, { force: true });
      };
    } catch (error) {
      if (error.code !== 'EEXIST') throw error;
      let existing = null;
      try {
        existing = JSON.parse(await fs.readFile(lockPath, 'utf8'));
      } catch {
        existing = null;
      }
      if (Number.isInteger(existing?.pid) && isProcessAlive(existing.pid)) {
        throw new Error(
          'Another telegram-channel poller is active. Wait for it to finish, or use wait-approval with the existing request id.',
        );
      }
      await fs.rm(lockPath, { force: true });
    }
  }
  throw new Error('Could not acquire Telegram channel state lock');
}

function recordDecision(state, decision) {
  state.decisions[decision.request_id] = decision;
  const keys = Object.keys(state.decisions);
  while (keys.length > maxStoredDecisions) {
    delete state.decisions[keys.shift()];
  }
}

function resolveApproval(state, approval, status, { via, decidedBy, nowMs }) {
  delete state.pending[approval.request_id];
  const decision = {
    request_id: approval.request_id,
    status,
    approved: status === 'approved',
    decided_by: decidedBy ?? null,
    decided_at: new Date(nowMs).toISOString(),
    via,
    chat_id: approval.chat_id,
    message_id: approval.message_id,
  };
  recordDecision(state, decision);
  return decision;
}

function approvalMessageText(approval, status) {
  const labels = {
    approved: '✅ Approved',
    rejected: '❌ Rejected',
    expired: '⌛ Expired — no response',
  };
  return `${approval.text}\n\n—\n${labels[status] ?? status}`;
}

async function editApprovalMessage(config, approval, status, fetchImpl) {
  try {
    await callApi(
      config,
      'editMessageText',
      {
        chat_id: approval.chat_id,
        message_id: approval.message_id,
        text: approvalMessageText(approval, status),
        reply_markup: { inline_keyboard: [] },
      },
      { fetchImpl },
    );
  } catch {
    // Best effort: the recorded decision remains authoritative.
  }
}

async function expirePending({ config, state, fetchImpl, now }) {
  const expired = [];
  for (const approval of Object.values(state.pending)) {
    const expiresMs = Date.parse(approval.expires_at);
    if (Number.isFinite(expiresMs) && expiresMs <= now()) {
      const decision = resolveApproval(state, approval, 'expired', {
        via: 'expiry',
        decidedBy: null,
        nowMs: now(),
      });
      expired.push({ approval, decision });
    }
  }
  for (const item of expired) {
    await editApprovalMessage(config, item.approval, 'expired', fetchImpl);
  }
  return expired;
}

function parseApprovalCommand(text) {
  const match = text.match(
    /^\/(approve|reject)(?:@[A-Za-z0-9_]+)?\s+([a-f0-9]{6,32})$/i,
  );
  if (!match) return null;
  return { action: match[1].toLowerCase(), requestId: match[2].toLowerCase() };
}

async function answerCallback(config, callbackQueryId, text, fetchImpl) {
  if (!callbackQueryId) return;
  try {
    await callApi(
      config,
      'answerCallbackQuery',
      { callback_query_id: callbackQueryId, text },
      { fetchImpl },
    );
  } catch {
    // Best effort: the recorded decision remains authoritative.
  }
}

async function processUpdates({
  config,
  state,
  updates,
  fetchImpl,
  now,
  stopOnCommand = false,
}) {
  const resolved = [];
  let ignoredUnauthorized = 0;
  let stopRequest = null;
  for (const update of updates) {
    if (!update || !Number.isInteger(update.update_id)) continue;
    state.offset = Math.max(state.offset, update.update_id + 1);

    if (update.callback_query) {
      const query = update.callback_query;
      const userId = String(query.from?.id ?? '');
      const chatId = String(query.message?.chat?.id ?? '');
      const match =
        typeof query.data === 'string'
          ? query.data.match(/^rmz-approval:([a-f0-9]{6,32}):(approve|reject)$/)
          : null;
      if (!match || !isAuthorized(config, userId, chatId)) {
        ignoredUnauthorized += 1;
        continue;
      }
      const requestId = match[1];
      const approval = state.pending[requestId];
      if (!approval) {
        const existing = state.decisions[requestId];
        if (existing) {
          await answerCallback(
            config,
            query.id,
            existing.status === 'approved' ? 'Already approved' : `Already ${existing.status}`,
            fetchImpl,
          );
        }
        continue;
      }
      if (String(approval.chat_id) !== chatId) {
        ignoredUnauthorized += 1;
        continue;
      }
      const status = match[2] === 'approve' ? 'approved' : 'rejected';
      const decision = resolveApproval(state, approval, status, {
        via: 'callback',
        decidedBy: userId,
        nowMs: now(),
      });
      await answerCallback(
        config,
        query.id,
        status === 'approved' ? 'Approved' : 'Rejected',
        fetchImpl,
      );
      await editApprovalMessage(config, approval, status, fetchImpl);
      resolved.push(decision);
      continue;
    }

    if (update.message) {
      const message = update.message;
      const userId = String(message.from?.id ?? '');
      const chatId = String(message.chat?.id ?? '');
      if (!isAuthorized(config, userId, chatId)) {
        ignoredUnauthorized += 1;
        continue;
      }
      const text =
        typeof message.text === 'string'
          ? message.text
          : typeof message.caption === 'string'
            ? message.caption
            : '';
      const trimmed = text.trim();
      if (stopOnCommand && /^\/stop(?:@[A-Za-z0-9_]+)?$/i.test(trimmed)) {
        if (!stopRequest) {
          stopRequest = {
            update_id: update.update_id,
            message_id: message.message_id ?? null,
            chat_id: chatId,
            user_id: userId,
            username: message.from?.username ?? null,
            command: '/stop',
            text: trimmed,
            date: Number.isFinite(message.date)
              ? new Date(message.date * 1000).toISOString()
              : null,
            received_at: new Date(now()).toISOString(),
          };
        }
        continue;
      }
      const approvalCommand = parseApprovalCommand(trimmed);
      if (approvalCommand) {
        const approval = state.pending[approvalCommand.requestId];
        if (approval && String(approval.chat_id) === chatId) {
          const status = approvalCommand.action === 'approve' ? 'approved' : 'rejected';
          const decision = resolveApproval(state, approval, status, {
            via: 'command',
            decidedBy: userId,
            nowMs: now(),
          });
          await editApprovalMessage(config, approval, status, fetchImpl);
          resolved.push(decision);
          continue;
        }
      }
      let command = null;
      let args = '';
      const commandMatch = trimmed.match(
        /^(\/[A-Za-z0-9_]+(?:@[A-Za-z0-9_]+)?)(?:\s+([\s\S]*))?$/,
      );
      if (commandMatch) {
        command = commandMatch[1].replace(/@[A-Za-z0-9_]+$/, '');
        args = (commandMatch[2] ?? '').trim();
      }
      state.inbox.push({
        update_id: update.update_id,
        message_id: message.message_id ?? null,
        chat_id: chatId,
        user_id: userId,
        username: message.from?.username ?? null,
        text,
        command,
        args,
        has_media: Boolean(
          message.photo ||
            message.document ||
            message.audio ||
            message.video ||
            message.voice ||
            message.sticker ||
            message.location ||
            message.contact,
        ),
        date: Number.isFinite(message.date)
          ? new Date(message.date * 1000).toISOString()
          : null,
        received_at: new Date(now()).toISOString(),
      });
    }
  }
  if (state.inbox.length > maxInboxLength) {
    state.inbox.splice(0, state.inbox.length - maxInboxLength);
  }
  return { resolved, ignoredUnauthorized, stopRequest };
}

async function fetchUpdates(config, offset, timeoutSeconds, fetchImpl) {
  const result = await callApi(
    config,
    'getUpdates',
    {
      offset,
      limit: 100,
      timeout: timeoutSeconds,
      allowed_updates: ['message', 'callback_query'],
    },
    { fetchImpl, timeoutMs: (timeoutSeconds + 15) * 1000 },
  );
  return Array.isArray(result) ? result : [];
}

function decisionResult(decision) {
  return { ok: true, ...decision };
}

function pendingResult(approval, waitTimedOut) {
  const result = {
    ok: true,
    request_id: approval.request_id,
    status: 'pending',
    approved: null,
    chat_id: approval.chat_id,
    message_id: approval.message_id,
    expires_at: approval.expires_at,
  };
  if (waitTimedOut) result.wait_timed_out = true;
  return result;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitLoop({
  config,
  state,
  stateDir,
  requestId,
  waitSeconds,
  fetchImpl,
  now,
  sleepImpl,
}) {
  const deadline = now() + waitSeconds * 1000;
  while (true) {
    await expirePending({ config, state, fetchImpl, now });
    if (state.decisions[requestId]) {
      await saveState(stateDir, state);
      return decisionResult(state.decisions[requestId]);
    }
    const approval = state.pending[requestId];
    if (!approval) {
      await saveState(stateDir, state);
      const fallback = state.decisions[requestId];
      if (fallback) return decisionResult(fallback);
      return {
        ok: true,
        request_id: requestId,
        status: 'expired',
        approved: false,
        via: 'expiry',
      };
    }
    const remainingMs = deadline - now();
    if (remainingMs <= 0) {
      await saveState(stateDir, state);
      return pendingResult(approval, true);
    }
    const pollTimeout = Math.max(0, Math.min(25, Math.floor(remainingMs / 1000)));
    const updates = await fetchUpdates(config, state.offset, pollTimeout, fetchImpl);
    if (updates.length > 0) {
      await processUpdates({ config, state, updates, fetchImpl, now });
      await saveState(stateDir, state);
    }
    if (state.decisions[requestId]) {
      await saveState(stateDir, state);
      return decisionResult(state.decisions[requestId]);
    }
    if (pollTimeout === 0) {
      const left = deadline - now();
      if (left > 0) await sleepImpl(Math.min(200, left));
    }
  }
}

export async function requestApproval({
  config,
  stateDir = path.join('.tmp', 'telegram-channel'),
  text,
  chatId,
  waitSeconds = 300,
  expiresSeconds = 3600,
  fetchImpl = fetch,
  now = Date.now,
  sleepImpl = sleep,
}) {
  if (typeof text !== 'string' || text.trim().length === 0) {
    throw new Error('Approval request text is required');
  }
  if (text.length > maxApprovalTextLength) {
    throw new Error(
      `Approval request text must be ${maxApprovalTextLength} characters or fewer; summarize the request.`,
    );
  }
  if (!Number.isFinite(waitSeconds) || waitSeconds < 0) {
    throw new Error('waitSeconds must be a non-negative number');
  }
  if (!Number.isFinite(expiresSeconds) || expiresSeconds <= 0) {
    throw new Error('expiresSeconds must be a positive number');
  }
  const target = resolveChatId(config, chatId);
  const release = await acquireLock(stateDir);
  try {
    const state = await loadState(stateDir);
    const expired = await expirePending({ config, state, fetchImpl, now });
    if (expired.length > 0) await saveState(stateDir, state);
    const requestId = randomBytes(8).toString('hex');
    const createdMs = now();
    const approval = {
      request_id: requestId,
      chat_id: target,
      message_id: null,
      text,
      created_at: new Date(createdMs).toISOString(),
      expires_at: new Date(createdMs + expiresSeconds * 1000).toISOString(),
    };
    const sent = await callApi(
      config,
      'sendMessage',
      {
        chat_id: target,
        text,
        disable_web_page_preview: true,
        reply_markup: {
          inline_keyboard: [
            [
              { text: '✅ Approve', callback_data: `${approvalPrefix}:${requestId}:approve` },
              { text: '❌ Reject', callback_data: `${approvalPrefix}:${requestId}:reject` },
            ],
          ],
        },
      },
      { fetchImpl },
    );
    approval.message_id = sent?.message_id ?? null;
    state.pending[requestId] = approval;
    await saveState(stateDir, state);
    if (waitSeconds > 0) {
      return await waitLoop({
        config,
        state,
        stateDir,
        requestId,
        waitSeconds,
        fetchImpl,
        now,
        sleepImpl,
      });
    }
    return pendingResult(approval, false);
  } finally {
    await release();
  }
}

export async function waitApproval({
  config,
  stateDir = path.join('.tmp', 'telegram-channel'),
  requestId,
  waitSeconds = 300,
  fetchImpl = fetch,
  now = Date.now,
  sleepImpl = sleep,
}) {
  if (!requestId || !/^[a-f0-9]{6,32}$/i.test(requestId)) {
    throw new Error('Approval request id is required');
  }
  const id = requestId.toLowerCase();
  if (!Number.isFinite(waitSeconds) || waitSeconds < 0) {
    throw new Error('waitSeconds must be a non-negative number');
  }
  const release = await acquireLock(stateDir);
  try {
    const state = await loadState(stateDir);
    await expirePending({ config, state, fetchImpl, now });
    if (state.decisions[id]) {
      await saveState(stateDir, state);
      return decisionResult(state.decisions[id]);
    }
    const approval = state.pending[id];
    if (!approval) throw new Error(`Unknown approval request: ${id}`);
    if (waitSeconds <= 0) {
      const updates = await fetchUpdates(config, state.offset, 0, fetchImpl);
      if (updates.length > 0) {
        await processUpdates({ config, state, updates, fetchImpl, now });
        await expirePending({ config, state, fetchImpl, now });
      }
      await saveState(stateDir, state);
      if (state.decisions[id]) return decisionResult(state.decisions[id]);
      const remaining = state.pending[id];
      if (!remaining) throw new Error(`Unknown approval request: ${id}`);
      return pendingResult(remaining, false);
    }
    return await waitLoop({
      config,
      state,
      stateDir,
      requestId: id,
      waitSeconds,
      fetchImpl,
      now,
      sleepImpl,
    });
  } finally {
    await release();
  }
}

async function acknowledgeStop(config, chatId, fetchImpl) {
  try {
    await callApi(
      config,
      'sendMessage',
      {
        chat_id: chatId,
        text: '🛑 หยุดรับคำสั่งจาก Telegram แล้ว',
        disable_web_page_preview: true,
      },
      { fetchImpl },
    );
    return true;
  } catch {
    return false;
  }
}

export async function listen({
  config,
  stateDir = path.join('.tmp', 'telegram-channel'),
  waitSeconds = 0,
  untilStop = false,
  fetchImpl = fetch,
  now = Date.now,
  sleepImpl = sleep,
}) {
  if (!Number.isFinite(waitSeconds) || waitSeconds < 0) {
    throw new Error('waitSeconds must be a non-negative number');
  }
  if (config.allowedUserIds.length === 0 || config.allowedChatIds.length === 0) {
    throw new Error(
      'No authorized Telegram user/chat configured. Set TELEGRAM_CHAT_ID or TELEGRAM_ALLOWED_USER_IDS in .env.',
    );
  }
  const release = await acquireLock(stateDir);
  try {
    const state = await loadState(stateDir);
    const expired = await expirePending({ config, state, fetchImpl, now });
    const resolved = expired.map((item) => item.decision);
    let ignoredUnauthorized = 0;
    let messages = state.inbox.splice(0, state.inbox.length);
    let timedOut = false;
    let stopRequest = null;

    const processBatch = async (updates, stopOnCommand = false) => {
      const processed = await processUpdates({
        config,
        state,
        updates,
        fetchImpl,
        now,
        stopOnCommand,
      });
      ignoredUnauthorized += processed.ignoredUnauthorized;
      resolved.push(...processed.resolved);
      if (processed.stopRequest && !stopRequest) stopRequest = processed.stopRequest;
      return processed;
    };

    if (untilStop) {
      const startedAt = new Date(now()).toISOString();
      while (!stopRequest) {
        const updates = await fetchUpdates(config, state.offset, 25, fetchImpl);
        if (updates.length > 0) {
          await processBatch(updates, true);
          await saveState(stateDir, state);
        }
      }
      const stopAcknowledged = await acknowledgeStop(
        config,
        stopRequest.chat_id,
        fetchImpl,
      );
      messages.push(...state.inbox.splice(0, state.inbox.length));
      await saveState(stateDir, state);
      return {
        ok: true,
        mode: 'until_stop',
        stopped: true,
        stop_request: stopRequest,
        stop_acknowledged: stopAcknowledged,
        messages,
        approvals_resolved: resolved,
        ignored_unauthorized: ignoredUnauthorized,
        offset: state.offset,
        timed_out: false,
        started_at: startedAt,
        stopped_at: new Date(now()).toISOString(),
      };
    }

    if (messages.length === 0) {
      if (waitSeconds === 0) {
        const updates = await fetchUpdates(config, state.offset, 0, fetchImpl);
        if (updates.length > 0) {
          await processBatch(updates, true);
          messages = state.inbox.splice(0, state.inbox.length);
        }
      } else {
        const deadline = now() + waitSeconds * 1000;
        while (true) {
          const remainingMs = deadline - now();
          if (remainingMs <= 0) {
            timedOut = true;
            break;
          }
          const pollTimeout = Math.max(0, Math.min(25, Math.floor(remainingMs / 1000)));
          const updates = await fetchUpdates(config, state.offset, pollTimeout, fetchImpl);
          let resolvedHere = 0;
          if (updates.length > 0) {
            const processed = await processBatch(updates, true);
            resolvedHere = processed.resolved.length;
            messages = state.inbox.splice(0, state.inbox.length);
            if (stopRequest || messages.length > 0 || resolvedHere > 0) break;
          }
          if (pollTimeout === 0) {
            const left = deadline - now();
            if (left > 0) await sleepImpl(Math.min(200, left));
          }
        }
      }
    }
    const stopAcknowledged = stopRequest
      ? await acknowledgeStop(config, stopRequest.chat_id, fetchImpl)
      : false;
    await saveState(stateDir, state);
    const result = {
      ok: true,
      messages,
      approvals_resolved: resolved,
      ignored_unauthorized: ignoredUnauthorized,
      offset: state.offset,
      timed_out: timedOut,
      stopped: Boolean(stopRequest),
    };
    if (stopRequest) {
      result.stop_request = stopRequest;
      result.stop_acknowledged = stopAcknowledged;
    }
    return result;
  } finally {
    await release();
  }
}

async function readTextOption(values) {
  if (values.text !== undefined && values['text-file'] !== undefined) {
    throw new Error('Use either --text or --text-file, not both');
  }
  if (values['text-file'] !== undefined) {
    const content = await fs.readFile(path.resolve(values['text-file']), 'utf8');
    return content.replace(/^\uFEFF/, '');
  }
  if (values.text === '-') {
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(Buffer.from(chunk));
    return Buffer.concat(chunks).toString('utf8').replace(/^\uFEFF/, '');
  }
  if (values.text !== undefined) return values.text;
  throw new Error('Message text is required (--text or --text-file)');
}

function parseSeconds(value, name, { defaultValue, allowZero = true } = {}) {
  if (value === undefined) return defaultValue;
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed < 0 || (!allowZero && parsed === 0)) {
    throw new Error(`${name} must be a ${allowZero ? 'non-negative' : 'positive'} number`);
  }
  return parsed;
}

function printUsage() {
  console.log(
    [
      'Usage: node telegram-channel.mjs <command> [options]',
      '',
      'Commands:',
      '  whoami                              Verify token and show bot identity',
      '  discover [--limit 100]              List recent chat/user IDs that messaged the bot',
      '  send --text <text> | --text-file <path> [--format plain|html] [--chat-id <id>]',
      '  request-approval --text <text> | --text-file <path>',
      '      [--wait-seconds 300] [--expires-seconds 3600] [--chat-id <id>]',
      '      Returns status approved|rejected|expired|pending; proceed only when approved=true.',
      '  wait-approval --id <request-id> [--wait-seconds 300]  (0 = one non-blocking poll)',
      '  listen [--wait-seconds 0]           Poll getUpdates for authorized commands/messages',
      '  listen --until-stop                 Keep polling until authorized user sends /stop',
      '',
      'Options:',
      '  --env <path>                        Environment file (default .env)',
      '  --state-dir <path>                  Local state directory (default .tmp/telegram-channel)',
      '  --help                              Show this help',
      '',
      'Environment (.env): TELEGRAM_BOT_TOKEN (required), TELEGRAM_CHAT_ID, TELEGRAM_ALLOWED_USER_IDS.',
      'Token is read from .env only and is never printed. Message text also accepts --text - for stdin.',
    ].join('\n'),
  );
}

async function main(argv = process.argv.slice(2)) {
  const { values, positionals } = parseArgs({
    args: argv,
    allowPositionals: true,
    options: {
      env: { type: 'string', default: '.env' },
      'state-dir': { type: 'string', default: path.join('.tmp', 'telegram-channel') },
      chat: { type: 'string' },
      'chat-id': { type: 'string' },
      text: { type: 'string' },
      'text-file': { type: 'string' },
      format: { type: 'string', default: 'plain' },
      'wait-seconds': { type: 'string' },
      'expires-seconds': { type: 'string' },
      'until-stop': { type: 'boolean', default: false },
      id: { type: 'string' },
      limit: { type: 'string' },
      help: { type: 'boolean', default: false },
    },
  });
  const command = positionals[0];
  if (values.help || !command) {
    printUsage();
    if (!command && !values.help) process.exitCode = 1;
    return;
  }
  if (positionals.length > 1) throw new Error('Unexpected extra positional arguments');
  const config = await loadConfig({ envFile: values.env });
  const stateDir = values['state-dir'];
  let result;
  switch (command) {
    case 'whoami':
      result = await whoami({ config });
      break;
    case 'discover': {
      const limit = values.limit === undefined ? 100 : Number(values.limit);
      if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
        throw new Error('--limit must be an integer from 1 through 100');
      }
      result = await discoverChats({ config, limit });
      break;
    }
    case 'send':
      result = await sendMessage({
        config,
        chatId: values['chat-id'] ?? values.chat,
        text: await readTextOption(values),
        format: values.format,
      });
      break;
    case 'request-approval':
      result = await requestApproval({
        config,
        stateDir,
        chatId: values['chat-id'] ?? values.chat,
        text: await readTextOption(values),
        waitSeconds: parseSeconds(values['wait-seconds'], '--wait-seconds', { defaultValue: 300 }),
        expiresSeconds: parseSeconds(values['expires-seconds'], '--expires-seconds', {
          defaultValue: 3600,
          allowZero: false,
        }),
      });
      break;
    case 'wait-approval':
      result = await waitApproval({
        config,
        stateDir,
        requestId: values.id,
        waitSeconds: parseSeconds(values['wait-seconds'], '--wait-seconds', { defaultValue: 300 }),
      });
      break;
    case 'listen':
      result = await listen({
        config,
        stateDir,
        untilStop: values['until-stop'],
        waitSeconds: parseSeconds(values['wait-seconds'], '--wait-seconds', { defaultValue: 0 }),
      });
      break;
    default:
      throw new Error(`Unknown command: ${command}`);
  }
  console.log(JSON.stringify(result, null, 2));
}

if (
  process.argv[1] &&
  pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url
) {
  main().catch((error) => {
    const message = redact(error?.message || 'Unexpected error');
    console.error(JSON.stringify({ ok: false, error: message }));
    process.exitCode = 1;
  });
}

export { parseTelegramEnv, loadConfig, splitMessage, isAuthorized };
