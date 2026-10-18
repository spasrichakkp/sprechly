/* Modelltest start page: the full simulation, single Teile to practise, the history;
   and starting, reopening and resuming papers. */

import { escapeHTML } from '../shared/html.js';
import { SECTION_LABELS, SECTION_ORDER, formatPoints, newPaperId } from './model.js';

const PRACTICE_MAX = Object.freeze({
  lesen_1: 25, lesen_2: 25, lesen_3: 25, sprachbausteine_1: 15, sprachbausteine_2: 15,
  hoeren_1: 25, hoeren_2: 25, hoeren_3: 25, schreiben: 45,
});

function dateLabel(value) {
  if (!value) return '';
  const date = new Date(value.endsWith?.('Z') ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export const home = {
  renderHome() {
    this.view = 'home';
    this.setExamChrome(false);
    const hoerenMinutes = this.level === 'B2' ? 20 : 30;
    const tiles = SECTION_ORDER.map(key => {
      const label = SECTION_LABELS[key];
      return `
        <button type="button" class="mx-tile mx-tile--${label.skill}" data-action="start-practice" data-section="${key}">
          <span class="mx-tile-name">${escapeHTML(label.short)}</span>
          <span class="mx-tile-focus">${escapeHTML(label.focus)}</span>
          <span class="mx-tile-task">${escapeHTML(label.task)}</span>
          <span class="mx-tile-points">${PRACTICE_MAX[key]} Punkte</span>
        </button>`;
    }).join('');
    this.root.innerHTML = `
      <div class="mx-home">
        <p class="mx-live" aria-live="polite"></p>
        <header class="mx-hero">
          <p class="mx-kicker">telc Deutsch ${this.level} · Schriftliche Prüfung</p>
          <h2>Modelltest mit neuen Aufgaben bei jedem Start</h2>
          <p>Mira schreibt jeden Prüfungsteil neu im telc-Format und lässt ihn von einer zweiten KI
             blind lösen, bevor du ihn bekommst. Gewertet wird mit den telc-Punkten.</p>
        </header>
        <section class="mx-card mx-full">
          <div>
            <h3>Komplette schriftliche Prüfung</h3>
            <ol class="mx-blocks">
              <li><strong>Leseverstehen + Sprachbausteine</strong> · 90 Minuten · Teile 1–40</li>
              <li><strong>Hörverstehen</strong> · ca. ${hoerenMinutes} Minuten · Teile 41–60</li>
              <li><strong>Schriftlicher Ausdruck</strong> · 30 Minuten</li>
            </ol>
            <p class="mx-muted">225 Punkte · bestanden ab 135 Punkten (60 %). Die mündliche Prüfung übst du im Tab „${this.level} Prüfung“.</p>
          </div>
          <button type="button" class="mx-btn mx-btn--primary mx-start-btn" data-action="start-full">Prüfung starten</button>
        </section>
        <section class="mx-section">
          <h3>Einzelne Teile üben <span class="mx-muted">ohne Zeitlimit</span></h3>
          <div class="mx-tiles">${tiles}</div>
        </section>
        <section class="mx-section">
          <h3>Deine Modelltests</h3>
          <div id="mx-history" class="mx-history"><p class="mx-muted">Wird geladen …</p></div>
        </section>
        <p class="mx-disclaimer">Übungsergebnis von Mira (KI) im telc-Format, keine offizielle telc-Bewertung und kein Zertifikat.</p>
        <p class="mx-notice" id="mx-notice" hidden></p>
      </div>`;
    this.renderHistory();
  },

  renderHistory() {
    const box = this.root.querySelector('#mx-history');
    if (!box) return;
    if (!this.history.length) {
      box.innerHTML = '<p class="mx-muted">Noch kein Modelltest. Starte oben die komplette Prüfung oder einen einzelnen Teil.</p>';
      return;
    }
    box.innerHTML = this.history.map(paper => {
      const names = paper.mode === 'full' ? 'Komplette Prüfung'
        : paper.sections.map(key => SECTION_LABELS[key]?.short || key).join(', ');
      const scored = paper.status === 'scored' && paper.total_score !== null;
      const result = scored
        ? `<span class="mx-score">${formatPoints(paper.total_score)} / ${formatPoints(paper.max_score)}</span>
           ${paper.passed === true ? '<span class="mx-badge mx-badge--pass">bestanden</span>' : ''}
           ${paper.passed === false ? '<span class="mx-badge mx-badge--fail">nicht bestanden</span>' : ''}`
        : '<span class="mx-badge mx-badge--open">Fortsetzen →</span>';
      return `
        <button type="button" class="mx-history-row" data-action="open-paper" data-paper="${escapeHTML(paper.id)}">
          <span class="mx-history-date">${escapeHTML(dateLabel(paper.started_at))}</span>
          <span class="mx-history-name">${escapeHTML(names)}</span>
          <span class="mx-history-result">${result}</span>
        </button>`;
    }).join('');
  },

  showNotice(text) {
    const notice = this.root.querySelector('#mx-notice');
    if (!notice) return;
    notice.textContent = text || '';
    notice.hidden = !text;
  },

  async startPaper(mode, sections) {
    if (this.busy) return;
    if (mode === 'full' && !this.win.confirm?.('Mira erstellt jetzt alle Prüfungsteile (meist ein bis zwei Minuten, ein paar Cent auf deinem OpenRouter-Schlüssel). Die Zeit läuft erst, wenn du danach „Prüfung beginnen“ wählst. Die Prüfung dauert etwa 2,5 Stunden. Jetzt erstellen?')) {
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

  /* Show a paper: the results when it is scored; before it started, the preparation of
     every Teil; else its open Teil (missing Teile are then prepared in the background). */
  loadPaper(paper, draft) {
    this.paper = paper;
    this.answers = {};
    this.revisions = draft.revisions || {};
    for (const section of paper.sections) {
      this.answers[section.section] = { ...(section.answers || {}), ...((draft.answers || {})[section.section] || {}) };
    }
    this.blockStarts = draft.blockStarts || {};
    this.errors = {};
    if (paper.status === 'scored' || (paper.mode === 'practice' && paper.sections.every(s => s.status === 'scored'))) {
      this.clearDraft();
      this.renderResults();
      return;
    }
    this.storeDraft();
    const started = Object.keys(this.blockStarts).length > 0;
    if (!started && (paper.mode === 'full' || this.unpreparedSections().length)) {
      this.preparation = this.prepareAll();
      return;
    }
    const open = paper.sections.filter(section => section.status !== 'scored').map(section => section.section);
    const start = open.includes(draft.current) ? draft.current : open[0];
    if (paper.mode === 'full') this.startBlockFor(start);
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
    this.audio = { player: null, playing: null, urls: {}, plays: {}, loaded: new Set() };
    if (this.paper?.status !== 'open' || this.paper?.mode === 'practice') this.clearDraft();
    this.paper = null;
    this.current = null;
    this.renderHome();
  },
};
