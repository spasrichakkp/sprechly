/* Checking the learner's own fix against Mira's correction, without a model call.

   Mira's fix is one right answer, not the only one: the check says how close the learner
   came to it, and the learner may still accept their own wording. Typos and missing umlauts
   in words the fix did not touch count as "close"; the words the fix changed (the grammar
   point itself: an ending, an article, the word order) must match. Punctuation never
   counts; capital letters count when typed (nouns), not when spoken. */

const QUOTES = /[„“”"‚‘’«»]/g;
const EDGE_PUNCTUATION = /^[\p{P}\p{S}]+|[\p{P}\p{S}]+$/gu;

/** The words of a text, without quotes and the punctuation around them. */
export function answerTokens(text) {
  return String(text ?? '').normalize('NFC').replace(QUOTES, ' ').split(/\s+/)
    .map(token => token.replace(EDGE_PUNCTUATION, ''))
    .filter(Boolean);
}

const lower = token => token.toLocaleLowerCase('de-DE');
const lowerFirst = token => token.charAt(0).toLocaleLowerCase('de-DE') + token.slice(1);
const stripMarks = token => token.normalize('NFD').replace(/\p{M}/gu, '').normalize('NFC');
// "fuer" = "für" (no umlaut keys) and "Cafe" = "Café"; a plain "fur" is not "für".
const UMLAUTS = { ä: 'ae', ö: 'oe', ü: 'ue', Ä: 'Ae', Ö: 'Oe', Ü: 'Ue', ß: 'ss' };
const spell = token => stripMarks(token.replace(/[äöüÄÖÜß]/g, char => UMLAUTS[char]));
const translit = token => lower(spell(token));
// "fur" = "für": only used to tell the learner that an umlaut is missing.
const bare = token => stripMarks(lower(token).replace(/ß/g, 'ss'));
const HAS_UMLAUT = /[äöüßÄÖÜ]/;

function levenshtein(a, b) {
  let previous = Array.from({ length: b.length + 1 }, (_, index) => index);
  for (let i = 1; i <= a.length; i++) {
    const current = [i];
    for (let j = 1; j <= b.length; j++) {
      current[j] = Math.min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    previous = current;
  }
  return previous[b.length];
}

/** Longest common subsequence of two token lists: the index pairs that stay the same. */
function commonPairs(left, right) {
  const a = left.map(translit);
  const b = right.map(translit);
  const table = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  const pairs = [];
  for (let i = 0, j = 0; i < a.length && j < b.length;) {
    if (a[i] === b[j]) { pairs.push([i, j]); i++; j++; }
    else if (table[i + 1][j] >= table[i][j + 1]) i++;
    else j++;
  }
  return pairs;
}

/** Indexes of the right tokens that the fix changed (inserted, replaced or moved). */
export function changedIndexes(wrongTokens, rightTokens) {
  const kept = new Set(commonPairs(wrongTokens, rightTokens).map(([, j]) => j));
  return new Set(rightTokens.map((_, index) => index).filter(index => !kept.has(index)));
}

/** Both sides of a comparison, each token marked when it is not shared. */
export function diffTokens(givenTokens, rightTokens) {
  const pairs = commonPairs(givenTokens, rightTokens);
  const givenKept = new Set(pairs.map(([i]) => i));
  const rightKept = new Set(pairs.map(([, j]) => j));
  return {
    given: givenTokens.map((text, index) => ({ text, changed: !givenKept.has(index) })),
    right: rightTokens.map((text, index) => ({ text, changed: !rightKept.has(index) }))
  };
}

/* Same words as target? null, or which kind of difference was let through. The first word
   may differ in case when it opens the sentence or is lower-case in the target (the learner
   capitalised the start of the answer); a capitalised noun later must stay capitalised. */
function matchTokens(given, target, initialCaseFree) {
  if (given.length !== target.length) return null;
  const found = { caseToken: null, umlautToken: null };
  for (let i = 0; i < given.length; i++) {
    const g = given[i];
    const t = target[i];
    if (g === t) continue;
    const firstFree = i === 0 && initialCaseFree;
    const gSpelled = firstFree ? lowerFirst(spell(g)) : spell(g);
    const tSpelled = firstFree ? lowerFirst(spell(t)) : spell(t);
    if (lower(gSpelled) !== lower(tSpelled)) return null;
    if (gSpelled !== tSpelled) found.caseToken ??= t;
    if (HAS_UMLAUT.test(t) && !HAS_UMLAUT.test(g) && lower(g) !== lower(t)) found.umlautToken ??= t;
  }
  return found;
}

/* Every answer that counts: Mira's fix, or a run of the corrected sentence that holds all the
   words the fix changed ("den", "auf den Bus" for "warte auf den" in "Ich warte auf den Bus").
   A word-order fix and a whole-sentence task need every word of the fix. */
function acceptedWindows(task, givenLength) {
  const right = answerTokens(task.right);
  const wrong = answerTokens(task.wrong);
  const changed = [...changedIndexes(wrong, right)];
  const reordered = wrong.length === right.length && [...wrong.map(translit)].sort().join(' ') === [...right.map(translit)].sort().join(' ');
  const [first, last] = task.kind === 'sentence' || reordered || !changed.length
    ? [0, right.length - 1]
    : [Math.min(...changed), Math.max(...changed)];

  const windows = [];
  const contexts = [];
  for (const sentence of (task.sentences || []).filter(Boolean)) {
    const tokens = answerTokens(sentence);
    const start = findRun(tokens, right);
    if (start < 0) windows.push({ tokens, initialCaseFree: true });
    else contexts.push({ tokens, offset: start });
  }
  // Without the sentence the fix's position is unknown, so its first word may differ in case.
  if (!contexts.length) contexts.push({ tokens: right, offset: 0, unknownPosition: true });
  for (const { tokens, offset, unknownPosition } of contexts) {
    for (let from = 0; from + givenLength <= tokens.length; from++) {
      if (from > offset + first || from + givenLength - 1 < offset + last) continue;
      const slice = tokens.slice(from, from + givenLength);
      const initialCaseFree = from === 0 || !/^\p{Lu}/u.test(slice[0]) || Boolean(unknownPosition && from === offset);
      windows.push({ tokens: slice, initialCaseFree });
    }
  }
  return windows;
}

function findRun(tokens, run) {
  if (!run.length) return -1;
  const needle = run.map(translit);
  for (let start = 0; start + needle.length <= tokens.length; start++) {
    if (needle.every((word, offset) => translit(tokens[start + offset]) === word)) return start;
  }
  return -1;
}

const commaCount = text => (String(text ?? '').match(/,/g) || []).length;

/**
 * Compares the learner's answer with Mira's fix.
 * task: { wrong, right, sentences: [the learner's sentence with this fix, …] }
 * Returns { verdict: 'empty' | 'correct' | 'close' | 'wrong', reason, token }.
 *   correct: reason null | 'umlaut' (written as ae/oe/ue/ss) | 'comma' (a comma is missing)
 *   close:   reason 'case' | 'umlaut' (missing) | 'typo', token = the word to look at
 *   wrong:   reason 'unchanged' (still the original form) | 'different'
 */
export function checkAnswer(answer, task, { spoken = false } = {}) {
  const given = answerTokens(answer);
  if (!given.length) return { verdict: 'empty', reason: null, token: null };
  const right = answerTokens(task.right);
  const wrong = answerTokens(task.wrong);

  for (const window of acceptedWindows(task, given.length)) {
    const match = matchTokens(given, window.tokens, window.initialCaseFree);
    if (!match) continue;
    if (match.caseToken && !spoken) return { verdict: 'close', reason: 'case', token: match.caseToken };
    if (match.umlautToken) return { verdict: 'correct', reason: 'umlaut', token: match.umlautToken };
    const missingComma = commaCount(answer) < commaCount(task.right) && given.length === right.length;
    return { verdict: 'correct', reason: missingComma ? 'comma' : null, token: null };
  }

  if (wrong.length && given.length === wrong.length && given.every((token, index) => translit(token) === translit(wrong[index]))) {
    return { verdict: 'wrong', reason: 'unchanged', token: null };
  }

  if (given.length === right.length) {
    const differing = given.map((_, index) => index).filter(index => translit(given[index]) !== translit(right[index]));
    if (differing.length === 1) {
      const index = differing[0];
      if (bare(given[index]) === bare(right[index])) return { verdict: 'close', reason: 'umlaut', token: given[index] };
      const limit = right[index].length >= 5 ? 2 : 1;
      if (!changedIndexes(wrong, right).has(index) && levenshtein(translit(given[index]), translit(right[index])) <= limit) {
        return { verdict: 'close', reason: 'typo', token: given[index] };
      }
    }
  }
  return { verdict: 'wrong', reason: 'different', token: null };
}

/* --- The hint ladder: 1 the rule, 2 a sentence frame, 3 the solution (shown by the widget). */

const escapeRegExp = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const phrasePattern = tokens => tokens.map(escapeRegExp).join('[\\s,]+');

/** The rule or explanation with Mira's answer taken out, so a hint never gives it away. */
export function maskAnswer(text, task) {
  const right = answerTokens(task.right);
  const wrong = new Set(answerTokens(task.wrong).map(translit));
  const changed = changedIndexes(answerTokens(task.wrong), right);
  const answerWords = new Set(right.filter((_, index) => changed.has(index)).map(translit).filter(word => !wrong.has(word)));
  let masked = String(text ?? '');
  if (right.length) masked = masked.replace(new RegExp(`(?<![\\p{L}])${phrasePattern(right)}(?![\\p{L}])`, 'giu'), '…');
  masked = masked.replace(/([„“"'‚‘»«])([^„“”"'‚‘’»«]{1,40})([“”"'‘’«»])/g, (whole, open, inner, close) => {
    const words = answerTokens(inner);
    return words.length && words.every(word => answerWords.has(translit(word))) ? `${open}…${close}` : whole;
  });
  // "der -> den": the word after an arrow is the answer, however short.
  masked = masked.replace(/(->|→|=>)(\s*)(\p{L}+)/gu, (whole, arrow, space, word) => (answerWords.has(translit(word)) ? `${arrow}${space}…` : whole));
  return masked.replace(/\p{L}+/gu, word => (word.length >= 4 && answerWords.has(translit(word)) ? '…' : word));
}

/** Mira's fix with every changed word cut to its first letter: "in d__ Wohnung". */
export function answerFrame(task) {
  const right = answerTokens(task.right);
  const changed = changedIndexes(answerTokens(task.wrong), right);
  return right.map((token, index) => (changed.has(index)
    ? token.charAt(0) + '_'.repeat(Math.max(1, [...token].length - 1))
    : token)).join(' ');
}

// Letters a hint keeps besides "Richtig ist …" (the typed-turn fallback explanation).
const letters = text => (String(text).replace(/\b(richtig|korrekt)\s+(ist|wäre|heißt)\b/giu, '').match(/\p{L}/gu) || []).length;

/** The first two rungs of the hint ladder (the third is the solution itself). */
export function practiceHints(task) {
  const ruleText = [task.ruleName, task.rule].filter(Boolean).join(': ') || task.explanation || '';
  const masked = maskAnswer(ruleText, task);
  const rule = letters(masked) >= 10 ? masked : (task.categoryLabel ? `Achte auf: ${task.categoryLabel}` : '');
  const hints = [];
  if (rule) hints.push({ kind: 'rule', title: task.ruleName ? 'Die Regel' : 'Darauf kommt es an', text: rule });
  hints.push({ kind: 'frame', title: 'Satzrahmen', text: answerFrame(task) });
  return hints;
}
