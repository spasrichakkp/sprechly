/* Switching between this session's Tafel and earlier ones (read-only). */
import { escapeHTML as escapeHtml } from '../shared/html.js';
import { currentSessionLabel, pastSessionLabel } from './session-labels.js';

export const boardSessions = {
  isShowingCurrentSession() {
    return this.viewSessionId === this.currentSessionId;
  },

  async loadSessions() {
    try {
      const resp = await fetch('/api/mira/tafel/sessions');
      if (resp.ok) this.sessions = await resp.json();
    } catch (err) {
      console.warn('Could not load Tafel sessions:', err);
    }
    this.renderSessionPicker();
  },

  // New corrections change the counts in the picker; refresh once they settle.
  scheduleSessionsRefresh() {
    clearTimeout(this.sessionsRefreshTimer);
    this.sessionsRefreshTimer = setTimeout(() => this.loadSessions(), 1500);
  },

  sessionContaining(itemId) {
    return this.sessions.find(session => session.correction_ids.includes(itemId))?.id || null;
  },

  async showSession(sessionId) {
    const target = sessionId || this.currentSessionId;
    if (target === this.viewSessionId) return;
    this.viewSessionId = target;
    this.renderSessionPicker();
    await this.loadBoardItems();
  },

  renderSessionPicker() {
    if (!this.sessionSelect) return;
    const current = this.sessions.find(session => session.id === this.currentSessionId);
    const options = [{ id: this.currentSessionId, label: currentSessionLabel(this.currentSessionId, current) }];
    for (const session of this.sessions) {
      if (session.id !== this.currentSessionId) options.push({ id: session.id, label: pastSessionLabel(session) });
    }
    if (!options.some(option => option.id === this.viewSessionId)) {
      options.push({ id: this.viewSessionId, label: 'Frühere Sitzung' });
    }
    this.sessionSelect.innerHTML = options
      .map(option => `<option value="${escapeHtml(option.id)}">${escapeHtml(option.label)}</option>`)
      .join('');
    this.sessionSelect.value = this.viewSessionId;
  },

  updateEmptyHint() {
    if (!this.emptyHint) return;
    this.emptyHint.hidden = this.items.size > 0 || this.drawingStrokes.length > 0;
  },
};
