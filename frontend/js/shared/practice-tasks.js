/* Practice tasks from every kind of correction: a typed-chat correction, a Tafel card (one
   task per fix), a review card and a sentence of a B1/B2 report. Pure functions.

   A task: { kind: 'phrase' | 'sentence', sentence (the learner's), wrong, right (Mira's
   fix), sentences (the learner's sentence with this fix, accepted as an answer too),
   ruleName, rule, explanation, example, category (as stored, for the practice log),
   categoryLabel, followUp }. */
import { LEARNER_ERROR_LABELS } from '../whiteboard/correction-markup.js';

const escapeRegExp = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** Where a phrase stands in a sentence (case-insensitive, any spacing): { start, end } or null. */
export function locatePhrase(sentence, phrase) {
  const words = String(phrase ?? '').trim().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const match = new RegExp(words.map(escapeRegExp).join('\\s+'), 'iu').exec(String(sentence ?? ''));
  return match ? { start: match.index, end: match.index + match[0].length } : null;
}

/** The sentence with this one fix applied, or '' when the phrase is not in it. */
export function applyFix(sentence, wrong, right) {
  const span = locatePhrase(sentence, wrong);
  if (!span) return '';
  const text = String(sentence);
  return text.slice(0, span.start) + right + text.slice(span.end);
}

// Every Tafel fix is also a review card (services/tafel/notebook.py); said after practising one.
export const TAFEL_PRACTICE_NOTE = 'Jeder Fehler wartet außerdem als Karte im Fehlernotizbuch.';

const label = category => LEARNER_ERROR_LABELS[category] || '';
const unique = values => [...new Set(values.filter(Boolean))];

export function taskFromChatCorrection(correction, sentence = '') {
  const wrong = correction.original || '';
  const right = correction.corrected || '';
  return {
    kind: 'phrase',
    sentence,
    wrong,
    right,
    sentences: unique([applyFix(sentence, wrong, right)]),
    ruleName: '',
    rule: '',
    explanation: correction.reason || correction.explanation || '',
    example: '',
    category: correction.category || '',
    categoryLabel: label(correction.category) || (correction.category === 'register' ? 'Register (du/Sie)' : ''),
    followUp: correction.retry_question || ''
  };
}

/** One task per fix of a Tafel correction (live call, typed chat or a B1/B2 round). */
export function tasksFromTafelCorrection(correction) {
  const fixes = Array.isArray(correction?.fixes) ? correction.fixes : [];
  const sentence = correction?.original || '';
  return fixes.filter(fix => fix?.wrong && fix?.right).map(fix => ({
    kind: 'phrase',
    sentence,
    wrong: fix.wrong,
    right: fix.right,
    sentences: unique([applyFix(sentence, fix.wrong, fix.right), fixes.length === 1 ? correction.corrected : '']),
    ruleName: fix.rule_name || '',
    rule: fix.rule || '',
    explanation: fix.explanation || '',
    example: fix.example || '',
    category: fix.category || '',
    categoryLabel: label(fix.category),
    followUp: ''
  }));
}

/* A Tafel review card keeps its notes as lines: the explanation, "📘 name – rule", "✓ example"
   (services/tafel/notebook.py, _card_back_notes). */
export function parseCardNotes(notes) {
  const parsed = { explanation: '', ruleName: '', rule: '', example: '' };
  for (const line of String(notes ?? '').split('\n').map(part => part.trim()).filter(Boolean)) {
    if (line.startsWith('📘')) {
      const [name, ...rest] = line.replace(/^📘\s*/, '').split(' – ');
      if (rest.length) { parsed.ruleName = name; parsed.rule = rest.join(' – '); } else parsed.rule = name;
    } else if (line.startsWith('✓')) {
      parsed.example = line.replace(/^✓\s*/, '');
    } else if (!parsed.explanation) {
      parsed.explanation = line;
    }
  }
  return parsed;
}

/** A "find and fix" review card (source "tafel"; the "Heute" focus sends notebook mistakes in
    the same shape, with their category); other cards have no fix to type. */
export function taskFromReviewCard(card) {
  if (card?.source !== 'tafel' || !card.word || !card.definition) return null;
  const notes = parseCardNotes(card.example);
  return {
    kind: 'phrase',
    sentence: card.context || '',
    wrong: card.word,
    right: card.definition,
    sentences: unique([applyFix(card.context || '', card.word, card.definition)]),
    ...notes,
    category: card.category || '',
    categoryLabel: label(card.category),
    followUp: ''
  };
}

/** A whole sentence of a speaking report: the learner writes it again, better. */
export function taskFromReportSentence({ spoken, improved, note = '', category = '' }) {
  return {
    kind: 'sentence',
    sentence: spoken,
    wrong: spoken,
    right: improved,
    sentences: [],
    ruleName: '',
    rule: '',
    explanation: note,
    example: '',
    category: '',
    categoryLabel: category,
    followUp: ''
  };
}

/**
 * The SM-2 rating to suggest after a practised review card (the learner still chooses):
 * right at once → 4 Gut, right after a tip or a second try → 3 Schwer, the solution
 * needed → 1 Nochmals. Turning the card over without trying suggests nothing.
 */
export function suggestedGrade({ outcome, hintsUsed = 0, attempts = 0 }) {
  if (outcome === 'correct' || outcome === 'accepted') return hintsUsed || attempts > 1 ? 3 : 4;
  if (outcome === 'revealed' || outcome === 'wrong') return 1;
  return null;
}
