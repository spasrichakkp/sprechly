/* Schriftliche Prüfung, start page markup (pure): header with the full exam, the Teile by
   module with how often each was practised, and the history of papers. */

import { escapeHTML } from '../shared/html.js';
import { icon } from '../exam/icons.js';
import { SECTION_LABELS, SECTION_ORDER, SECTION_POINTS, SKILLS, formatPoints, percent } from './model.js';

const PASS_POINTS = 135;
const FULL_POINTS = 225;

export function dateLabel(value) {
  if (!value) return '';
  const date = new Date(value.endsWith?.('Z') ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

const badge = skill => `<span class="mx-ico">${icon(skill.icon)}</span>`;
const sectionsOf = skill => SECTION_ORDER.filter(key => SECTION_LABELS[key].skill === skill.id);

/* Answered, scored Teile: how often, and the newest points (history arrives newest first). */
export function practiceStats(history, key) {
  const scores = history.map(paper => paper.section_scores?.[key]).filter(score => score !== undefined && score !== null);
  return { times: scores.length, last: scores.length ? scores[0] : null };
}

function minutes(level) {
  const hoeren = level === 'B2' ? 20 : 30;
  return { hoeren, total: 90 + hoeren + 30 };
}

function road(level) {
  const { hoeren, total } = minutes(level);
  const stops = [
    ['lesen', 'Lesen', '90 Min. zusammen'], ['sprachbausteine', 'Sprach&shy;bausteine', 'mit Lesen'],
    ['hoeren', 'Hören', `ca. ${hoeren} Min.`], ['schreiben', 'Schreiben', '30 Min.'],
  ];
  return `
    <div class="mx-road">
      <span class="mx-road-title">So läuft die komplette Prüfung · eine Uhr, ${total} Minuten, einmal abgeben</span>
      <ol class="mx-rail">${stops.map(([id, label, time]) => `
        <li class="mx-module--${id}">${badge(SKILLS.find(skill => skill.id === id))}<strong>${label}</strong><small>${time}</small></li>`).join('')}
        <li class="mx-rail-end"><span class="mx-ico">${icon('trophy')}</span><strong>Ergebnis</strong><small>ab ${PASS_POINTS} bestanden</small></li>
      </ol>
    </div>`;
}

/* The open full paper to continue, else the newest result of a full paper. */
export function heroNote(history) {
  const open = history.find(paper => paper.mode === 'full' && paper.status === 'open');
  if (open) {
    return `<button type="button" class="mx-last mx-last--open" data-action="open-paper" data-paper="${escapeHTML(open.id)}">
      ${icon('history')}<span><strong>Offene Prüfung fortsetzen</strong> vom ${escapeHTML(dateLabel(open.started_at))}</span></button>`;
  }
  const last = history.find(paper => paper.mode === 'full' && paper.total_score !== null);
  if (!last) return '<p class="mx-last-empty">Noch keine komplette Prüfung ausgewertet. Deine erste wartet.</p>';
  const verdict = last.passed === true ? 'Bestanden' : last.passed === false ? 'Noch nicht bestanden' : 'Schreiben nicht bewertet';
  return `<button type="button" class="mx-last" data-action="open-paper" data-paper="${escapeHTML(last.id)}">
    ${icon('history')}<span>Letzte Prüfung: <strong>${formatPoints(last.total_score)} / ${formatPoints(last.max_score)}</strong> · ${verdict}</span></button>`;
}

export function heroHTML(level) {
  const { total } = minutes(level);
  const facts = [['story', '9 Teile'], ['clock', `${total} Minuten`], ['trophy', `${FULL_POINTS} Punkte · bestanden ab ${PASS_POINTS}`], ['check', 'Jede Lösung blind geprüft']];
  return `
    <header class="mx-hero">
      <div class="mx-hero-main">
        <p class="mx-hero-kicker">${icon('pen')} telc-orientiert · ${escapeHTML(level)}</p>
        <h2>Schriftliche Prüfung</h2>
        <p class="mx-hero-lead">Lesen, Sprachbausteine, Hören und Schreiben wie in der Prüfung – mit neuen Aufgaben bei jedem Start.</p>
        <ul class="mx-facts">${facts.map(([name, text]) => `<li>${icon(name)}${text}</li>`).join('')}</ul>
      </div>
      <div class="mx-hero-side">
        <button type="button" class="mx-cta" data-action="start-full">
          <span class="mx-cta-icon">${icon('trophy')}</span>
          <span><strong>Komplette Prüfung starten</strong><small>${level === 'B2' ? 'Wie echt: Zeitlimit, Hören ohne Pause' : 'Wie echt: Zeitlimit und alle neun Teile'}</small></span>
          ${icon('chevron')}
        </button>
        <div id="mx-hero-note"></div>
      </div>
      ${road(level)}
    </header>`;
}

export function modulesHTML(level, history) {
  const { hoeren } = minutes(level);
  const times = { lesen: '90 Min. mit Sprachbausteinen', sprachbausteine: 'in der Lesezeit', hoeren: `ca. ${hoeren} Min.`, schreiben: '30 Min.' };
  return SKILLS.map(skill => `
    <section class="mx-area mx-module--${skill.id}">
      <header class="mx-area-head">${badge(skill)}<h3>${skill.title}</h3><span class="mx-muted">${skill.max} Punkte · ${times[skill.id]}</span></header>
      <div class="mx-tiles">${sectionsOf(skill).map(key => {
        const label = SECTION_LABELS[key];
        const { times: done, last } = practiceStats(history, key);
        const state = done
          ? `<span class="mx-tile-done">${icon('check')} ${done}× geübt · zuletzt ${formatPoints(last)}/${SECTION_POINTS[key]}</span>
             <span class="mx-tile-bar" aria-hidden="true"><span style="width:${percent(last, SECTION_POINTS[key])}%"></span></span>`
          : '<span class="mx-tile-new">Noch nicht geübt</span>';
        return `
          <button type="button" class="mx-tile mx-tile--${skill.id}" data-action="start-practice" data-section="${key}">
            <span class="mx-tile-meta">${escapeHTML(label.tab.startsWith('Teil') ? label.tab : 'E-Mail')} · ${SECTION_POINTS[key]} Punkte</span>
            <span class="mx-tile-name">${escapeHTML(label.focus)}</span>
            <span class="mx-tile-task">${escapeHTML(label.task)}</span>
            ${state}
          </button>`;
      }).join('')}</div>
    </section>`).join('');
}

function verdictBadge(paper) {
  if (paper.status !== 'scored' || paper.total_score === null) return '<span class="mx-badge mx-badge--open">Fortsetzen →</span>';
  if (paper.passed === true) return '<span class="mx-badge mx-badge--pass">bestanden</span>';
  if (paper.passed === false) return '<span class="mx-badge mx-badge--fail">nicht bestanden</span>';
  return '<span class="mx-badge">Schreiben nicht bewertet</span>';
}

export function scoreRing(score, max, passed) {
  const tone = passed === true ? 'var(--m-green)' : passed === false ? 'var(--m-red)' : 'var(--m-brand)';
  const share = percent(score, max);
  return `<span class="exam-score-ring mx-ring" style="--tone:${tone};--got:${share};--possible:${share}">
    <span><strong>${formatPoints(score)}</strong><small>von ${formatPoints(max)}</small></span></span>`;
}

/* One bar per module of a scored full paper (an unanswered Teil counts 0). */
export function moduleBars(scores, max = skill => skill.max) {
  return `<span class="mx-hmodules">${SKILLS.map(skill => {
    const got = sectionsOf(skill).reduce((sum, key) => sum + (scores[key] || 0), 0);
    return `<span class="mx-hmodule mx-module--${skill.id}">${badge(skill)}<span>${skill.short}</span>
      <strong>${formatPoints(got)}/${max(skill)}</strong><span class="mx-tile-bar" aria-hidden="true"><span style="width:${percent(got, max(skill))}%"></span></span></span>`;
  }).join('')}</span>`;
}

function paperCard(paper) {
  const scored = paper.status === 'scored' && paper.total_score !== null;
  const full = paper.mode === 'full';
  const title = full ? 'Komplette Prüfung' : 'Übung';
  const teile = full ? '' : `<span class="mx-hchips">${paper.sections.map(key => {
    const label = SECTION_LABELS[key];
    const score = paper.section_scores?.[key];
    return `<span class="mx-hchip mx-module--${label?.skill}">${escapeHTML(label?.short || key)}${
      scored && score !== undefined ? ` <strong>${formatPoints(score)}/${SECTION_POINTS[key]}</strong>` : ''}</span>`;
  }).join('')}</span>`;
  return `
    <button type="button" class="mx-hcard${full ? ' mx-hcard--full' : ''}" data-action="open-paper" data-paper="${escapeHTML(paper.id)}">
      ${scored ? scoreRing(paper.total_score, paper.max_score, paper.passed) : `<span class="mx-ico mx-hcard-open">${icon('clock')}</span>`}
      <span class="mx-hcard-body">
        <span class="mx-hcard-title"><strong>${title}</strong><span class="mx-muted">telc ${escapeHTML(paper.level)} · ${escapeHTML(dateLabel(paper.started_at))}</span>${verdictBadge(paper)}</span>
        ${full && scored ? moduleBars(paper.section_scores || {}) : teile}
      </span>
      ${icon('chevron')}
    </button>`;
}

export const HISTORY_FILTERS = Object.freeze([['all', 'Alle'], ['full', 'Komplette Prüfungen'], ['practice', 'Übungen']]);

export function historyHTML(history, filter, errorMessage = '') {
  const shown = history.filter(paper => filter === 'all' || paper.mode === filter);
  const empty = errorMessage || (history.length ? 'Nichts in dieser Auswahl.' : 'Noch keine Prüfung. Starte oben die komplette Prüfung oder übe einen Teil.');
  return `
    <div class="mx-filters" role="group" aria-label="Verlauf filtern">${HISTORY_FILTERS.map(([id, label]) => `
      <button type="button" class="mx-filter-btn" data-action="history-filter" data-value="${id}" aria-pressed="${id === filter}">${label}</button>`).join('')}
    </div>
    ${shown.length ? `<div class="mx-history">${shown.map(paperCard).join('')}</div>` : `<p class="mx-muted mx-history-empty">${escapeHTML(empty)}</p>`}`;
}

export const homeViewsHTML = view => `
  <div class="mx-views" role="group" aria-label="Bereich">
    <button type="button" class="mx-view-btn" data-action="home-view" data-value="practice" aria-pressed="${view !== 'history'}">${icon('pen')} Teile üben</button>
    <button type="button" class="mx-view-btn" data-action="home-view" data-value="history" aria-pressed="${view === 'history'}">${icon('history')} Verlauf <span class="mx-count" id="mx-count">0</span></button>
  </div>`;
