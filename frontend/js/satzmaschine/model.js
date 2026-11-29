/* The reading of a text, ready to draw: every token is laid over the original sentence
   text, so spelling, punctuation and spaces stay exactly as typed. Long texts arrive
   sentence by sentence, so token ids are stable per sentence (sentence index × STRIDE + n)
   and a sentence can be filled in later without renumbering the rest.
   Pure functions, no DOM, no network. */

import { TEKAMOLO } from './labels.js';

export const MAX_SELECTION = 30; // tokens; a selection never leaves its sentence
export const STRIDE = 2048; // > the most tokens one sentence can have (40 chunks × 30 tokens)

/* Split a sentence's text into gaps and tokens. Tokens are found in order from a cursor;
   a token the text does not contain (a parse the server could not fully vouch for) is
   still shown, after a space, and the sentence is marked as misaligned. */
function alignSentence(sentence) {
  const text = sentence.text || '';
  const lower = text.toLowerCase();
  const parts = [];
  let cursor = 0;
  let misaligned = false;
  sentence.chunks.forEach((chunk, chunkIdx) => {
    chunk.tokens.forEach((token, tokenIdx) => {
      const wanted = String(token.text || '');
      let at = text.indexOf(wanted, cursor);
      if (at < 0) at = lower.indexOf(wanted.toLowerCase(), cursor);
      if (at < 0 || !wanted) {
        misaligned = true;
        if (parts.length) parts.push({ kind: 'gap', text: ' ' });
        parts.push({ kind: 'token', chunkIdx, tokenIdx, text: wanted });
        return;
      }
      if (at > cursor) parts.push({ kind: 'gap', text: text.slice(cursor, at) });
      parts.push({ kind: 'token', chunkIdx, tokenIdx, text: text.slice(at, at + wanted.length) });
      cursor = at + wanted.length;
    });
  });
  if (cursor < text.length) parts.push({ kind: 'gap', text: text.slice(cursor) });
  return { parts, misaligned };
}

/* ready: has a reading · error: will not get one · pending: waits for the server. */
function statusOf(source) {
  if (source.error) return 'error';
  return source.chunks?.length ? 'ready' : 'pending';
}

/* (Re)build one sentence's tokens from its source and register them in the reading. */
function fillSentence(reading, sentence) {
  for (const id of sentence.tokenIds) reading.tokens.delete(id);
  const source = sentence.source;
  Object.assign(sentence, {
    translation: source.translation || '',
    structure: source.structure || '',
    verb_logic: source.verb_logic || '',
    concepts: source.concepts || [],
    error: source.error || null,
    cached: Boolean(source.cached),
    status: statusOf(source),
    chunks: source.error ? [] : (source.chunks || []).map(chunk => ({ ...chunk, tokens: chunk.tokens || [], tokenIds: [] })),
    tokenIds: [],
    parts: [],
    misaligned: false,
  });
  if (sentence.status !== 'ready') return sentence;
  const { parts, misaligned } = alignSentence(sentence);
  sentence.misaligned = misaligned;
  let next = sentence.index * STRIDE;
  sentence.parts = parts.map(part => {
    if (part.kind !== 'token') return part;
    const chunk = sentence.chunks[part.chunkIdx];
    const token = {
      id: next,
      text: part.text,
      data: chunk.tokens[part.tokenIdx],
      chunk,
      chunkIdx: part.chunkIdx,
      sentence,
      lastInChunk: part.tokenIdx === chunk.tokens.length - 1,
    };
    next += 1;
    reading.tokens.set(token.id, token);
    chunk.tokenIds.push(token.id);
    sentence.tokenIds.push(token.id);
    return { kind: 'token', id: token.id };
  });
  return sentence;
}

/* paragraph = { text, sentences: [{ id, paragraph, text, cached?, translation, structure,
   verb_logic, concepts, chunks: [{ role, translation, case, pos, tekamolo, note, tokens }],
   error }] }. Sentences without chunks and without an error are pending. */
export function buildReading(paragraph) {
  const reading = { tokens: new Map(), sentences: [], byId: new Map(), paragraphs: [] };
  const paragraphs = new Map();
  (paragraph?.sentences || []).forEach((source, index) => {
    const sentence = fillSentence(reading, {
      id: source.id, paragraph: Number(source.paragraph) || 1, text: source.text || '',
      index, number: index + 1, source, tokenIds: [],
    });
    reading.sentences.push(sentence);
    reading.byId.set(sentence.id, sentence);
    if (!paragraphs.has(sentence.paragraph)) paragraphs.set(sentence.paragraph, []);
    paragraphs.get(sentence.paragraph).push(sentence);
  });
  reading.paragraphs = [...paragraphs.entries()].sort((a, b) => a[0] - b[0]).map(([number, list]) => ({ number, sentences: list }));
  return reading;
}

/* A reading arrived for a pending sentence (or it failed): store it and rebuild its tokens. */
export function applyReading(reading, sentenceId, data) {
  const sentence = reading?.byId.get(sentenceId);
  if (!sentence) return null;
  const { text: _text, ...fields } = data;
  Object.assign(sentence.source, fields);
  return fillSentence(reading, sentence);
}

export function sentenceOf(reading, sentenceId) {
  return reading?.byId.get(sentenceId) || null;
}

export function tokenAt(reading, id) {
  return reading?.tokens.get(Number(id)) || null;
}

/* The next (step 1) or previous (step -1) token, crossing into the next analysed sentence. */
export function adjacentToken(reading, token, step) {
  const own = token.sentence.tokenIds;
  const at = own.indexOf(token.id) + step;
  if (at >= 0 && at < own.length) return reading.tokens.get(own[at]);
  for (let index = token.sentence.index + step; index >= 0 && index < reading.sentences.length; index += step) {
    const ids = reading.sentences[index].tokenIds;
    if (ids.length) return reading.tokens.get(step > 0 ? ids[0] : ids[ids.length - 1]);
  }
  return null;
}

/* Token ids from anchor to focus, kept inside the anchor's sentence and capped. */
export function rangeIds(reading, anchorId, focusId) {
  const anchor = tokenAt(reading, anchorId);
  if (!anchor) return [];
  const ids = anchor.sentence.tokenIds;
  const first = ids[0];
  const last = ids[ids.length - 1];
  const focus = Math.min(Math.max(tokenAt(reading, focusId) ? Number(focusId) : anchor.id, first), last);
  let from = Math.min(anchor.id, focus);
  let to = Math.max(anchor.id, focus);
  if (to - from + 1 > MAX_SELECTION) {
    if (focus < anchor.id) from = to - MAX_SELECTION + 1;
    else to = from + MAX_SELECTION - 1;
  }
  const range = [];
  for (let id = from; id <= to; id += 1) range.push(id);
  return range;
}

/* The chunks a set of tokens touches, in order, each once. */
export function chunksOf(tokens) {
  const seen = new Set();
  const chunks = [];
  for (const token of tokens) {
    if (seen.has(token.chunk)) continue;
    seen.add(token.chunk);
    chunks.push(token.chunk);
  }
  return chunks;
}

/* German phrase and its English meaning. Only one word or the whole sentence has an exact
   translation; anything else joins the chunk translations and says so (approximate). */
export function describeSelection(tokens) {
  if (!tokens.length) return { de: '', en: '', approximate: false, chunks: [] };
  const chunks = chunksOf(tokens);
  const sentence = tokens[0].sentence;
  const de = phraseText(tokens);
  if (tokens.length === 1) {
    const [token] = tokens;
    const word = token.data.translation || token.chunk.translation;
    const inChunk = token.chunk.tokens.length > 1 && token.chunk.translation && token.chunk.translation !== word;
    return { de, en: word, chunkEn: inChunk ? token.chunk.translation : '', approximate: false, chunks };
  }
  if (tokens.length === sentence.tokenIds.length) return { de, en: sentence.translation, approximate: false, chunks };
  const whole = chunks.length === 1 && chunks[0].tokenIds.length === tokens.length;
  return {
    de,
    en: chunks.map(chunk => chunk.translation).filter(Boolean).join(' '),
    approximate: !whole,
    chunks,
  };
}

/* The marked words as they stand in the sentence (with the commas between them). */
export function phraseText(tokens) {
  if (!tokens.length) return '';
  const byId = new Map(tokens.map(token => [token.id, token]));
  let text = '';
  let inside = false;
  for (const part of tokens[0].sentence.parts) {
    if (part.kind === 'token') {
      if (!byId.has(part.id)) continue;
      inside = true;
      text += byId.get(part.id).text;
      byId.delete(part.id);
      if (!byId.size) break;
    } else if (inside) {
      text += part.text;
    }
  }
  return text.replace(/\s+/g, ' ').trim();
}

/* T, K, M, L slots of a sentence: the chunk texts that fill each one, in order. */
export function tekamoloSlots(sentence) {
  return TEKAMOLO.map(([code, name, question]) => {
    const values = (sentence?.chunks || []).filter(chunk => chunk.tekamolo === code)
      .map(chunk => chunk.tokens.map(token => token.text).join(' '));
    return { code, name, question, values };
  });
}

/* Concept → number of sentences that show it, in a stable order (most frequent first). */
export function conceptCounts(reading) {
  const counts = new Map();
  for (const sentence of reading?.sentences || []) {
    for (const concept of sentence.concepts) counts.set(concept, (counts.get(concept) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

/* How far the analysis is: ready, failed and still pending sentences. */
export function progressOf(reading) {
  const counts = { ready: 0, error: 0, pending: 0, total: reading?.sentences.length || 0 };
  for (const sentence of reading?.sentences || []) counts[sentence.status] += 1;
  return counts;
}

/* Words in a text, counted like the input box counts them. */
export function countWords(text) {
  return (String(text || '').match(/[\p{L}\p{N}]+(?:[-'’][\p{L}\p{N}]+)*/gu) || []).length;
}

/* Words still waiting for a model call: pending sentences that are not cached (a repeated
   sentence counts once, it is sent once). */
export function newWordCount(reading) {
  const seen = new Set();
  let words = 0;
  for (const sentence of reading?.sentences || []) {
    if (sentence.status !== 'pending' || sentence.cached || seen.has(sentence.text)) continue;
    seen.add(sentence.text);
    words += countWords(sentence.text);
  }
  return words;
}

/* Sentences prepared later join the text as a new paragraph with fresh ids. */
export function appendSentences(paragraph, added) {
  const sentences = paragraph?.sentences || [];
  const nextParagraph = Math.max(0, ...sentences.map(sentence => Number(sentence.paragraph) || 1));
  const offsets = new Map();
  const renumbered = added.map((sentence, index) => {
    const own = Number(sentence.paragraph) || 1;
    if (!offsets.has(own)) offsets.set(own, nextParagraph + offsets.size + 1);
    return { ...sentence, id: `s${sentences.length + index + 1}`, paragraph: offsets.get(own) };
  });
  const text = [paragraph?.text, ...added.length ? [added.map(sentence => sentence.text).join(' ')] : []]
    .filter(Boolean).join('\n\n');
  return { text, sentences: [...sentences, ...renumbered] };
}
