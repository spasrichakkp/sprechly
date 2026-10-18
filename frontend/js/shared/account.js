/* The logged-in account in the browser: who it is, keeping one account's browser cache
   away from the next account on the same browser, and going back to the login page. */

// Which account the account-scoped keys below belong to.
export const ACCOUNT_KEY = 'sprechly_account';

// Learner data cached in this browser. Device preferences (theme, microphone, voice)
// are not listed: they belong to the browser, not to an account.
// Shown when an AI feature is started before the account has saved its own OpenRouter key.
export const MISSING_KEY_HINT = 'Für Mira brauchst du einen eigenen OpenRouter-Schlüssel. Hinterlege ihn unter Einstellungen → Dein Konto.';

export const ACCOUNT_SCOPED_KEYS = Object.freeze([
  'mira_b1_exam_sessions',
  'mira_b1_exam_transcripts',
  'mira_b1_exam_session_starts',
  'mira_openrouter_key',
  'mira_openrouter_model',
  'mira_expl_lang',
  'mira_conversation_mode',
  'sprechly_mock_exam_draft',
]);

export function clearAccountStorage(storage = globalThis.localStorage) {
  try {
    ACCOUNT_SCOPED_KEYS.forEach(key => storage.removeItem(key));
    storage.removeItem(ACCOUNT_KEY);
  } catch (_) { /* storage blocked: nothing cached */ }
}

/* Before the app reads its cache: a different account than last time starts with an
   empty cache, so it never uploads or shows the previous account's practice rounds.
   A browser without a marker (used before logins existed) keeps its cache: it
   belonged to the one local learner, whose account is the first to log in here. */
export function adoptAccountStorage(accountId, storage = globalThis.localStorage) {
  try {
    const previous = storage.getItem(ACCOUNT_KEY);
    if (previous !== null && previous !== String(accountId)) clearAccountStorage(storage);
    storage.setItem(ACCOUNT_KEY, String(accountId));
  } catch (_) { /* storage blocked: nothing cached */ }
}

export function goToLogin(win = globalThis.window) {
  win.location.replace('/login');
}

// The logged-in account, or null (and the login page opens) without a valid login.
export async function loadAccount(fetchImpl = globalThis.fetch, win = globalThis.window) {
  const response = await fetchImpl('/api/auth/me', { credentials: 'same-origin' });
  if (response.status === 401) {
    goToLogin(win);
    return null;
  }
  if (!response.ok) throw new Error(`Account check failed (${response.status})`);
  return response.json();
}

/* A login that ends while the app is open (logged out elsewhere, password changed,
   account deactivated) answers API calls with 401: open the login page then. */
export function redirectOn401(win = globalThis.window) {
  const original = win.fetch.bind(win);
  win.fetch = async (input, init) => {
    const response = await original(input, init);
    const url = typeof input === 'string' ? input : input?.url || '';
    if (response.status === 401 && /^\/api\/(?!auth\/(login|register))/.test(new URL(url, win.location.href).pathname)) {
      goToLogin(win);
    }
    return response;
  };
}

export async function logOut(fetchImpl = globalThis.fetch, win = globalThis.window) {
  try {
    await fetchImpl('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
  } finally {
    clearAccountStorage(win.localStorage);
    goToLogin(win);
  }
}
