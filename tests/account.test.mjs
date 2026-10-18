import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ACCOUNT_KEY,
  adoptAccountStorage,
  clearAccountStorage,
  loadAccount,
  redirectOn401,
} from '../frontend/js/shared/account.js';

function memoryStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: key => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: key => data.delete(key),
    data,
  };
}

function fakeWindow(fetchImpl) {
  const win = { location: { href: 'http://localhost:8000/', replaced: null }, fetch: fetchImpl };
  win.location.replace = url => { win.location.replaced = url; };
  return win;
}

test('a browser used before logins keeps its cache for the first account', () => {
  const storage = memoryStorage({ mira_b1_exam_sessions: '[1]', sprechly_theme: 'dark' });
  adoptAccountStorage(7, storage);
  assert.equal(storage.getItem('mira_b1_exam_sessions'), '[1]');
  assert.equal(storage.getItem(ACCOUNT_KEY), '7');
});

test("another account on the same browser never sees the previous account's cache", () => {
  const storage = memoryStorage({
    [ACCOUNT_KEY]: '7',
    mira_b1_exam_sessions: '[1]',
    mira_openrouter_key: 'sk-or-private',
    sprechly_theme: 'dark',
    mira_preferred_mic: 'usb',
  });
  adoptAccountStorage(8, storage);
  assert.equal(storage.getItem('mira_b1_exam_sessions'), null);
  assert.equal(storage.getItem('mira_openrouter_key'), null);
  assert.equal(storage.getItem(ACCOUNT_KEY), '8');
  // Device preferences stay.
  assert.equal(storage.getItem('sprechly_theme'), 'dark');
  assert.equal(storage.getItem('mira_preferred_mic'), 'usb');

  storage.setItem('mira_b1_exam_sessions', '[2]');
  adoptAccountStorage(8, storage);
  assert.equal(storage.getItem('mira_b1_exam_sessions'), '[2]');
});

test('logging out clears the account cache and its marker', () => {
  const storage = memoryStorage({ [ACCOUNT_KEY]: '8', mira_b1_exam_transcripts: '{}', sprechly_theme: 'light' });
  clearAccountStorage(storage);
  assert.deepEqual([...storage.data.keys()], ['sprechly_theme']);
});

test('without a login the app opens the login page instead of starting', async () => {
  const win = fakeWindow();
  const account = await loadAccount(async () => ({ status: 401, ok: false }), win);
  assert.equal(account, null);
  assert.equal(win.location.replaced, '/login');

  const signedIn = fakeWindow();
  const me = { id: 3, username: 'aylin' };
  assert.deepEqual(await loadAccount(async () => ({ status: 200, ok: true, json: async () => me }), signedIn), me);
  assert.equal(signedIn.location.replaced, null);
});

test('a login that ends while the app is open leads back to the login page', async () => {
  const statuses = { '/api/mira/profile': 401, '/api/auth/login': 401, '/api/mira/turn': 200 };
  const win = fakeWindow(async url => ({ status: statuses[url] }));
  redirectOn401(win);
  await win.fetch('/api/auth/login');
  assert.equal(win.location.replaced, null);
  await win.fetch('/api/mira/turn');
  assert.equal(win.location.replaced, null);
  await win.fetch('/api/mira/profile');
  assert.equal(win.location.replaced, '/login');
});

test('an OpenRouter key kept only in this browser moves to the account once', async () => {
  const { account } = await import('../frontend/js/app/account.js');
  const storage = memoryStorage({ mira_openrouter_key: 'sk-or-v1-old-browser-key-0000' });
  const sent = [];
  globalThis.localStorage = storage;
  globalThis.fetch = async (url, init) => {
    sent.push({ url, init });
    return { ok: true, status: 200, json: async () => ({ configured: true, hint: '…0000' }) };
  };
  const status = await account.moveBrowserOpenRouterKey.call({});
  assert.deepEqual(status, { configured: true, hint: '…0000' });
  assert.equal(sent[0].url, '/api/auth/openrouter-key');
  assert.equal(sent[0].init.method, 'PUT');
  assert.equal(JSON.parse(sent[0].init.body).api_key, 'sk-or-v1-old-browser-key-0000');
  assert.equal(storage.getItem('mira_openrouter_key'), null);
  assert.equal(await account.moveBrowserOpenRouterKey.call({}), null); // nothing left to move
  delete globalThis.localStorage;
  delete globalThis.fetch;
});
