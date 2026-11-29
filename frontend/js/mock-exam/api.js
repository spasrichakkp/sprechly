/* Modelltest: calls to /api/mira/mock-exam (create, prepare, autosave, submit, history). */

import { SECTION_ORDER } from './model.js';

const BASE = '/api/mira/mock-exam';

export const api = {
  async request(path, { method = 'GET', body } = {}) {
    try {
      const resp = await this.fetchImpl(`${BASE}${path}`, {
        method,
        headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const detail = typeof data.detail === 'string' ? data.detail : 'Der Server hat die Anfrage abgelehnt.';
        return { ok: false, status: resp.status, error: detail, body: data };
      }
      return { ok: true, status: resp.status, body: data };
    } catch (err) {
      console.warn('[Modelltest] Request failed:', err);
      return { ok: false, status: 0, error: 'Keine Verbindung zum Server.', body: {} };
    }
  },

  async loadHistory() {
    const result = await this.request(`/papers?level=${this.level}`);
    this.history = result.ok && Array.isArray(result.body) ? result.body : [];
    this.historyError = result.ok ? '' : result.error;
    if (this.view === 'home') this.renderHistory();
  },

  /* Autosave one Teil a moment after the last change. */
  scheduleSave(sectionKey) {
    this.win.clearTimeout?.(this.saveTimers[sectionKey]);
    this.saveTimers[sectionKey] = this.win.setTimeout?.(() => void this.flushSave(sectionKey), 700);
  },

  async flushSave(sectionKey) {
    this.win.clearTimeout?.(this.saveTimers[sectionKey]);
    delete this.saveTimers[sectionKey];
    if (!this.paper || this.sectionOf(sectionKey)?.status === 'scored') return;
    const revision = this.nextRevision(sectionKey);
    const result = await this.request(`/papers/${this.paper.id}/sections/${sectionKey}/answers`, {
      method: 'PUT',
      body: { revision, answers: this.answers[sectionKey] || {} },
    });
    if (!result.ok && result.status !== 409) console.warn('[Modelltest] Autosave failed:', result.error);
  },

  nextRevision(sectionKey) {
    const stored = this.sectionOf(sectionKey)?.revision || 0;
    this.revisions[sectionKey] = Math.max(this.revisions[sectionKey] || 0, stored) + 1;
    this.storeDraft();
    return this.revisions[sectionKey];
  },

  sectionOf(sectionKey) {
    return this.paper?.sections.find(section => section.section === sectionKey) || null;
  },

  /* Keep the server's view of a Teil (content arrives with prepare). A Teil the learner
     switched to in practice joins the paper, in telc order. */
  replaceSection(view) {
    if (!this.paper) return;
    if (this.sectionOf(view.section)) {
      this.paper.sections = this.paper.sections.map(section => (section.section === view.section ? view : section));
    } else if (this.paper.mode === 'practice' && this.paper.status === 'open') {
      this.paper.sections = [...this.paper.sections, view]
        .sort((a, b) => SECTION_ORDER.indexOf(a.section) - SECTION_ORDER.indexOf(b.section));
      this.answers[view.section] = { ...(view.answers || {}), ...(this.answers[view.section] || {}) };
    }
  },

  /* Hand in Teile with their latest answers; returns the scored paper or null. */
  async submitSections(sectionKeys) {
    const answers = {};
    for (const key of sectionKeys) {
      this.win.clearTimeout?.(this.saveTimers[key]);
      delete this.saveTimers[key];
      answers[key] = { revision: this.nextRevision(key), answers: this.answers[key] || {} };
    }
    const result = await this.request(`/papers/${this.paper.id}/submit`, {
      method: 'POST',
      body: { sections: sectionKeys, answers },
    });
    if (!result.ok) {
      this.showNotice(result.error);
      return null;
    }
    return result.body;
  },
};
