/* The history screens as HTML. Buttons carry `data-action`; history.js handles the clicks. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';
import { pointsRange } from './oral-result.js';
import { SECTIONS, sectionBadge, WARMUP_NAME } from './sections.js';

const STATUS = { running: 'Läuft', ended: 'Beendet', evaluated: 'Ausgewertet', interrupted: 'Unterbrochen' };
const VERDICT = { passed: 'Bestanden', failed: 'Nicht bestanden', open: 'Offen' };
const FILTERS = [
  { id: 'all', label: 'Alles', icon: 'history' },
  { id: 'exam', label: 'Komplette Prüfungen', icon: 'trophy' },
  { id: 1, label: 'Teil 1', icon: SECTIONS[1].icon },
  { id: 2, label: 'Teil 2', icon: SECTIONS[2].icon },
  { id: 3, label: 'Teil 3', icon: SECTIONS[3].icon },
];

function dateLabel(value, options = { weekday: 'short', day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleString('de-DE', options) : 'Ohne Datum';
}

const turnsLabel = count => `${count} ${count === 1 ? 'Beitrag' : 'Beiträge'}`;

const partTitle = (teil, name) => (name ? `Teil ${teil} · ${name}` : `Teil ${teil}`);

function reportChip(report) {
  if (!report) return '';
  if (report.assessment_source === 'limited') return '<span class="history-chip">Noch nicht bewertet</span>';
  return `<span class="history-chip" data-verdict="${report.passed ? 'passed' : 'failed'}">${icon(report.passed ? 'check' : 'chart')}${Number(report.total_score)} / 75 · ${Number(report.percentage)} %</span>`;
}

function reportButton(report) {
  return report ? `<button type="button" class="btn-exam-action btn-exam-secondary" data-action="report" data-id="${escapeHTML(report.id)}">${icon('chart')} Auswertung</button>` : '';
}

function roundCard(item, { names, count, localOnly }) {
  const { round } = item;
  const fromExam = item.kind === 'part';
  const title = round.legacy ? `Älterer Verlauf · Teil ${round.teil}` : partTitle(round.teil, names(round));
  const open = fromExam
    ? `data-action="open-exam" data-id="${escapeHTML(item.id)}" data-part="${round.teil}"`
    : `data-action="open-round" data-id="${escapeHTML(round.id)}"`;
  return `
    <article class="history-card" data-part="${round.teil}">
      ${sectionBadge(round.teil)}
      <div class="history-card-body">
        <p class="history-kicker">${fromExam ? `${icon('trophy')} Aus einer kompletten Prüfung` : `Übungsrunde${round.roundNumber ? ` ${round.roundNumber}` : ''}`}</p>
        <h4>${escapeHTML(title)}</h4>
        <p class="history-topic">${escapeHTML(round.topicTitle || '')}</p>
        <p class="history-meta"><span>${icon('clock')}${escapeHTML(dateLabel(round.startedAt))}</span><span>${icon('chat')}${turnsLabel(count(round))}</span>
          <span>${STATUS[round.status] || 'Gespeichert'}</span>${localOnly(round) ? '<span class="practice-session-unsynced">nur in diesem Browser – wird erneut gespeichert</span>' : ''}</p>
        ${reportChip(item.report)}
      </div>
      <div class="history-card-actions">
        <button type="button" class="btn-exam-action btn-exam-primary" ${open}>${icon('chat')} Gespräch ansehen</button>
        ${reportButton(item.report)}
      </div>
    </article>`;
}

function examResultChip(result) {
  if (!result) return '<span class="history-chip">Ohne Bewertung</span>';
  return `<span class="history-chip" data-verdict="${escapeHTML(result.verdict)}">${icon(result.verdict === 'passed' ? 'trophy' : 'chart')}${pointsRange(result)} / ${Number(result.max_points)} · ${VERDICT[result.verdict] || ''}</span>`;
}

// The four parts of a full exam as tiles, each opening its own conversation.
function examTiles(exam, { names, count }) {
  return [0, 1, 2, 3].map(part => {
    const round = exam.parts[part];
    const turns = part ? (round ? count(round) : 0) : (exam.record?.warmup?.length || 0);
    const rating = exam.record?.result?.parts.find(item => item.teil === part && item.spoke);
    const title = part ? names(round || { teil: part }) : WARMUP_NAME;
    return `
      <button type="button" class="history-tile" data-part="${part}" data-action="open-exam" data-id="${escapeHTML(exam.id)}" ${turns ? '' : 'disabled'}>
        ${sectionBadge(part)}
        <span class="history-tile-name"><small>${part ? `Teil ${part}` : 'Aufwärmen'}</small>${escapeHTML(title)}</span>
        <span class="history-tile-meta">${turns ? `${icon('chat')}${turnsLabel(turns)}` : 'Ohne Beitrag'}</span>
        ${rating ? `<span class="history-tile-grades" aria-label="Noten">${rating.criteria.map(c => `<i class="exam-grade" data-grade="${escapeHTML(c.grade)}" title="${escapeHTML(c.name)}">${escapeHTML(c.grade)}</i>`).join('')}<b>${Number(rating.points)}/21</b></span>` : ''}
      </button>`;
  }).join('');
}

function examCard(exam, helpers) {
  return `
    <article class="history-exam">
      <header>
        <span class="history-exam-icon">${icon('trophy')}</span>
        <div><p class="history-kicker">Komplette Prüfung</p><h4>${escapeHTML(dateLabel(exam.startedAt))}</h4></div>
        ${examResultChip(exam.record?.result)}
      </header>
      <div class="history-tiles">${examTiles(exam, helpers)}</div>
    </article>`;
}

function looseReportCard({ report, startedAt }) {
  return `
    <article class="history-card" data-part="${Number(report.teil)}">
      ${sectionBadge(report.teil)}
      <div class="history-card-body">
        <p class="history-kicker">Frühere Auswertung</p>
        <h4>Teil ${Number(report.teil)}</h4>
        <p class="history-topic">${escapeHTML(report.topic_title || '')}</p>
        <p class="history-meta"><span>${icon('clock')}${escapeHTML(dateLabel(startedAt))}</span></p>
        ${reportChip(report)}
      </div>
      <div class="history-card-actions">${reportButton(report)}</div>
    </article>`;
}

function statTiles(stats) {
  const tiles = [
    ['trophy', stats.exams, 'Komplette Prüfungen'],
    ['mic', stats.rounds, `gestartete Runde${stats.rounds === 1 ? '' : 'n'}`],
    ['check', stats.bestExam === null ? '–' : `${stats.bestExam} / 75`, 'Bestes Prüfungsergebnis (ohne Aussprache)'],
    ['chart', stats.lastReport ? `${Number(stats.lastReport.total_score)} / 75` : '–', 'Letzte Teil-Auswertung'],
  ];
  return `<ul class="history-stats">${tiles.map(([name, value, label]) => `<li>${icon(name)}<strong>${value}</strong><span>${label}</span></li>`).join('')}</ul>`;
}

// `helpers`: names(round) → the Teil's name, count(round) → its turns, localOnly(round).
export function historyListHTML({ items, stats, filter, level, notices, helpers }) {
  const cards = items.map(item => {
    if (item.kind === 'exam') return examCard(item, helpers);
    return item.kind === 'report' ? looseReportCard(item) : roundCard(item, helpers);
  }).join('');
  const filters = FILTERS.filter(f => level === 'B2' || f.id !== 'exam');
  return `
    <section class="history" aria-label="Verlauf">
      <header class="history-head"><h3>${icon('history')} Dein Verlauf</h3>
        <p>Jede Prüfung und jeder Teil mit dem ganzen Gespräch · ${escapeHTML(level)}. KI-Übungsfeedback, keine offizielle Bewertung.</p></header>
      ${statTiles(stats)}
      <div class="history-filters" role="group" aria-label="Filter">${filters.map(f => `
        <button type="button" class="history-filter" data-action="filter" data-filter="${f.id}" aria-pressed="${f.id === filter}">${icon(f.icon)}${f.label}</button>`).join('')}</div>
      ${notices.map(text => `<p class="history-notice" role="alert">${escapeHTML(text)}</p>`).join('')}
      <div class="history-list">${cards || `<div class="history-empty">${icon('mic')}<p><strong>Hier ist noch nichts.</strong><br>Starte eine Übung – danach findest du das ganze Gespräch hier.</p></div>`}</div>
    </section>`;
}

const SPEAKER_ICONS = { user: 'mic', examiner: 'examiner', mira: 'chat' };

// One conversation, each turn with who said it.
export function conversationHTML(turns, { author, marks }) {
  if (!turns) return '<p class="history-loading" role="status">Gespräch wird geladen …</p>';
  if (!turns.length) return '<p class="history-loading">In diesem Teil wurde nichts gesprochen.</p>';
  return `<ol class="history-talk">${turns.map(turn => {
    const speaker = turn.role === 'user' ? 'user' : turn.speaker === 'examiner' ? 'examiner' : 'mira';
    const time = turn.timeFormatted || (turn.timestamp ? dateLabel(turn.timestamp, { hour: '2-digit', minute: '2-digit' }) : '');
    return `
      <li data-speaker="${speaker}">
        <span class="history-avatar">${icon(SPEAKER_ICONS[speaker])}</span>
        <div class="history-bubble">
          <p class="history-author"><strong>${escapeHTML(author(turn))}</strong>${time ? `<time>${escapeHTML(time)}</time>` : ''}${turn.edited ? '<em>angepasst</em>' : ''}${turn.coached ? '<em>begleitet</em>' : ''}</p>
          <p>${escapeHTML(turn.content)}</p>
          ${speaker === 'user' ? marks(turn) : ''}
        </div>
      </li>`;
  }).join('')}</ol>`;
}

// The page of one part: back, which part, its rating (HTML) and the conversation.
export function detailHTML({ part, title, topic, startedAt, tabs = '', rating = '', actions = '', conversation }) {
  return `
    <section class="history history-detail" aria-label="Gespräch">
      <button type="button" class="history-back" data-action="back">${icon('back')} Zurück zum Verlauf</button>
      ${tabs}
      <header class="history-detail-head" data-part="${part}">
        ${sectionBadge(part)}
        <div><p class="history-kicker">${part ? `Teil ${part}` : 'Aufwärmen · nicht bewertet'} · ${escapeHTML(dateLabel(startedAt))}</p>
          <h3>${escapeHTML(title)}</h3>${topic ? `<p class="history-topic">${escapeHTML(topic)}</p>` : ''}</div>
        <div class="history-card-actions">${actions}</div>
      </header>
      ${rating}
      <h4 class="history-talk-title">${icon('chat')} Das ganze Gespräch</h4>
      ${conversation}
    </section>`;
}

// The tabs that switch between the parts of one full exam.
export function examTabsHTML(exam, current, count) {
  return `<div class="history-tabs" role="tablist" aria-label="Prüfungsteile">${[0, 1, 2, 3].map(part => {
    const empty = part ? !(exam.parts[part] && count(exam.parts[part])) : !exam.record?.warmup?.length;
    return `<button type="button" role="tab" data-part="${part}" data-action="open-exam" data-id="${escapeHTML(exam.id)}" aria-selected="${part === current}" ${empty ? 'disabled' : ''}>
      ${sectionBadge(part)}<span>${SECTIONS[part].label}</span></button>`;
  }).join('')}${examResultChip(exam.record?.result)}</div>`;
}

export { reportButton };
