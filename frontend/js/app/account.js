/* Settings → Dein Konto (logout, password, own OpenRouter key) and, for admins, invites and accounts. */

import { escapeHTML } from '../shared/html.js';
import { logOut } from '../shared/account.js';

const INVITE_STATUS = Object.freeze({
  active: 'Offen',
  used_up: 'Verwendet',
  expired: 'Abgelaufen',
  revoked: 'Zurückgezogen',
});

function formatDate(value) {
  if (!value) return '–';
  // The server sends naive UTC timestamps.
  const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
  return date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

async function detailOf(response, fallback) {
  const body = await response.json().catch(() => null);
  return typeof body?.detail === 'string' ? body.detail : fallback;
}

// Older versions kept an optional OpenRouter key only in this browser.
const LEGACY_KEY_STORAGE = 'mira_openrouter_key';

function setMessage(id, text, isError = false) {
  const element = document.getElementById(id);
  if (!element) return;
  element.textContent = text;
  element.classList.toggle('error', isError);
}

export const account = {
  renderAccount() {
    const current = this.account;
    const summary = document.getElementById('account-summary');
    if (summary && current) {
      summary.textContent = `Angemeldet als ${current.display_name} (@${current.username})${current.is_admin ? ' · Admin' : ''}.`;
    }
    const adminCard = document.getElementById('admin-card');
    if (adminCard) adminCard.hidden = !current?.is_admin;
    if (current?.is_admin) void this.loadAdminData();
    void this.loadOpenRouterKey();
  },

  /* The account's own OpenRouter key: every AI feature runs on it. The server only
     says whether one is saved and its last four characters. */
  hasOpenRouterKey() {
    return this.account?.openrouter_key_configured !== false;
  },

  async loadOpenRouterKey() {
    const response = await fetch('/api/auth/openrouter-key').catch(() => null);
    if (!response?.ok) {
      this.renderOpenRouterKey(null);
      return;
    }
    let status = await response.json();
    if (!status.configured) status = (await this.moveBrowserOpenRouterKey()) || status;
    this.renderOpenRouterKey(status);
  },

  // A key saved only in this browser by an older version moves to the account once.
  async moveBrowserOpenRouterKey() {
    let legacy = null;
    try { legacy = localStorage.getItem(LEGACY_KEY_STORAGE); } catch (_) { return null; }
    if (!legacy) return null;
    const response = await fetch('/api/auth/openrouter-key', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: legacy }),
    }).catch(() => null);
    // Keep it for a later try only while OpenRouter cannot be reached.
    if (response && response.status !== 503) {
      try { localStorage.removeItem(LEGACY_KEY_STORAGE); } catch (_) { /* storage blocked */ }
    }
    return response?.ok ? response.json() : null;
  },

  renderOpenRouterKey(status) {
    const label = document.getElementById('openrouter-key-status');
    const remove = document.getElementById('btn-remove-openrouter-key');
    if (status && this.account) this.account.openrouter_key_configured = status.configured;
    if (!label) return;
    if (!status) {
      label.dataset.state = 'unknown';
      label.textContent = 'Der Status konnte nicht geladen werden.';
    } else if (status.configured) {
      label.dataset.state = 'saved';
      label.textContent = `✓ Schlüssel gespeichert (endet auf ${status.hint || '…'}).`;
    } else {
      label.dataset.state = 'missing';
      label.textContent = 'Kein Schlüssel gespeichert: Live-Gespräche, Auswertungen und die Tafel funktionieren erst mit deinem eigenen Schlüssel.';
    }
    if (remove) remove.hidden = !status?.configured;
  },

  async saveOpenRouterKey() {
    const input = document.getElementById('openrouter-key-input');
    const button = document.getElementById('btn-save-openrouter-key');
    const value = input?.value.trim();
    if (!value) {
      setMessage('openrouter-key-message', 'Bitte füge deinen Schlüssel ein.', true);
      return;
    }
    if (button) button.disabled = true;
    setMessage('openrouter-key-message', 'Schlüssel wird bei OpenRouter geprüft…');
    const response = await fetch('/api/auth/openrouter-key', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: value }),
    }).catch(() => null);
    if (button) button.disabled = false;
    if (response?.ok) {
      input.value = '';
      this.renderOpenRouterKey(await response.json());
      setMessage('openrouter-key-message', 'Gespeichert. Mira nutzt ab jetzt deinen Schlüssel.');
      return;
    }
    setMessage('openrouter-key-message', response ? await detailOf(response, 'Der Schlüssel wurde nicht gespeichert.') : 'Keine Verbindung zum Server.', true);
  },

  async removeOpenRouterKey() {
    if (!window.confirm('Deinen OpenRouter-Schlüssel entfernen? Live-Gespräche und Auswertungen funktionieren dann nicht mehr.')) return;
    const response = await fetch('/api/auth/openrouter-key', { method: 'DELETE' }).catch(() => null);
    if (response?.ok) {
      this.renderOpenRouterKey(await response.json());
      setMessage('openrouter-key-message', 'Schlüssel entfernt.');
      return;
    }
    setMessage('openrouter-key-message', 'Der Schlüssel wurde nicht entfernt.', true);
  },

  bindAccountEvents() {
    document.getElementById('btn-logout')?.addEventListener('click', () => {
      if (this.exam?.isExamRunning && !window.confirm('Eine Prüfungsrunde läuft noch. Trotzdem abmelden?')) return;
      void logOut();
    });
    document.getElementById('password-form')?.addEventListener('submit', event => {
      event.preventDefault();
      void this.changePassword(event.target);
    });
    document.getElementById('openrouter-key-form')?.addEventListener('submit', event => {
      event.preventDefault();
      void this.saveOpenRouterKey();
    });
    document.getElementById('btn-remove-openrouter-key')?.addEventListener('click', () => void this.removeOpenRouterKey());
    document.getElementById('invite-form')?.addEventListener('submit', event => {
      event.preventDefault();
      void this.createInvite();
    });
    document.getElementById('btn-copy-invite')?.addEventListener('click', () => this.copyInviteLink());
    document.getElementById('invite-table')?.addEventListener('click', event => {
      const button = event.target.closest('button[data-revoke]');
      if (button) void this.revokeInvite(Number(button.dataset.revoke));
    });
    document.getElementById('account-table')?.addEventListener('click', event => {
      const button = event.target.closest('button[data-account]');
      if (button) void this.setAccountActive(Number(button.dataset.account), button.dataset.active === 'true');
    });
  },

  async changePassword(form) {
    const current = document.getElementById('pw-current');
    const next = document.getElementById('pw-new');
    const response = await fetch('/api/auth/password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ current_password: current.value, new_password: next.value }),
    }).catch(() => null);
    if (response?.ok) {
      form.reset();
      setMessage('password-message', 'Passwort geändert. Andere Anmeldungen wurden beendet.');
      return;
    }
    setMessage('password-message', response ? await detailOf(response, 'Das Passwort wurde nicht geändert.') : 'Keine Verbindung zum Server.', true);
  },

  async loadAdminData() {
    try {
      const [invites, accounts] = await Promise.all([fetch('/api/auth/invites'), fetch('/api/auth/accounts')]);
      if (invites.ok) this.renderInvites(await invites.json());
      if (accounts.ok) this.renderAccounts(await accounts.json());
    } catch (err) {
      console.warn('[MiraApp] Could not load invites and accounts:', err);
    }
  },

  renderInvites(invites) {
    const table = document.getElementById('invite-table');
    if (!table) return;
    const head = '<tr><th>Code</th><th>Für</th><th>Status</th><th>Genutzt</th><th>Gültig bis</th><th></th></tr>';
    const rows = invites.map(invite => `
      <tr>
        <td><code>${escapeHTML(invite.code_hint)}-…</code></td>
        <td>${escapeHTML(invite.note || '–')}</td>
        <td><span class="status-pill ${escapeHTML(invite.status)}">${INVITE_STATUS[invite.status] || escapeHTML(invite.status)}</span></td>
        <td>${invite.use_count}/${invite.max_uses}${invite.used_by.length ? ` · ${escapeHTML(invite.used_by.join(', '))}` : ''}</td>
        <td>${formatDate(invite.expires_at)}</td>
        <td>${invite.status === 'active' ? `<button type="button" data-revoke="${invite.id}">Zurückziehen</button>` : ''}</td>
      </tr>`);
    table.innerHTML = head + (rows.join('') || '<tr><td class="empty" colspan="6">Noch keine Einladungen.</td></tr>');
  },

  renderAccounts(accounts) {
    const table = document.getElementById('account-table');
    if (!table) return;
    const head = '<tr><th>Name</th><th>Benutzername</th><th>Rolle</th><th>Status</th><th>Letzte Anmeldung</th><th></th></tr>';
    const rows = accounts.map(row => {
      const self = row.id === this.account?.id;
      const toggle = self ? '' : `<button type="button" data-account="${row.id}" data-active="${!row.is_active}">${row.is_active ? 'Deaktivieren' : 'Aktivieren'}</button>`;
      return `
      <tr>
        <td>${escapeHTML(row.display_name)}</td>
        <td>@${escapeHTML(row.username)}</td>
        <td>${row.role === 'admin' ? 'Admin' : 'Lernende'}</td>
        <td><span class="status-pill ${row.is_active ? 'active' : 'inactive'}">${row.is_active ? 'Aktiv' : 'Deaktiviert'}</span></td>
        <td>${formatDate(row.last_login)}</td>
        <td>${toggle}</td>
      </tr>`;
    });
    table.innerHTML = head + rows.join('');
  },

  async createInvite() {
    const number = (id, fallback) => Number.parseInt(document.getElementById(id)?.value, 10) || fallback;
    const response = await fetch('/api/auth/invites', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        note: document.getElementById('invite-note')?.value.trim() || null,
        max_uses: number('invite-uses', 1),
        expires_in_days: number('invite-days', 14),
      }),
    }).catch(() => null);
    if (!response?.ok) {
      setMessage('invite-message', response ? await detailOf(response, 'Die Einladung wurde nicht erstellt.') : 'Keine Verbindung zum Server.', true);
      return;
    }
    const created = await response.json();
    document.getElementById('invite-created-code').textContent = created.code;
    document.getElementById('invite-created-link').value = created.link;
    document.getElementById('invite-created').hidden = false;
    document.getElementById('invite-note').value = '';
    setMessage('invite-message', 'Einladung erstellt. Der Code wird nur jetzt angezeigt.');
    await this.loadAdminData();
  },

  async copyInviteLink() {
    const input = document.getElementById('invite-created-link');
    if (!input?.value) return;
    try {
      await navigator.clipboard.writeText(input.value);
      setMessage('invite-message', 'Link kopiert.');
    } catch (_) {
      input.select();
      setMessage('invite-message', 'Bitte kopiere den markierten Link.');
    }
  },

  async revokeInvite(inviteId) {
    if (!window.confirm('Diese Einladung zurückziehen? Der Code funktioniert danach nicht mehr.')) return;
    const response = await fetch(`/api/auth/invites/${inviteId}/revoke`, { method: 'POST' }).catch(() => null);
    if (!response?.ok) setMessage('invite-message', 'Die Einladung wurde nicht zurückgezogen.', true);
    await this.loadAdminData();
  },

  async setAccountActive(userId, active) {
    if (!active && !window.confirm('Dieses Konto deaktivieren? Die Person wird sofort abgemeldet; ihre Daten bleiben erhalten.')) return;
    const response = await fetch(`/api/auth/accounts/${userId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_active: active }),
    }).catch(() => null);
    if (!response?.ok) setMessage('invite-message', response ? await detailOf(response, 'Das Konto wurde nicht geändert.') : 'Keine Verbindung zum Server.', true);
    await this.loadAdminData();
  },
};
