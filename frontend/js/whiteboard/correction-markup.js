/* The learner-correction card. A well-built sentence gets the red pen over each mistake, the
   fix above it and one note per fix; any other sentence just gets the better way to say it. */
import { escapeHTML as escapeHtml } from '../shared/html.js';
import { findChangedSentenceTokens, normalizeSentenceToken, splitSentenceTokens } from './sentence-analysis.js';

export const LEARNER_ERROR_LABELS = {
  verb_form: 'Verbform',
  spelling: 'Schreibung',
  word_order: 'Wortstellung',
  case: 'Kasus',
  gender: 'Artikel',
  preposition: 'Präposition',
  vocabulary: 'Wortwahl',
  adjective_ending: 'Adjektivendung',
  plural: 'Plural',
  auxiliary: 'Hilfsverb',
  separable_verb: 'Trennbares Verb',
  negation: 'Verneinung',
  clause_structure: 'Satzbau',
  other: 'Grammatik'
};

/** Token index range [start, end) where fragment's words appear in tokens. */
export function locateFragment(tokens, fragment, taken = new Set()) {
  const needle = splitSentenceTokens(fragment).map(normalizeSentenceToken);
  if (!needle.length) return null;
  const words = tokens.map(normalizeSentenceToken);
  for (let start = 0; start + needle.length <= words.length; start++) {
    const range = needle.map((_, offset) => start + offset);
    if (range.some(index => taken.has(index))) continue;
    if (needle.every((word, offset) => words[start + offset] === word)) {
      return { start, end: start + needle.length };
    }
  }
  return null;
}

const DELETE_BUTTON = '<button class="wb-item-btn wb-btn-delete" title="Korrektur entfernen" aria-label="Korrektur entfernen">✕</button>';

function buildRewriteMarkup(data) {
  return `
    <div class="wb-item-header lc-header">
      <span class="wb-author-badge mira">💬 Besser gesagt</span>
      ${DELETE_BUTTON}
    </div>
    <div class="lc-row">
      <span class="lc-label">Du hast gesagt</span>
      <p class="lc-sentence lc-heard">${escapeHtml(data.original)}</p>
    </div>
    <div class="lc-row">
      <span class="lc-label">So sagt man es</span>
      <p class="lc-sentence lc-better"><mark class="lc-hl" style="--lc-delay:0s">${escapeHtml(data.corrected)}</mark></p>
    </div>
    ${data.tip ? `
      <div class="lc-rule lc-tip" style="--lc-delay:0.5s">
        <span class="lc-rule-name">💡 Tipp</span>
        <p>${escapeHtml(data.tip)}</p>
      </div>` : ''}
  `;
}

export function buildLearnerCorrectionMarkup(data) {
  if (data.kind === 'rewrite') return buildRewriteMarkup(data);
  const said = splitSentenceTokens(data.original);
  const right = splitSentenceTokens(data.corrected);
  const fixes = data.fixes || [];

  // Red-pen spans on the learner sentence, numbered in the order Mira explains them.
  const saidMarks = new Map();
  const taken = new Set();
  fixes.forEach((fix, index) => {
    const span = locateFragment(said, fix.wrong, taken);
    if (span) {
      for (let i = span.start; i < span.end; i++) taken.add(i);
      saidMarks.set(span.start, { ...span, fix, index, numbers: [index + 1] });
      return;
    }
    // A phrase that breaks two rules is struck once and carries both numbers.
    const overlap = locateFragment(said, fix.wrong);
    if (!overlap) return;
    const owner = [...saidMarks.values()].find(m => overlap.start < m.end && overlap.end > m.start);
    owner?.numbers.push(index + 1);
  });

  // Highlighter on the corrected sentence: the fixes' replacements, else a diff.
  const highlighted = new Set();
  const rightTaken = new Set();
  fixes.forEach(fix => {
    const span = locateFragment(right, fix.right, rightTaken);
    if (!span) return;
    for (let i = span.start; i < span.end; i++) { highlighted.add(i); rightTaken.add(i); }
  });
  if (!highlighted.size) {
    findChangedSentenceTokens(said, right).corrected.forEach(index => highlighted.add(index));
  }

  const saidHtml = [];
  for (let i = 0; i < said.length; i++) {
    const mark = saidMarks.get(i);
    if (!mark) {
      saidHtml.push(`<span class="lc-token">${escapeHtml(said[i])}</span>`);
      continue;
    }
    const delay = (mark.index * 1.1).toFixed(1);
    const wrongText = said.slice(mark.start, mark.end).join(' ');
    // Long rewrites would overflow as handwriting; strike them inline (wraps with
    // the text) and let the highlighted sentence and the note show the fix.
    if (mark.end - mark.start > 3 || [...String(mark.fix.right)].length > 24) {
      saidHtml.push(`<span class="lc-wrong-long" style="--lc-delay:${delay}s">${escapeHtml(wrongText)}</span><sup class="lc-num lc-num-inline" style="--lc-delay:${delay}s">${mark.numbers.join('·')}</sup>`);
      i = mark.end - 1;
      continue;
    }
    saidHtml.push(`
      <span class="lc-wrong" style="--lc-delay:${delay}s; min-width:calc(${[...String(mark.fix.right)].length}ch * 0.8 + 0.3rem)">
        <span class="lc-word">${escapeHtml(wrongText)}<svg class="lc-strike" viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true"><path d="M2 13 C 22 8, 40 15, 60 10 S 88 8, 98 11" /></svg><sup class="lc-num">${mark.numbers.join('·')}</sup></span>
        <span class="lc-handwrite">${escapeHtml(mark.fix.right)}</span>
      </span>`);
    i = mark.end - 1;
  }

  const highlightDelay = (Math.max(1, fixes.length) * 1.1).toFixed(1);
  const rightHtml = right.map((token, index) => highlighted.has(index)
    ? `<mark class="lc-hl" style="--lc-delay:${highlightDelay}s">${escapeHtml(token)}</mark>`
    : `<span class="lc-token">${escapeHtml(token)}</span>`).join(' ');

  const notes = fixes.map((fix, index) => `
    <li style="--lc-delay:${(Number(highlightDelay) + 0.5 + index * 0.25).toFixed(2)}s">
      <span class="lc-note-num">${index + 1}</span>
      <div>
        <strong><s>${escapeHtml(fix.wrong)}</s> → ${escapeHtml(fix.right)}</strong>
        <span class="lc-cat">${escapeHtml(LEARNER_ERROR_LABELS[fix.category] || 'Grammatik')}</span>
        <p>${escapeHtml(fix.explanation)}</p>
        ${fix.rule ? `
          <div class="lc-rule">
            <span class="lc-rule-name">📘 Regel${fix.rule_name ? ` · ${escapeHtml(fix.rule_name)}` : ''}</span>
            <p>${escapeHtml(fix.rule)}</p>
            ${fix.example ? `<p class="lc-example"><span aria-hidden="true">✓</span> ${escapeHtml(fix.example)}</p>` : ''}
          </div>` : ''}
      </div>
    </li>`).join('');
  const structure = data.sentence_structure ? `
    <div class="lc-structure" style="--lc-delay:${(Number(highlightDelay) + 0.3).toFixed(2)}s">
      <span class="lc-rule-name">🧩 Satzbau</span>
      <p>${escapeHtml(data.sentence_structure)}</p>
    </div>` : '';
  const ruleCount = fixes.length;
  const ruleNames = new Set(fixes.map(fix => fix.rule_name || fix.category)).size;

  return `
    <div class="wb-item-header lc-header">
      <span class="wb-author-badge mira">✏️ Mira korrigiert</span>
      ${ruleCount ? `<span class="lc-count">${ruleCount} Fehler · ${ruleNames === 1 ? '1 Regel' : `${ruleNames} Regeln`}</span>` : ''}
      ${ruleCount ? '<button class="wb-item-btn wb-btn-practice" type="button" title="Die Fehler dieses Satzes selbst korrigieren">✍️ Üben</button>' : ''}
      ${DELETE_BUTTON}
    </div>
    <div class="lc-row">
      <span class="lc-label">Du hast gesagt</span>
      <p class="lc-sentence lc-said">${saidHtml.join(' ')}</p>
    </div>
    <div class="lc-row">
      <span class="lc-label">So ist es richtig</span>
      <p class="lc-sentence lc-right">${rightHtml}</p>
    </div>
    ${structure}
    ${notes ? `<ol class="lc-notes">${notes}</ol>` : ''}
  `;
}
