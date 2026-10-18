/* Login and invite-only registration (login.html). Both open the app on success. */

const $ = id => document.getElementById(id);

function showTab(name) {
  const register = name === 'register';
  $('tab-login').setAttribute('aria-selected', String(!register));
  $('tab-register').setAttribute('aria-selected', String(register));
  $('login-form').hidden = register;
  $('register-form').hidden = !register;
  $('auth-title').textContent = register ? 'Konto erstellen' : 'Willkommen zurück';
  $('auth-lead').textContent = register
    ? 'Du brauchst einen Einladungscode. Danach meldest du dich mit Benutzername und Passwort an.'
    : 'Sprich Deutsch mit Mira, deiner KI-Deutschlehrerin.';
  const first = !register ? $('login-username') : $('reg-invite').value ? $('reg-display-name') : $('reg-invite');
  first.focus();
}

function errorText(body, fallback) {
  const detail = body?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return 'Bitte fülle alle Felder aus.';
  return fallback;
}

async function submit(form, url, payload, messageId) {
  const message = $(messageId);
  const button = form.querySelector('button[type="submit"]');
  message.textContent = '';
  message.className = 'auth-message';
  button.disabled = true;
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(payload),
    });
    if (response.ok) {
      window.location.replace('/');
      return;
    }
    const body = await response.json().catch(() => null);
    message.textContent = errorText(body, 'Das hat nicht geklappt. Bitte versuche es erneut.');
    message.className = 'auth-message error';
  } catch (_) {
    message.textContent = 'Keine Verbindung zum Server. Bitte versuche es erneut.';
    message.className = 'auth-message error';
  } finally {
    button.disabled = false;
  }
}

async function loadRegistrationOptions() {
  try {
    const response = await fetch('/api/auth/registration-options');
    if (!response.ok) return;
    const options = await response.json();
    const select = $('reg-native-language');
    const placeholder = new Option('Bitte wählen …', '');
    placeholder.disabled = true;
    select.replaceChildren(placeholder, ...options.native_language_options.map(option => new Option(option.label, option.code)));
    select.value = '';
    $('reg-password').minLength = options.min_password_length;
    $('reg-password-hint').textContent = `Mindestens ${options.min_password_length} Zeichen.`;
  } catch (_) { /* the form still works; the server checks everything */ }
}

$('tab-login').addEventListener('click', () => showTab('login'));
$('tab-register').addEventListener('click', () => showTab('register'));

$('login-form').addEventListener('submit', event => {
  event.preventDefault();
  submit(event.target, '/api/auth/login', {
    username: $('login-username').value.trim(),
    password: $('login-password').value,
  }, 'login-message');
});

$('register-form').addEventListener('submit', event => {
  event.preventDefault();
  submit(event.target, '/api/auth/register', {
    invite_code: $('reg-invite').value.trim(),
    display_name: $('reg-display-name').value.trim(),
    native_language: $('reg-native-language').value,
    username: $('reg-username').value.trim().toLowerCase(),
    password: $('reg-password').value,
  }, 'register-message');
});

loadRegistrationOptions();
const params = new URLSearchParams(window.location.search);
const invite = params.get('invite');
if (invite) {
  $('reg-invite').value = invite;
  showTab('register');
} else if (params.has('register')) {
  showTab('register');
} else {
  $('login-username').focus();
}
