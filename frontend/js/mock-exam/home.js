/* Schriftliche Prüfung start page: the full simulation, single Teile to practise, the
   history; and starting, reopening and resuming papers. */

import { newPaperId } from './model.js';
import { heroHTML, heroNote, historyHTML, homeViewsHTML, modulesHTML } from './home-view.js';

export const home = {
  renderHome() {
    this.view = 'home';
    this.setExamChrome(false);
    this.root.innerHTML = `
      <div class="mx-home">
        <p class="mx-live" aria-live="polite"></p>
        ${heroHTML(this.level)}
        ${homeViewsHTML(this.homeView)}
        <div id="mx-view-practice"${this.homeView === 'history' ? ' hidden' : ''}>
          <p class="mx-muted">Einzelne Teile ohne Zeitlimit. In der Übung wechselst du oben zu jedem anderen Modul; Mira schreibt ihn beim ersten Öffnen.</p>
          <div id="mx-modules" class="mx-modules"></div>
        </div>
        <div id="mx-view-history"${this.homeView === 'history' ? '' : ' hidden'}><div id="mx-history"></div></div>
        <p class="mx-disclaimer">Übungsergebnis von Mira (KI) im telc-Format, keine offizielle telc-Bewertung und kein Zertifikat. Die mündliche Prüfung übst du im Tab „${this.level} Mündliche Prüfung“.</p>
        <p class="mx-notice" id="mx-notice" hidden></p>
      </div>`;
    this.renderHistory();
  },

  /* Everything on the start page that depends on the saved papers. */
  renderHistory() {
    const parts = {
      '#mx-hero-note': () => heroNote(this.history),
      '#mx-modules': () => modulesHTML(this.level, this.history),
      '#mx-history': () => historyHTML(this.history, this.historyFilter, this.historyError),
      '#mx-count': () => String(this.history.length),
    };
    for (const [selector, html] of Object.entries(parts)) {
      const box = this.root.querySelector(selector);
      if (box) box.innerHTML = html();
    }
  },

  showHomeView(view) {
    this.homeView = view === 'history' ? 'history' : 'practice';
    for (const name of ['practice', 'history']) {
      const panel = this.root.querySelector(`#mx-view-${name}`);
      if (panel) panel.hidden = name !== this.homeView;
    }
    for (const button of this.root.querySelectorAll('[data-action="home-view"]')) {
      button.setAttribute('aria-pressed', String(button.dataset.value === this.homeView));
    }
  },

  filterHistory(filter) {
    this.historyFilter = filter;
    this.renderHistory();
    this.root.querySelector(`[data-action="history-filter"][data-value="${filter}"]`)?.focus?.();
  },

  showNotice(text) {
    const notice = this.root.querySelector('#mx-notice');
    if (!notice) return;
    notice.textContent = text || '';
    notice.hidden = !text;
  },

  async startPaper(mode, sections) {
    if (this.busy) return;
    if (mode === 'full' && !this.win.confirm?.('Mira erstellt jetzt alle Prüfungsteile (meist ein bis zwei Minuten, ein paar Cent auf deinem OpenRouter-Schlüssel). Die Zeit läuft erst, wenn du danach „Prüfung beginnen“ wählst. Dann läuft eine Uhr für alle Module (etwa 2,5 Stunden). Jetzt erstellen?')) {
      return;
    }
    this.busy = true;
    try {
      const result = await this.request('/papers', { method: 'POST', body: { id: newPaperId(), mode, sections } });
      if (!result.ok) {
        this.showNotice(result.error);
        return;
      }
      this.loadPaper(result.body, {});
    } finally {
      this.busy = false;
    }
  },

  async openPaper(paperId) {
    const result = await this.request(`/papers/${encodeURIComponent(paperId)}`);
    if (!result.ok) {
      this.showNotice(result.error);
      return;
    }
    const draft = this.readDraft();
    this.loadPaper(result.body, draft?.paperId === paperId ? draft : {});
  },

  /* Show a paper: the results when it is scored; before it started (a full paper without a
     clock, a practice paper without any written Teil), the preparation; else the Teil the
     learner was on (missing Teile are then prepared in the background). */
  loadPaper(paper, draft) {
    this.paper = paper;
    this.answers = {};
    this.revisions = draft.revisions || {};
    for (const section of paper.sections) {
      this.answers[section.section] = { ...(section.answers || {}), ...((draft.answers || {})[section.section] || {}) };
    }
    this.startedAt = draft.startedAt || null;
    this.errors = {};
    if (paper.status === 'scored' || (paper.mode === 'practice' && paper.sections.every(s => s.status === 'scored'))) {
      this.clearDraft();
      this.renderResults();
      return;
    }
    this.storeDraft();
    const started = paper.mode === 'full' ? Boolean(this.startedAt) : paper.sections.some(section => section.content);
    if (!started && (paper.mode === 'full' || this.unpreparedSections().length)) {
      this.preparation = this.prepareAll();
      return;
    }
    const open = paper.sections.filter(section => section.status !== 'scored').map(section => section.section);
    const start = open.includes(draft.current) ? draft.current : open[0];
    this.startClock();
    void this.openSection(start);
    if (this.unpreparedSections().length) this.preparation = this.prepareAll({ quiet: true });
  },

  async resumeDraft() {
    const draft = this.readDraft();
    if (!draft?.paperId) return false;
    const result = await this.request(`/papers/${encodeURIComponent(draft.paperId)}`);
    if (!result.ok || result.body.status !== 'open') {
      this.clearDraft();
      return false;
    }
    this.loadPaper(result.body, draft);
    return true;
  },

  goHome() {
    if (this.isRunning && this.view !== 'preparing' && !this.win.confirm?.('Die Prüfung läuft weiter, auch wenn du die Übersicht öffnest. Deine Antworten sind gespeichert. Zur Übersicht?')) {
      return;
    }
    this.closePaper();
    void this.loadHistory();
  },

  closePaper() {
    for (const key of Object.keys(this.saveTimers)) void this.flushSave(key);
    this.stopClock();
    this.stopClip();
    for (const url of Object.values(this.audio.urls)) this.win.URL?.revokeObjectURL?.(url);
    this.audio = { player: null, playing: null, urls: {}, plays: {}, loaded: new Set(), pending: new Map() };
    if (this.paper?.status !== 'open' || this.paper?.mode === 'practice') this.clearDraft();
    this.paper = null;
    this.current = null;
    this.renderHome();
  },
};
