/* Modelltest, pure helpers (no DOM, no network): labels of the telc modules and Teile, the
   clock, word counts, gap texts, answered items and the score per skill. */

export const SKILLS = Object.freeze([
  { id: 'lesen', title: 'Leseverstehen', short: 'Lesen', max: 75, icon: 'story' },
  { id: 'sprachbausteine', title: 'Sprachbausteine', short: 'Sprachbausteine', max: 30, icon: 'blocks' },
  { id: 'hoeren', title: 'Hörverstehen', short: 'Hören', max: 75, icon: 'ear' },
  { id: 'schreiben', title: 'Schriftlicher Ausdruck', short: 'Schreiben', max: 45, icon: 'pen' },
]);

export const SECTION_POINTS = Object.freeze({
  lesen_1: 25, lesen_2: 25, lesen_3: 25, sprachbausteine_1: 15, sprachbausteine_2: 15,
  hoeren_1: 25, hoeren_2: 25, hoeren_3: 25, schreiben: 45,
});

export const SECTION_LABELS = Object.freeze({
  lesen_1: { tab: 'Teil 1', short: 'Lesen 1', skill: 'lesen', focus: 'Globalverstehen', task: '5 Texte · 10 Überschriften' },
  lesen_2: { tab: 'Teil 2', short: 'Lesen 2', skill: 'lesen', focus: 'Detailverstehen', task: '1 Artikel · 5 Fragen (a/b/c)' },
  lesen_3: { tab: 'Teil 3', short: 'Lesen 3', skill: 'lesen', focus: 'Selektives Verstehen', task: '10 Situationen · 12 Anzeigen' },
  sprachbausteine_1: { tab: 'Teil 1', short: 'Sprachbausteine 1', skill: 'sprachbausteine', focus: 'Grammatik', task: '10 Lücken (a/b/c)' },
  sprachbausteine_2: { tab: 'Teil 2', short: 'Sprachbausteine 2', skill: 'sprachbausteine', focus: 'Wortschatz', task: '10 Lücken · 15 Wörter' },
  hoeren_1: { tab: 'Teil 1', short: 'Hören 1', skill: 'hoeren', focus: 'Globalverstehen', task: '5 Nachrichten · richtig/falsch' },
  hoeren_2: { tab: 'Teil 2', short: 'Hören 2', skill: 'hoeren', focus: 'Detailverstehen', task: '1 Interview · 10 Aussagen' },
  hoeren_3: { tab: 'Teil 3', short: 'Hören 3', skill: 'hoeren', focus: 'Selektives Verstehen', task: '5 Ansagen · richtig/falsch' },
  schreiben: { tab: 'Brief / E-Mail', short: 'Schreiben', skill: 'schreiben', focus: 'Brief / E-Mail', task: 'Leitpunkte · 30 Minuten' },
});

export const SECTION_ORDER = Object.freeze(Object.keys(SECTION_LABELS));
export const LETTERS = 'abcdefghijklmno';

/* "mm:ss" (or "h:mm:ss") for a number of milliseconds; never negative. */
export function formatClock(ms) {
  const total = Math.max(0, Math.ceil(ms / 1000));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const pad = value => String(value).padStart(2, '0');
  return hours ? `${hours}:${pad(minutes)}:${pad(seconds)}` : `${pad(minutes)}:${pad(seconds)}`;
}

export function countWords(text) {
  return (String(text || '').match(/[0-9A-Za-zÄÖÜäöüß]+(?:[-'’][0-9A-Za-zÄÖÜäöüß]+)*/g) || []).length;
}

/* A text with gap markers [21] … split into text parts and gaps, in order. */
export function splitGaps(text) {
  const parts = [];
  const pattern = /\[(\d{1,2})\]/g;
  let last = 0;
  let match;
  while ((match = pattern.exec(String(text || ''))) !== null) {
    if (match.index > last) parts.push({ type: 'text', value: text.slice(last, match.index) });
    parts.push({ type: 'gap', number: Number(match[1]) });
    last = match.index + match[0].length;
  }
  if (last < String(text || '').length) parts.push({ type: 'text', value: text.slice(last) });
  return parts;
}

/* How many items of a Teil have an answer (Schreiben: written at all). */
export function answeredCount(section, answers = {}) {
  if (section.section === 'schreiben') return countWords(answers.text) > 0 ? 1 : 0;
  let count = 0;
  for (let number = section.first_item; number < section.first_item + section.item_count; number += 1) {
    if (answers[String(number)]) count += 1;
  }
  return count;
}

export function itemTotal(section) {
  return section.section === 'schreiben' ? 1 : section.item_count;
}

/* A full paper has one clock for all modules: the minutes of every telc time block that
   still has a Teil to hand in. */
export function examMinutes(paper) {
  const open = new Set((paper?.sections || []).filter(section => section.status !== 'scored').map(section => section.section));
  return (paper?.blocks || [])
    .filter(block => block.sections.some(key => open.has(key)))
    .reduce((sum, block) => sum + block.minutes, 0);
}

export function deadlineFor(startedAtMs, minutes) {
  return startedAtMs + minutes * 60 * 1000;
}

/* Points per skill of a scored paper: [{id, title, score, max}] for the skills it contains. */
export function scoresBySkill(paper) {
  const result = [];
  for (const skill of SKILLS) {
    const sections = (paper?.sections || []).filter(section => SECTION_LABELS[section.section]?.skill === skill.id);
    if (!sections.length) continue;
    result.push({
      id: skill.id,
      title: skill.title,
      score: sections.reduce((sum, section) => sum + (section.score || 0), 0),
      max: sections.reduce((sum, section) => sum + section.max_score, 0),
    });
  }
  return result;
}

/* "37,5" — telc points use a decimal comma. */
export function formatPoints(value) {
  const rounded = Math.round((Number(value) || 0) * 10) / 10;
  return String(rounded).replace('.', ',');
}

/* The telc B1 bonus points a rated letter got (the server stores only awarded ones). */
export function writingBonuses(report) {
  return [
    report?.bonus_variety && 'sprachliche Vielfalt',
    report?.bonus_scope && 'inhaltlicher Umfang',
  ].filter(Boolean);
}

export function percent(score, max) {
  return max ? Math.round((score / max) * 100) : 0;
}

/* A short id for a new paper (the server refuses anything else). */
export function newPaperId(now = Date.now(), random = Math.random) {
  return `mx-${now.toString(36)}-${Math.floor(random() * 1e9).toString(36)}`;
}
