import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {
  parseTelegramEnv,
  loadConfig,
  splitMessage,
  whoami,
  sendMessage,
  discoverChats,
  requestApproval,
  waitApproval,
  listen,
} from './telegram-channel.mjs';

const token = '123456:AAsynthetic_fixture_token_value';
const userId = '555001';
const chatId = '555001';

function telegramResponse(result) {
  return new Response(JSON.stringify({ ok: true, result }), {
    status: 200,
    headers: { 'content-type': 'application/json' },
  });
}

function createTelegramMock() {
  const calls = [];
  const updateBatches = [];
  let nextMessageId = 100;
  const fetchImpl = async (url, init) => {
    const method = url.slice(url.lastIndexOf('/') + 1);
    const payload = JSON.parse(init.body);
    calls.push({ method, payload });
    if (method === 'getMe') {
      return telegramResponse({
        id: 42,
        is_bot: true,
        first_name: 'RMZ',
        username: 'rmz_test_bot',
      });
    }
    if (method === 'sendMessage') {
      return telegramResponse({
        message_id: nextMessageId++,
        chat: { id: payload.chat_id },
        text: payload.text,
        date: 1,
      });
    }
    if (method === 'editMessageText') {
      return telegramResponse({ message_id: payload.message_id });
    }
    if (method === 'answerCallbackQuery') return telegramResponse(true);
    if (method === 'getUpdates') {
      const batch = updateBatches.length > 0 ? updateBatches.shift() : [];
      return telegramResponse(batch);
    }
    return new Response(
      JSON.stringify({ ok: false, error_code: 404, description: 'Not Found' }),
      { status: 404, headers: { 'content-type': 'application/json' } },
    );
  };
  return {
    fetchImpl,
    calls,
    pushUpdates: (...batches) => updateBatches.push(...batches),
    callsOf: (method) => calls.filter((call) => call.method === method),
  };
}

async function createWorkspace(t, envText = null) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'rmz-telegram-test-'));
  t.after(async () => {
    await fs.rm(dir, { recursive: true, force: true });
  });
  const envFile = path.join(dir, '.env');
  await fs.writeFile(
    envFile,
    envText ??
      [
        `TELEGRAM_BOT_TOKEN=${token}`,
        `TELEGRAM_CHAT_ID=${chatId}`,
        `TELEGRAM_ALLOWED_USER_IDS=${userId}`,
        '',
      ].join('\n'),
  );
  const stateDir = path.join(dir, '.tmp', 'telegram-channel');
  const config = await loadConfig({ envFile });
  return { dir, envFile, stateDir, config };
}

function approvalCallback(updateId, requestId, action, overrides = {}) {
  return {
    update_id: updateId,
    callback_query: {
      id: `cb-${updateId}`,
      from: { id: overrides.fromId ?? Number(userId), username: 'owner' },
      message: {
        message_id: overrides.messageId ?? 100,
        chat: { id: overrides.chatId ?? Number(chatId), type: 'private' },
      },
      data:
        overrides.data ??
        `rmz-approval:${requestId}:${action}`,
    },
  };
}

function textUpdate(updateId, text, overrides = {}) {
  return {
    update_id: updateId,
    message: {
      message_id: updateId + 500,
      from: {
        id: overrides.fromId ?? Number(userId),
        username: overrides.username ?? 'owner',
      },
      chat: { id: overrides.chatId ?? Number(chatId), type: 'private' },
      text,
      date: 1766550000,
    },
  };
}

test('env parsing requires only Telegram fields and never echoes secrets', () => {
  assert.throws(
    () => parseTelegramEnv('TELEGRAM_CHAT_ID=555001\n'),
    /Missing required setting: TELEGRAM_BOT_TOKEN/,
  );
  const wrongToken = 'not-a-token-canary-value';
  assert.throws(
    () => parseTelegramEnv(`TELEGRAM_BOT_TOKEN=${wrongToken}\n`),
    (error) =>
      /TELEGRAM_BOT_TOKEN format is invalid/.test(error.message) &&
      !error.message.includes(wrongToken),
  );
  const canary = 'synthetic-secret-canary';
  assert.throws(
    () =>
      parseTelegramEnv(
        `TELEGRAM_BOT_TOKEN=${token}\nTELEGRAM_SESSION=${canary}\n`,
      ),
    (error) =>
      /Unsupported Telegram field: TELEGRAM_SESSION/.test(error.message) &&
      !error.message.includes(canary),
  );
  assert.throws(
    () =>
      parseTelegramEnv(
        `TELEGRAM_BOT_TOKEN=${token}\nTELEGRAM_BOT_TOKEN=${token}\n`,
      ),
    /Duplicate Telegram field: TELEGRAM_BOT_TOKEN/,
  );
  assert.throws(
    () =>
      parseTelegramEnv(
        `TELEGRAM_BOT_TOKEN=${token}\nTELEGRAM_CHAT_ID=abc\n`,
      ),
    /TELEGRAM_CHAT_ID must be a numeric/,
  );
  assert.throws(
    () =>
      parseTelegramEnv(
        `TELEGRAM_BOT_TOKEN=${token}\nTELEGRAM_ALLOWED_USER_IDS=12,bad\n`,
      ),
    /TELEGRAM_ALLOWED_USER_IDS must contain numeric/,
  );

  const config = parseTelegramEnv(
    [
      `TELEGRAM_BOT_TOKEN="${token}"`,
      "TELEGRAM_CHAT_ID='555001'",
      'TELEGRAM_ALLOWED_USER_IDS=555001, 555002',
    ].join('\n'),
  );
  assert.equal(config.token, token);
  assert.equal(config.defaultChatId, '555001');
  assert.deepEqual(config.allowedUserIds, ['555001', '555002']);
  assert.deepEqual(config.allowedChatIds, ['555001']);

  const fallback = parseTelegramEnv(
    `TELEGRAM_BOT_TOKEN=${token}\nTELEGRAM_CHAT_ID=555001\n`,
  );
  assert.deepEqual(fallback.allowedUserIds, ['555001']);
  assert.deepEqual(fallback.allowedChatIds, ['555001']);
});

test('whoami verifies the token without displaying it', async (t) => {
  const { config } = await createWorkspace(t);
  const mock = createTelegramMock();
  const result = await whoami({ config, fetchImpl: mock.fetchImpl });
  assert.equal(result.ok, true);
  assert.equal(result.username, 'rmz_test_bot');
  assert.equal(result.chat_configured, true);
  assert.equal(result.authorized_user_count, 1);
  assert.equal(JSON.stringify(result).includes(token), false);
  assert.equal(mock.calls[0].method, 'getMe');
});

test('sendMessage splits long text, supports HTML, and keeps results token-free', async (t) => {
  const { config } = await createWorkspace(t);
  const mock = createTelegramMock();
  const longText = `${'A'.repeat(2500)}\n${'B'.repeat(4500)}\n${'C'.repeat(100)}`;
  const result = await sendMessage({
    config,
    text: longText,
    format: 'html',
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.ok, true);
  assert.equal(result.chat_id, chatId);
  assert.ok(result.chunks >= 2);
  assert.equal(result.message_ids.length, result.chunks);
  const sends = mock.callsOf('sendMessage');
  assert.equal(sends.length, result.chunks);
  for (const call of sends) {
    assert.equal(call.payload.chat_id, chatId);
    assert.equal(call.payload.parse_mode, 'HTML');
    assert.ok(call.payload.text.length <= 4000);
  }
  assert.equal(JSON.stringify(result).includes(token), false);
  assert.deepEqual(splitMessage('short', 10), ['short']);
  assert.ok(splitMessage('😀'.repeat(10), 7).every((chunk) => chunk.length <= 7));

  await assert.rejects(
    sendMessage({ config, text: '   ', fetchImpl: mock.fetchImpl }),
    /Message text is required/,
  );
  await assert.rejects(
    sendMessage({ config, text: 'hi', format: 'markdown', fetchImpl: mock.fetchImpl }),
    /Unsupported format/,
  );
});

test('requestApproval stores pending state with bounded callback data', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const result = await requestApproval({
    config,
    stateDir,
    text: 'Deploy backup job?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.status, 'pending');
  assert.equal(result.approved, null);
  assert.match(result.request_id, /^[a-f0-9]{16}$/);
  const send = mock.callsOf('sendMessage')[0].payload;
  const buttons = send.reply_markup.inline_keyboard[0];
  assert.equal(buttons.length, 2);
  for (const button of buttons) {
    assert.ok(Buffer.byteLength(button.callback_data, 'utf8') <= 64);
    assert.ok(button.callback_data.includes(result.request_id));
  }
  const state = JSON.parse(
    await fs.readFile(path.join(stateDir, 'state.json'), 'utf8'),
  );
  assert.ok(state.pending[result.request_id]);
  assert.equal(state.pending[result.request_id].chat_id, chatId);
  assert.equal(JSON.stringify(result).includes(token), false);

  await assert.rejects(
    requestApproval({
      config,
      stateDir,
      text: 'x'.repeat(3501),
      waitSeconds: 0,
      fetchImpl: mock.fetchImpl,
    }),
    /characters or fewer/,
  );
});

test('approval ignores unauthorized callbacks and accepts the authorized decision', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Approve migration gate?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates(
    [
      approvalCallback(1, pending.request_id, 'approve', {
        fromId: 999999,
      }),
    ],
    [approvalCallback(2, pending.request_id, 'approve')],
  );
  const decision = await waitApproval({
    config,
    stateDir,
    requestId: pending.request_id,
    waitSeconds: 5,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(decision.status, 'approved');
  assert.equal(decision.approved, true);
  assert.equal(decision.decided_by, userId);
  assert.equal(decision.via, 'callback');
  assert.equal(JSON.stringify(decision).includes(token), false);

  const answered = mock.callsOf('answerCallbackQuery');
  assert.equal(answered.length, 1);
  assert.equal(answered[0].payload.callback_query_id, 'cb-2');
  const edited = mock.callsOf('editMessageText');
  assert.equal(edited.length, 1);
  assert.match(edited[0].payload.text, /✅ Approved/);
  assert.deepEqual(edited[0].payload.reply_markup, { inline_keyboard: [] });
});

test('waitApproval with waitSeconds 0 polls once so queued button clicks resolve immediately', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Approve queued click?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates([approvalCallback(70, pending.request_id, 'approve')]);
  const decision = await waitApproval({
    config,
    stateDir,
    requestId: pending.request_id,
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(decision.status, 'approved');
  assert.equal(decision.approved, true);
  const polls = mock.callsOf('getUpdates');
  assert.equal(polls.length, 1);
  assert.equal(polls[0].payload.timeout, 0);
  assert.equal(mock.callsOf('answerCallbackQuery').length, 1);
  assert.equal(mock.callsOf('editMessageText').length, 1);
});

test('approval accepts /reject command fallback only from the authorized chat', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Delete source snapshot?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates(
    [textUpdate(1, `/reject ${pending.request_id}`, { chatId: 777777 })],
    [textUpdate(2, `/reject ${pending.request_id}`)],
  );
  const decision = await waitApproval({
    config,
    stateDir,
    requestId: pending.request_id,
    waitSeconds: 5,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(decision.status, 'rejected');
  assert.equal(decision.approved, false);
  assert.equal(decision.via, 'command');
  const state = JSON.parse(
    await fs.readFile(path.join(stateDir, 'state.json'), 'utf8'),
  );
  assert.equal(Object.keys(state.pending).length, 0);
  assert.equal(state.inbox.length, 0);
});

test('approval wait timeout stays pending and expiry is never approval', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const created = await requestApproval({
    config,
    stateDir,
    text: 'Approve budget?',
    waitSeconds: 0,
    expiresSeconds: 10,
    fetchImpl: mock.fetchImpl,
    now: () => 1_000_000,
  });
  const pending = await waitApproval({
    config,
    stateDir,
    requestId: created.request_id,
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
    now: () => 1_000_000,
  });
  assert.equal(pending.status, 'pending');
  assert.equal(pending.approved, null);

  const expired = await waitApproval({
    config,
    stateDir,
    requestId: created.request_id,
    waitSeconds: 1,
    fetchImpl: mock.fetchImpl,
    now: () => 1_020_000,
  });
  assert.equal(expired.status, 'expired');
  assert.equal(expired.approved, false);
  assert.equal(expired.via, 'expiry');
  const edited = mock.callsOf('editMessageText');
  assert.equal(edited.length, 1);
  assert.match(edited[0].payload.text, /Expired/);

  const state = JSON.parse(
    await fs.readFile(path.join(stateDir, 'state.json'), 'utf8'),
  );
  assert.equal(Object.keys(state.pending).length, 0);
  assert.equal(state.decisions[created.request_id].status, 'expired');
});

test('listen filters unauthorized senders, parses commands and persists offset', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates([
    textUpdate(10, '/status should not pass', { fromId: 999999 }),
    textUpdate(11, '/status now', { username: 'owner' }),
    textUpdate(12, 'plain question'),
  ]);
  const first = await listen({
    config,
    stateDir,
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(first.ok, true);
  assert.equal(first.ignored_unauthorized, 1);
  assert.equal(first.messages.length, 2);
  assert.equal(first.messages[0].command, '/status');
  assert.equal(first.messages[0].args, 'now');
  assert.equal(first.messages[1].command, null);
  assert.equal(first.messages[1].text, 'plain question');
  assert.equal(first.offset, 13);

  mock.pushUpdates([]);
  const second = await listen({
    config,
    stateDir,
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(second.messages.length, 0);
  assert.equal(second.offset, 13);
  const getUpdates = mock.callsOf('getUpdates');
  assert.equal(getUpdates[1].payload.offset, 13);
});

test('messages received during approval wait are queued for the next listen', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Approve report send?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates([
    approvalCallback(20, pending.request_id, 'approve'),
    textUpdate(21, '/run next-step', { username: 'owner' }),
  ]);
  const decision = await waitApproval({
    config,
    stateDir,
    requestId: pending.request_id,
    waitSeconds: 5,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(decision.status, 'approved');

  const queued = await listen({
    config,
    stateDir,
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(queued.messages.length, 1);
  assert.equal(queued.messages[0].command, '/run');
  assert.equal(queued.messages[0].args, 'next-step');
  const getUpdatesCount = mock.callsOf('getUpdates').length;
  assert.equal(getUpdatesCount, 1, 'Queued inbox must be returned without another poll');
});

test('listen long-poll returns as soon as an authorized message arrives', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates([], [textUpdate(30, '/ping')]);
  const result = await listen({
    config,
    stateDir,
    waitSeconds: 5,
    fetchImpl: mock.fetchImpl,
    sleepImpl: async () => {},
  });
  assert.equal(result.messages.length, 1);
  assert.equal(result.messages[0].command, '/ping');
  assert.equal(result.timed_out, false);
  assert.equal(mock.callsOf('getUpdates').length, 2);
});

test('listen --until-stop receives commands continuously until authorized /stop', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates(
    [textUpdate(80, '/status'), textUpdate(81, 'second command')],
    [textUpdate(82, '/stop')],
  );
  const result = await listen({
    config,
    stateDir,
    untilStop: true,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.ok, true);
  assert.equal(result.mode, 'until_stop');
  assert.equal(result.stopped, true);
  assert.equal(result.stop_request.update_id, 82);
  assert.equal(result.stop_request.command, '/stop');
  assert.equal(result.stop_request.chat_id, chatId);
  assert.equal(result.messages.length, 2);
  assert.equal(result.messages[0].command, '/status');
  assert.equal(result.messages[1].text, 'second command');
  assert.equal(result.offset, 83);
  assert.equal(result.timed_out, false);
  assert.equal(result.stop_acknowledged, true);
  const sends = mock.callsOf('sendMessage');
  assert.equal(sends.length, 1);
  assert.equal(sends[0].payload.chat_id, chatId);
  assert.match(sends[0].payload.text, /หยุดรับคำสั่ง/);
  const polls = mock.callsOf('getUpdates');
  assert.equal(polls.length, 2);
  assert.equal(polls[0].payload.offset, 0);
  assert.equal(polls[0].payload.timeout, 25);
  assert.equal(polls[1].payload.offset, 82);
  const state = JSON.parse(
    await fs.readFile(path.join(stateDir, 'state.json'), 'utf8'),
  );
  assert.equal(state.inbox.length, 0);
  assert.equal(state.offset, 83);
});

test('listen --until-stop ignores unauthorized /stop and keeps waiting', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates(
    [textUpdate(90, '/stop', { fromId: 999999 })],
    [textUpdate(91, '/stop@rmz_test_bot')],
  );
  const result = await listen({
    config,
    stateDir,
    untilStop: true,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.stopped, true);
  assert.equal(result.stop_request.update_id, 91);
  assert.equal(result.ignored_unauthorized, 1);
  assert.equal(result.messages.length, 0);
  assert.equal(result.offset, 92);
});

test('listen --until-stop resolves approval callbacks before stopping on /stop', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Approve while continuously listening?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates(
    [approvalCallback(95, pending.request_id, 'approve')],
    [textUpdate(96, '/stop')],
  );
  const result = await listen({
    config,
    stateDir,
    untilStop: true,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.stopped, true);
  assert.equal(result.stop_request.update_id, 96);
  assert.equal(result.approvals_resolved.length, 1);
  assert.equal(result.approvals_resolved[0].request_id, pending.request_id);
  assert.equal(result.approvals_resolved[0].status, 'approved');
  assert.equal(result.messages.length, 0);
  assert.equal(mock.callsOf('answerCallbackQuery').length, 1);
  assert.equal(mock.callsOf('editMessageText').length, 1);
});

test('bounded listen stops early when authorized /stop arrives', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates([textUpdate(100, '/stop')]);
  const result = await listen({
    config,
    stateDir,
    waitSeconds: 10,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.stopped, true);
  assert.equal(result.timed_out, false);
  assert.equal(result.stop_request.update_id, 100);
  assert.equal(result.messages.length, 0);
  assert.equal(mock.callsOf('getUpdates').length, 1);
});

test('listen --until-stop with pre-existing inbox returns queued messages at stop', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  const pending = await requestApproval({
    config,
    stateDir,
    text: 'Approve before continuous listen?',
    waitSeconds: 0,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates([
    approvalCallback(110, pending.request_id, 'approve'),
    textUpdate(111, '/queued'),
  ]);
  await waitApproval({
    config,
    stateDir,
    requestId: pending.request_id,
    waitSeconds: 5,
    fetchImpl: mock.fetchImpl,
  });
  mock.pushUpdates([textUpdate(112, '/stop')]);
  const result = await listen({
    config,
    stateDir,
    untilStop: true,
    fetchImpl: mock.fetchImpl,
  });
  assert.equal(result.stopped, true);
  assert.equal(result.messages.length, 1);
  assert.equal(result.messages[0].command, '/queued');
});

test('discover lists recent chats without acknowledging updates', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const mock = createTelegramMock();
  mock.pushUpdates([
    textUpdate(40, '/start'),
    textUpdate(41, 'hello', { fromId: 555002, username: 'second' }),
  ]);
  const result = await discoverChats({ config, fetchImpl: mock.fetchImpl });
  assert.equal(result.ok, true);
  assert.equal(result.chats.length, 1);
  assert.equal(result.chats[0].chat_id, chatId);
  assert.deepEqual(result.chats[0].user_ids, [userId, '555002']);
  await assert.rejects(fs.access(path.join(stateDir, 'state.json')));
});

test('API errors and active poll locks are reported without leaking the token', async (t) => {
  const { config, stateDir } = await createWorkspace(t);
  const failingFetch = async () =>
    new Response(
      JSON.stringify({
        ok: false,
        error_code: 401,
        description: `Unauthorized token ${token}`,
      }),
      { status: 401, headers: { 'content-type': 'application/json' } },
    );
  await assert.rejects(whoami({ config, fetchImpl: failingFetch }), (error) => {
    assert.match(error.message, /Telegram getMe failed \(401\)/);
    assert.equal(error.message.includes(token), false);
    return true;
  });
  const networkFetch = async () => {
    const error = new Error(`connect failed https://api.telegram.org/bot${token}/getMe`);
    error.name = 'TypeError';
    throw error;
  };
  await assert.rejects(whoami({ config, fetchImpl: networkFetch }), (error) => {
    assert.match(error.message, /request failed \(TypeError\)/);
    assert.equal(error.message.includes(token), false);
    return true;
  });

  await fs.mkdir(stateDir, { recursive: true });
  await fs.writeFile(
    path.join(stateDir, 'poll.lock'),
    JSON.stringify({ pid: process.pid, token: 'other', created_at: new Date().toISOString() }),
  );
  await assert.rejects(
    listen({ config, stateDir, waitSeconds: 0, fetchImpl: createTelegramMock().fetchImpl }),
    /Another telegram-channel poller is active/,
  );
  await fs.rm(path.join(stateDir, 'poll.lock'));
});
