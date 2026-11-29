/* The top of the exam tab: the header with the full exam, the Teil cards and the two views. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';
import { pointsRange } from './oral-result.js';
import { partName, sectionBadge } from './sections.js';
import { EXAM_FORMATS } from './tasks.js';

const VERDICT_SHORT = { passed: 'Bestanden', failed: 'Noch nicht bestanden', open: 'Offen (Aussprache)' };

export const examLobby = {
  // B2 has two oral formats; the switch sits in the header.
  renderFormatSwitch() {
    if (!this.hasExamFormats()) return '';
    const locked = this.isExamRunning || this.full ? 'disabled' : '';
    return `
      <div class="exam-format-switch" role="group" aria-label="Prüfungsformat">
        <span class="exam-format-label">Format</span>
        ${EXAM_FORMATS.map(f => `
          <button type="button" class="exam-format-btn${f.id === this.examFormat ? ' active' : ''}" data-exam-format="${f.id}" aria-pressed="${f.id === this.examFormat}" ${locked}>${f.label}</button>`).join('')}
      </div>`;
  },

  hasFullExam() {
    return this.level === 'B2' && this.examFormat === 'telc';
  },

  renderHero() {
    const hero = this.heroPanel;
    if (!hero) return;
    const full = this.hasFullExam();
    const seconds = Object.values(this.topicsData || {}).reduce((sum, part) => sum + (part.duration_seconds || 0), 0);
    const facts = [
      ['story', '3 Teile'],
      ...(seconds ? [['clock', `ca. ${Math.round(seconds / 60)} Minuten`]] : []),
      ...(full ? [['clipboard', '20 Min. Vorbereitung'], ['trophy', '75 Punkte · bestanden ab 45']] : []),
    ];
    hero.innerHTML = `
      <div class="exam-hero-main">
        <p class="exam-hero-kicker">${icon('speak')} telc-orientiert · ${escapeHTML(this.level)}</p>
        <h2>Mündliche Prüfung</h2>
        <p class="exam-hero-lead">Sprich wie in der Prüfung – und sieh danach, was schon sitzt.</p>
        <ul class="exam-facts">${facts.map(([name, text]) => `<li>${icon(name)}${text}</li>`).join('')}</ul>
        ${this.renderFormatSwitch()}
      </div>
      <div class="exam-hero-side">${this.renderHeroAction(full)}</div>
      ${full ? `<div class="exam-hero-road"><span class="exam-road-title">So läuft die komplette Prüfung</span>${this.partRail(-1)}</div>` : ''}`;
    hero.querySelectorAll?.('[data-exam-format]').forEach(button => {
      button.addEventListener('click', () => this.setExamFormat(button.dataset.examFormat));
    });
    hero.querySelector?.('[data-full-exam]')?.addEventListener('click', () => this.startFullPreparation());
    hero.querySelector?.('[data-last-exam]')?.addEventListener('click', event => {
      this.setView('history', { examId: event.currentTarget.dataset.lastExam });
    });
  },

  renderHeroAction(full) {
    if (!full) {
      const hint = this.level === 'B2'
        ? 'Übe unten jeden Teil einzeln. Die komplette Prüfung mit Prüfer gibt es im Format „telc allgemein“.'
        : 'Wähle unten einen Teil, starte das Gespräch und übe mit Mira.';
      return `<div class="exam-hero-hint">${icon('chat')}<p>${hint}</p></div>`;
    }
    const last = this.oralExams.find(exam => exam.result);
    return `
      <button type="button" class="exam-cta" data-full-exam ${this.isExamRunning || this.full ? 'disabled' : ''}>
        <span class="exam-cta-icon">${icon('trophy')}</span>
        <span><strong>Komplette Prüfung starten</strong><small>Wie echt: Vorbereitung, Prüfer und alle drei Teile</small></span>
        ${icon('chevron')}
      </button>
      ${last ? `<button type="button" class="exam-last" data-last-exam="${escapeHTML(last.id)}">
        ${icon('history')}<span>Letzte Prüfung: <strong>${pointsRange(last.result)} / ${Number(last.result.max_points)}</strong> · ${VERDICT_SHORT[last.result.verdict] || ''}</span></button>`
    : '<p class="exam-last-empty">Noch keine komplette Prüfung bewertet. Deine erste wartet.</p>'}`;
  },

  // Teil cards above the task sheet: icon, name and time from the level's topics, and how often practised.
  renderTeilCards() {
    this.teilBtns?.forEach(card => {
      const teil = Number(card.dataset.teil);
      const data = this.topicsData?.[teil];
      if (!data) return;
      const practised = this.practiceSessions.filter(session => !session.legacy && session.teil === teil
        && this.sessionLevel(session) === this.level && this.isListedRound(session)).length;
      card.setAttribute('aria-pressed', String(teil === this.activeTeil));
      card.innerHTML = `
        ${sectionBadge(teil)}
        <span class="teil-body">
          <span class="teil-pill-meta">Teil ${teil} · ca. ${Math.round((data.duration_seconds || 0) / 60)} Min.</span>
          <span class="teil-title">${escapeHTML(partName(data.short_title || data.title))}</span>
          <span class="teil-subtitle">${escapeHTML(data.subtitle || '')}</span>
          <span class="teil-practised" data-done="${practised > 0}">${practised ? `${icon('check')} ${practised}× geübt` : 'Noch nicht geübt'}</span>
        </span>`;
    });
  },

  // "Üben & Prüfen" or "Verlauf". A running call or the preparation keeps the practice view.
  setView(view, open = null) {
    const history = view === 'history' && !this.isExamRunning && this.full?.phase !== 'prep';
    this.isHistoryOpen = history;
    if (this.examRoot?.dataset) this.examRoot.dataset.view = history ? 'history' : 'practice';
    this.viewButtons?.forEach(button => {
      const active = (button.dataset.examView === 'history') === history;
      button.classList.toggle('active', active);
      button.setAttribute('aria-selected', String(active));
    });
    if (this.historyContainer) this.historyContainer.style.display = history ? 'block' : 'none';
    if (history) void this.loadAndRenderHistory(this.historyFilter, open);
  },
};
