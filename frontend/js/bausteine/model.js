/* Pure logic of the Bausteine tab: which bricks a round asks about and how, what each
   exercise accepts, and the shapes the components expect. No DOM, no network. */
import { checkAnswer } from '../shared/answer-check.js';

export const ROUND_SIZE = 8;
export const FIELDS = ['vf', 'lk', 'mf', 'rk', 'nf'];
const CASE_PRIORITY = ['A', 'D', 'G', 'N'];

/** "today", "tomorrow", "in 9 days"; null before the first review. Dates are ISO days. */
export function dueText(due, today) {
  if (!due) return null;
  const days = Math.round((Date.parse(due) - Date.parse(today)) / 86400000);
  if (days <= 0) return 'today';
  return days === 1 ? 'tomorrow' : `in ${days} days`;
}

/** The props every Brick of a chunk shares. */
export function brickProps(chunk, extra = {}) {
  return {
    text: chunk.text, family: chunk.family, needs: chunk.needs, fills: chunk.fills || undefined,
    order: chunk.order || undefined, mastery: chunk.state.mastery, ...extra
  };
}

/** The record ChunkCard and BrickTray read ("Chunk data" in the design system). */
export function cardChunk(chunk, set, level, today) {
  return {
    ...brickProps(chunk), id: chunk.id, gloss: chunk.gloss, example: chunk.example,
    exampleGloss: chunk.example_gloss, level, register: chunk.register, setName: set.title,
    due: dueText(chunk.state.due, today), spoken: chunk.state.spoken
  };
}

export const plainExample = example => String(example || '').replace(/\[\[|\]\]/g, '');

/** The exercises a brick can be asked with; every brick can at least be typed from memory. */
export function exerciseTypes(chunk, sentences) {
  const types = [];
  if (chunk.partner && 'ADG'.includes(chunk.needs[0])) types.push('case');
  if (chunk.clause) types.push('order');
  if (sentences.some(sentence => sentence.chunk_id === chunk.id)) types.push('build');
  types.push('recall');
  return types;
}

/** The next exercise of a brick: it moves through its types review by review. */
export function exerciseFor(chunk, sentences) {
  const types = exerciseTypes(chunk, sentences);
  const type = types[chunk.state.reviews % types.length];
  if (type !== 'build') return { type };
  const own = sentences.filter(sentence => sentence.chunk_id === chunk.id);
  return { type, sentence: own[Math.floor(chunk.state.reviews / types.length) % own.length] };
}

/** Due bricks (longest overdue first), then new ones. With neither: free practice, which
    cannot move a brick forward before its review day. */
export function planRound(set, limit = ROUND_SIZE) {
  const due = set.chunks.filter(chunk => chunk.state.is_due)
    .sort((a, b) => String(a.state.due).localeCompare(String(b.state.due)));
  const fresh = set.chunks.filter(chunk => chunk.state.reviews === 0);
  let chosen = [...due, ...fresh].slice(0, limit);
  const free = chosen.length === 0;
  if (free) {
    const rank = chunk => (chunk.state.mastery === 'learning' ? 0 : 1);
    chosen = [...set.chunks].sort((a, b) => rank(a) - rank(b)).slice(0, limit);
  }
  return {
    free,
    items: chosen.map(chunk => ({ id: chunk.id, meet: chunk.state.reviews === 0, ...exerciseFor(chunk, set.sentences) }))
  };
}

export function roundCounts(set) {
  const due = set.chunks.filter(chunk => chunk.state.is_due).length;
  const fresh = set.chunks.filter(chunk => chunk.state.reviews === 0).length;
  return { due, fresh, size: Math.min(ROUND_SIZE, due + fresh) };
}

function shuffled(items, random) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/** The noun phrases offered for a notch: each distinct form of the partner once. The one in
    the demanded case fits; every other carries the tab of a case it can be. */
export function caseOptions(chunk, random = Math.random) {
  const required = chunk.needs[0];
  const forms = chunk.partner;
  const texts = [...new Set(CASE_PRIORITY.map(kase => forms[kase]))];
  return shuffled(texts.map(text => {
    const fits = text === forms[required];
    return { text, fits, fills: fits ? required : CASE_PRIORITY.find(kase => forms[kase] === text) };
  }), random);
}

export function clauseOptions(chunk, random = Math.random) {
  return shuffled([{ text: chunk.clause.right, fits: true }, { text: chunk.clause.wrong, fits: false }], random);
}

/** A frame with its clause: of a two-part connector ("einerseits … andererseits") the first part. */
export const completion = (chunk, clause) => `${chunk.text.split('…')[0].trim()} ${clause}`;

/** Underscores per letter; with ``firstLetters`` each word keeps its first one (the hint). */
export function maskText(text, firstLetters = false) {
  return String(text).replace(/\p{L}+/gu, word => (firstLetters ? word[0] : '_') + '_'.repeat(word.length - 1));
}

/** A typed chunk: 'correct', 'close' (capitals or umlaut), 'wrong' or 'empty'. */
export function checkRecall(answer, chunk) {
  return checkAnswer(answer, { wrong: '', right: chunk.text, kind: 'sentence', sentences: [] });
}

/* ---------- Baseplate exercise ---------- */

/** Every brick of a sentence with a key and its place: 'left', 'right' or a constituent index. */
export function buildPieces(sentence) {
  const pieces = [{ key: 'left', place: 'left', brick: sentence.left }];
  sentence.middle.forEach((constituent, index) => {
    constituent.bricks.forEach((brick, position) => pieces.push({ key: `m${index}-${position}`, place: index, brick }));
  });
  if (sentence.right) pieces.push({ key: 'right', place: 'right', brick: sentence.right });
  return pieces;
}

const keysOf = (sentence, index) => sentence.middle[index].bricks.map((_, position) => `m${index}-${position}`);

/** The model sentence as keys per field. */
export function modelFields(sentence) {
  const middle = sentence.middle.map((_, index) => index).filter(index => index !== sentence.opens);
  return {
    vf: sentence.opens == null ? [] : keysOf(sentence, sentence.opens),
    lk: ['left'],
    mf: middle.flatMap(index => keysOf(sentence, index)),
    rk: sentence.right ? ['right'] : [],
    nf: []
  };
}

const same = (a, b) => a.length === b.length && a.every((value, index) => value === b[index]);

const MESSAGES = {
  lk: { main: 'Verb ① takes the finite verb, and only that.', question: 'In a Ja/Nein-Frage the finite verb opens in Verb ①.', sub: 'The Konnektor opens a Nebensatz.' },
  rk: { main: 'The rest of the verb closes the Satzklammer in Verb ②.', question: 'The rest of the verb closes the Satzklammer in Verb ②.', sub: 'In a Nebensatz the whole verb goes to the end.' },
  vf: { question: 'In a Ja/Nein-Frage the Vorfeld stays empty.', sub: 'A Nebensatz has no Vorfeld.' }
};

/** Judges a plate. Word order rules are hard errors; an unusual but not rule-breaking
    Mittelfeld order is reported as 'order', to be compared rather than called wrong.
    Returns { verdict: 'incomplete' | 'wrong' | 'order' | 'correct', issue, keys }. */
export function checkBuild(sentence, placed) {
  const wrong = (issue, keys) => ({ verdict: 'wrong', issue, keys });
  const pieces = buildPieces(sentence);
  const used = FIELDS.flatMap(field => placed[field] || []);
  if (used.length < pieces.length) return { verdict: 'incomplete', issue: 'Place every brick first.', keys: [] };
  const field = name => placed[name] || [];
  const kind = sentence.kind;
  if (!same(field('lk'), ['left'])) return wrong(MESSAGES.lk[kind], field('lk').filter(key => key !== 'left'));
  const rest = sentence.right ? ['right'] : [];
  if (!same(field('rk'), rest)) return wrong(MESSAGES.rk[kind], field('rk').filter(key => key !== 'right'));
  if (field('nf').length) return wrong('Nothing belongs in the Nachfeld here.', field('nf'));
  const vf = field('vf');
  let opener = null;
  if (kind !== 'main') {
    if (vf.length) return wrong(MESSAGES.vf[kind], vf);
  } else {
    opener = sentence.middle.findIndex((_, index) => same(keysOf(sentence, index), vf));
    if (opener < 0) return wrong('The Vorfeld takes exactly one brick or one coupled group.', vf);
    if (!sentence.middle[opener].can_open) return wrong('This brick stays in the Mittelfeld.', vf);
  }
  const mf = field('mf');
  const inMiddle = sentence.middle.map((_, index) => index).filter(index => index !== opener);
  for (const index of inMiddle) {
    const keys = keysOf(sentence, index);
    const start = mf.indexOf(keys[0]);
    if (start < 0 || !same(mf.slice(start, start + keys.length), keys)) {
      return wrong('A preposition and its noun stay together, in that order.', keys);
    }
  }
  const order = inMiddle.map(index => mf.indexOf(keysOf(sentence, index)[0]));
  if (order.some((position, i) => i && position < order[i - 1])) {
    return { verdict: 'order', issue: 'Not the usual order in the Mittelfeld. Compare the two plates.', keys: [] };
  }
  return { verdict: 'correct', issue: null, keys: [] };
}

const capitalised = text => text.charAt(0).toLocaleUpperCase('de-DE') + text.slice(1);

/** BrickProps per field for the Baseplate; the brick that opens the sentence gets a capital. */
export function plateFields(sentence, placed, extra = () => ({})) {
  const bricks = new Map(buildPieces(sentence).map(piece => [piece.key, piece.brick]));
  const first = sentence.kind === 'sub' ? null : (placed.vf?.[0] || placed.lk?.[0]);
  return Object.fromEntries(FIELDS.map(field => [field, (placed[field] || []).map(key => {
    const brick = bricks.get(key);
    return { ...brick, text: key === first ? capitalised(brick.text) : brick.text, ...extra(key) };
  })]));
}
