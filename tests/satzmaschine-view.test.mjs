import test from 'node:test';
import assert from 'node:assert/strict';
import { MiraSatzmaschine } from '../frontend/js/satzmaschine.js';
import {
  adjacentToken, appendSentences, applyReading, buildReading, conceptCounts, describeSelection, MAX_SELECTION,
  newWordCount, phraseText, progressOf, rangeIds, STRIDE, tekamoloSlots,
} from '../frontend/js/satzmaschine/model.js';
import { CACHED_BATCH, FRESH_BATCH } from '../frontend/js/satzmaschine/loader.js';
import { AUTO_ANALYSE_WORDS } from '../frontend/js/satzmaschine/input-view.js';
import { SAMPLE_PARAGRAPHS } from '../frontend/js/satzmaschine/samples.js';

// A root without a page: views that need the DOM do nothing, state logic still runs.
const fakeRoot = () => ({ querySelector: () => null, querySelectorAll: () => [], ownerDocument: {}, contains: () => false });

function reader(fetchImpl, win = {}, options = {}) {
  return new MiraSatzmaschine(fakeRoot(), { fetchImpl, win: { setTimeout, clearTimeout, ...win }, ...options });
}

const umzug = () => structuredClone(SAMPLE_PARAGRAPHS[0].analysis);
const wordsOf = text => text.toLowerCase().replace(/[.,!?;:"„“”‚‘'()«»…–—]/g, ' ').split(/\s+/).filter(Boolean);
const s2 = n => STRIDE + n; // token n of the second sentence

const ES_REGNET = {
  translation: 'It is raining.', structure: 'Hauptsatz', verb_logic: '', concepts: ['PRAETERITUM'], error: null, chunks: [
    { role: 'Subjekt', translation: 'it', case: 'NOM', pos: 'PRON', tekamolo: '', note: '', tokens: [{ text: 'Es', translation: 'it', pos: 'PRON', case: 'NOM', lemma: '', note: '' }] },
    { role: 'Verb', translation: 'rains', case: 'NONE', pos: 'VERB', tekamolo: '', note: '', tokens: [{ text: 'regnet', translation: 'rains', pos: 'VERB', case: 'NONE', lemma: 'regnen', note: '' }] },
  ],
};

test('every sample token lies over its sentence text, in order (the server checks the same)', () => {
  for (const sample of SAMPLE_PARAGRAPHS) {
    const reading = buildReading(structuredClone(sample.analysis));
    for (const sentence of reading.sentences) {
      assert.equal(sentence.status, 'ready');
      assert.equal(sentence.misaligned, false, sentence.text);
      const tokens = sentence.chunks.flatMap(chunk => chunk.tokens.map(token => token.text.toLowerCase()));
      assert.deepEqual(tokens, wordsOf(sentence.text), sentence.text);
      const rebuilt = sentence.parts.map(part => (part.kind === 'gap' ? part.text : reading.tokens.get(part.id).text)).join('');
      assert.equal(rebuilt, sentence.text);
      for (const chunk of sentence.chunks) {
        assert.ok(chunk.role && chunk.translation, `${sentence.text}: chunk without role or translation`);
        for (const token of chunk.tokens) assert.ok(token.translation, `${token.text} has no translation`);
      }
    }
  }
});

test('token ids are stable per sentence; paragraphs are grouped', () => {
  const reading = buildReading(umzug());
  assert.deepEqual(reading.paragraphs.map(p => [p.number, p.sentences.length]), [[1, 2], [2, 1]]);
  const [first, second] = reading.sentences;
  assert.equal(first.tokenIds[0], 0);
  assert.equal(second.tokenIds[0], STRIDE);
  assert.equal(second.number, 2);
  const last = reading.tokens.get(first.tokenIds.at(-1));
  assert.equal(last.text, 'gezogen');
  assert.equal(last.lastInChunk, true);
  assert.ok(second.parts.some(part => part.kind === 'gap' && part.text === ', '));
  assert.equal(adjacentToken(reading, last, 1).text, 'Weil');
  assert.equal(adjacentToken(reading, reading.tokens.get(STRIDE), -1).text, 'gezogen');
});

test('a pending sentence gets its reading later without touching the others', () => {
  const paragraph = { text: 'x', sentences: [
    { id: 's1', paragraph: 1, text: 'Es regnet.', cached: true },
    { id: 's2', paragraph: 1, text: 'Ich gehe.', error: 'zu lang' },
  ] };
  const reading = buildReading(paragraph);
  assert.deepEqual(reading.sentences.map(sentence => sentence.status), ['pending', 'error']);
  assert.deepEqual(progressOf(reading), { ready: 0, error: 1, pending: 1, total: 2 });
  applyReading(reading, 's1', { text: 'Es regnet.', ...ES_REGNET });
  const [sentence] = reading.sentences;
  assert.equal(sentence.status, 'ready');
  assert.deepEqual(sentence.tokenIds, [0, 1]);
  assert.equal(reading.tokens.get(1).text, 'regnet');
  assert.equal(paragraph.sentences[0].chunks.length, 2, 'the source keeps the reading (for appended text)');
  assert.deepEqual(progressOf(reading), { ready: 1, error: 1, pending: 0, total: 2 });
  applyReading(reading, 's1', { error: 'kaputt' });
  assert.equal(reading.tokens.size, 0);
});

test('a token the text does not contain is still shown and marks the sentence', () => {
  const paragraph = umzug();
  paragraph.sentences[0].chunks[0].tokens[0].text = 'Vorigen';
  const sentence = buildReading(paragraph).sentences[0];
  assert.equal(sentence.misaligned, true);
  assert.equal(sentence.tokenIds.length, 11);
});

test('a range stays inside its sentence and is capped', () => {
  const reading = buildReading(umzug());
  const [first, second] = reading.sentences;
  assert.deepEqual(rangeIds(reading, 2, 4), [2, 3, 4]);
  assert.deepEqual(rangeIds(reading, 4, 2), [2, 3, 4]);
  assert.deepEqual(rangeIds(reading, first.tokenIds.at(-1), second.tokenIds[3]), [first.tokenIds.at(-1)]);
  const words = Array.from({ length: 40 }, (_, n) => `w${n}`);
  const long = buildReading({ sentences: [{ id: 's1', text: words.join(' '), chunks: [{ role: 'x', translation: 'x', tokens: words.map(text => ({ text, translation: text })) }] }] });
  assert.equal(rangeIds(long, 0, 39).length, MAX_SELECTION);
  assert.equal(rangeIds(long, 39, 0)[0], 39 - MAX_SELECTION + 1);
});

test('selection meaning: one word, a whole block, a whole sentence or approximate', () => {
  const reading = buildReading(umzug());
  const t = ids => ids.map(id => reading.tokens.get(id));
  const one = describeSelection(t([1]));
  assert.deepEqual([one.de, one.en, one.chunkEn, one.approximate], ['Sommer', 'summer', 'last summer', false]);
  const block = describeSelection(t([0, 1]));
  assert.deepEqual([block.de, block.en, block.approximate], ['Letzten Sommer', 'last summer', false]);
  const sentence = describeSelection(t(reading.sentences[0].tokenIds));
  assert.equal(sentence.en, 'Last summer my sister moved to Berlin with her boyfriend.');
  const mixed = describeSelection(t([1, 2, 3]));
  assert.equal(mixed.approximate, true);
  assert.equal(mixed.chunks.length, 3);
  assert.equal(phraseText(t([s2(5), s2(6), s2(7)])), 'hoch sind, wohnen');
});

test('TeKaMoLo slots and concept counts come from the reading', () => {
  const reading = buildReading(umzug());
  const slots = tekamoloSlots(reading.sentences[0]);
  assert.deepEqual(slots.map(slot => [slot.code, slot.values]), [
    ['T', ['Letzten Sommer']], ['K', []], ['M', ['mit ihrem Freund']], ['L', ['nach Berlin']],
  ]);
  const counts = new Map(conceptCounts(reading));
  assert.equal(counts.get('INVERSION'), 3);
  assert.equal(counts.get('TRENNBAR'), 1);
  assert.deepEqual(conceptCounts(reading).slice(0, 2).map(([code]) => code), ['ADJ_DEKL', 'INVERSION']);
});

test('sentences added later get fresh ids and a new paragraph', () => {
  const paragraph = umzug();
  const added = [{ id: 's1', paragraph: 1, text: 'Es regnet.', chunks: [] }];
  const result = appendSentences(paragraph, added);
  assert.equal(result.sentences.length, 4);
  assert.deepEqual([result.sentences[3].id, result.sentences[3].paragraph], ['s4', 3]);
  assert.ok(result.text.endsWith('\n\nEs regnet.'));
});

test('tokens carry case, word class, TeKaMoLo and the end-of-block marks; model text is escaped', () => {
  const view = reader();
  const paragraph = umzug();
  paragraph.sentences[0].chunks[3].role = '<img src=x onerror=alert(1)>';
  paragraph.sentences[0].translation = '<b>x</b>';
  view.paragraph = paragraph;
  view.reading = buildReading(paragraph);
  view.focusId = 0;
  view.interlinear = true;
  const html = view.sentenceWrapHTML(view.reading.sentences[0]);
  assert.match(html, /^<span class="sm-sent-wrap" id="sm-w-s1"><span class="sm-sent" id="sm-s-s1"/);
  assert.match(html, /<span class="sm-tok" id="sm-t-0" data-token="0" data-case="AKK" data-wc="ADJ" data-tkml="T" tabindex="0"/);
  assert.match(html, /data-token="1" data-case="AKK" data-wc="NOUN" data-tkml="T" data-case-mark="A" data-tkml-mark="T" tabindex="-1"/);
  assert.match(html, /data-wc="VERB"[^>]*>ist</);
  assert.match(html, /data-action="select-sentence" data-sentence="s1"/);
  assert.match(html, /<span class="sm-inter" lang="en">&lt;b&gt;x&lt;\/b&gt;<\/span><\/span>$/);
  assert.ok(html.includes('Berlin</span> <span'), 'spaces between words are kept');
  assert.ok(html.includes('gezogen</span>.</span><span class="sm-inter"'), 'the full stop is kept');
  assert.ok(!html.includes('<img'));
  const card = view.phraseHTML([5, 6, 7, 8].map(id => view.reading.tokens.get(id)));
  assert.ok(card.includes('&lt;img src=x onerror=alert(1)&gt;'));
  assert.ok(!card.includes('<img'));
});

test('pending and unanalysable sentences show their text', () => {
  const view = reader();
  view.reading = buildReading({ text: 'X', sentences: [
    { id: 's1', paragraph: 1, text: 'Ich gehe <heute>.', cached: false },
    { id: 's2', paragraph: 1, text: 'Ich gehe.', error: 'Kein Schlüssel', chunks: [] },
  ] });
  view.reading.sentences[0].loading = true;
  assert.match(view.sentenceHTML(view.reading.sentences[0]), /class="sm-sent is-pending is-loading" id="sm-s-s1"[^>]*><span class="sm-num" aria-hidden="true">1<\/span>Ich gehe &lt;heute&gt;\.<\/span>/);
  const html = view.sentenceHTML(view.reading.sentences[1]);
  assert.match(html, /class="sm-sent is-error"/);
  assert.match(html, /Ich gehe\. <span class="sm-sent-error" role="note">Kein Schlüssel<\/span>/);
});

test('a text of 10,000+ words builds and renders quickly', () => {
  const view = reader();
  const sentence = 'Am Wochenende fahren meine Freunde und ich mit dem Zug in die Berge.';
  const sentences = Array.from({ length: 800 }, (_, index) => ({ id: `s${index + 1}`, paragraph: Math.floor(index / 20) + 1, text: sentence, cached: false }));
  const started = performance.now();
  view.reading = buildReading({ text: '', sentences });
  const html = view.readerHTML();
  assert.equal(view.reading.paragraphs.length, 40);
  assert.equal((html.match(/class="sm-sent is-pending"/g) || []).length, 800);
  const words = sentences.reduce((sum, item) => sum + wordsOf(item.text).length, 0);
  assert.equal(words, 10_400);
  // All 800 readings arrive: 10,400 tokens.
  const tokens = sentence.replace('.', '').split(' ').map(text => ({ text, translation: text }));
  for (const item of view.reading.sentences) applyReading(view.reading, item.id, { chunks: [{ role: 'x', translation: 'x', tokens }] });
  assert.equal(view.reading.tokens.size, 10_400);
  assert.equal((view.readerHTML().match(/class="sm-tok"/g) || []).length, 10_400);
  assert.ok(performance.now() - started < 1500, `took ${performance.now() - started} ms`);
});

test('inspector cards: word with lemma and notes, blueprint blocks, verb rule and TeKaMoLo', () => {
  const view = reader();
  view.reading = buildReading(umzug());
  const word = view.wordHTML(view.reading.tokens.get(0));
  assert.match(word, /<strong lang="de">Letzten<\/strong>/);
  assert.match(word, /„Letzten Sommer“/);
  assert.match(word, /AKKUSATIV <small>\(Wen\/Was\?\)<\/small>/);
  assert.match(word, /Grundform<\/dt><dd><span class="sm-lemma" lang="de">letzt-<\/span>/);
  assert.match(word, /Zeitangaben ohne Präposition stehen im Akkusativ/);
  assert.match(word, /starke Endung -en/);
  const pills = view.phraseHTML([0, 1, 2].map(id => view.reading.tokens.get(id)));
  assert.match(pills, /sm-word-pill case-AKK"><strong lang="de">Letzten<\/strong><small>A<\/small>/);
  assert.match(pills, /≈ /);
});

test('pinning keeps one contiguous range; Shift extends, a second click on the same word clears', () => {
  const view = reader();
  view.paragraph = umzug();
  view.reading = buildReading(view.paragraph);
  const shown = [];
  view.showSelection = tokens => shown.push(tokens.map(token => token.text).join(' '));
  view.showFocus = () => {};
  const down = (id, extra = {}) => view.handlePointerDown({
    target: { closest: () => ({ dataset: { token: String(id) } }) }, button: 0, pointerId: 1, preventDefault() {}, ...extra,
  });
  view.root.contains = () => true;
  down(2);
  view.handlePointerUp({ pointerId: 1 });
  assert.deepEqual(view.selection, [2]);
  down(5, { shiftKey: true });
  assert.deepEqual(view.selection, [2, 3, 4, 5]);
  assert.equal(shown.at(-1), 'ist meine Schwester mit');
  down(9);
  view.handlePointerUp({ pointerId: 1 });
  down(9);
  assert.deepEqual(view.selection, []);
  view.selectChunk('s1', 3);
  assert.equal(shown.at(-1), 'mit ihrem Freund');
  view.selectSentence('s3');
  assert.ok(shown.at(-1).startsWith('Am Wochenende'));
});

// autoAnalyseWords 0: every text counts as long, so new sentences load only on screen.
function loaderView(replies, { autoAnalyseWords = 0 } = {}) {
  const requests = [];
  const view = reader(async (url, options) => {
    requests.push([url, JSON.parse(options.body)]);
    const reply = replies.shift();
    if (reply instanceof Error) throw reply;
    return { ok: true, json: async () => reply };
  }, {}, { autoAnalyseWords });
  view.showView = () => {};
  view.renderEmptyInspector = () => {};
  return { view, requests };
}

const ready = text => ({ text, ...ES_REGNET });
const settle = () => new Promise(resolve => setTimeout(resolve, 0));
const afterScroll = () => new Promise(resolve => setTimeout(resolve, 520)); // SETTLE_MS + a bit

test('analyse: prepares the text, then loads cached sentences at once and new ones only on screen', async () => {
  const prepared = { text: '', words: 8, sentences: [
    { id: 's1', paragraph: 1, text: 'Es regnet.', cached: true, error: null },
    { id: 's2', paragraph: 1, text: 'Es regnet sehr.', cached: false, error: null },
    { id: 's3', paragraph: 2, text: 'Es regnet heute.', cached: false, error: null },
  ] };
  const { view, requests } = loaderView([prepared, { sentences: [ready('Es regnet.')], cached_sentences: 1, key_missing: false }]);
  await view.analyzeText('Es regnet. Es regnet sehr.\n\nEs regnet heute.');
  await settle();
  assert.deepEqual(requests.map(([url, body]) => [url, body.text || body.sentences]), [
    ['/api/mira/satzmaschine/prepare', 'Es regnet. Es regnet sehr.\n\nEs regnet heute.'],
    ['/api/mira/satzmaschine/analyze', ['Es regnet.']],
  ]);
  assert.deepEqual(view.reading.sentences.map(sentence => sentence.status), ['ready', 'pending', 'pending']);
  assert.equal(view.focusId, 0, 'the first analysed word gets the tab stop');

  const batches = [];
  view.fetchImpl = async (url, options) => {
    const { sentences } = JSON.parse(options.body);
    batches.push(sentences);
    return { ok: true, json: async () => ({ sentences: sentences.map(ready), key_missing: false }) };
  };
  view.handleVisibility([{ target: { dataset: { sentence: 's3' } }, isIntersecting: true }]);
  await afterScroll();
  assert.deepEqual(batches, [['Es regnet heute.']]);
  assert.equal(view.reading.byId.get('s2').status, 'pending', 'off-screen sentences cost nothing');
  view.toggleLoadAll();
  await settle();
  assert.deepEqual(batches.at(-1), ['Es regnet sehr.']);
  assert.deepEqual(view.reading.sentences.map(sentence => sentence.status), ['ready', 'ready', 'ready']);
});

test('a repeated sentence is sent once and fills every copy', async () => {
  const prepared = { text: '', words: 6, sentences: ['s1', 's2', 's3'].map((id, index) => ({ id, paragraph: 1, text: index === 1 ? 'Ich gehe.' : 'Es regnet.', cached: false, error: null })) };
  const { view, requests } = loaderView([prepared]);
  await view.analyzeText('Es regnet. Ich gehe. Es regnet.');
  const batches = [];
  view.fetchImpl = async (url, options) => {
    const { sentences } = JSON.parse(options.body);
    batches.push(sentences);
    return { ok: true, json: async () => ({ sentences: sentences.map(text => (text === 'Es regnet.' ? ready(text) : { text, error: 'x', chunks: [] })), key_missing: false }) };
  };
  view.loadAll = true;
  view.pump();
  await settle();
  assert.equal(requests.length, 1);
  assert.deepEqual(batches, [['Es regnet.', 'Ich gehe.']]);
  assert.deepEqual(view.reading.sentences.map(sentence => sentence.status), ['ready', 'error', 'ready']);
});

test('fast scrolling past a sentence does not analyse it', async () => {
  const { view, requests } = loaderView([{ text: '', words: 2, sentences: [{ id: 's1', paragraph: 1, text: 'Es regnet.', cached: false, error: null }] }]);
  await view.analyzeText('Es regnet.');
  view.handleVisibility([{ target: { dataset: { sentence: 's1' } }, isIntersecting: true }]);
  view.handleVisibility([{ target: { dataset: { sentence: 's1' } }, isIntersecting: false }]);
  await afterScroll();
  assert.equal(requests.length, 1, 'only the prepare request');
});

test('loader batches: 50 cached per request, 6 new on screen, the rest only after "Alle analysieren"', () => {
  const view = reader();
  const sentences = Array.from({ length: 120 }, (_, index) => ({ id: `s${index + 1}`, paragraph: 1, text: `Satz ${index}.`, cached: index < 70 }));
  view.reading = buildReading({ sentences });
  view.visible = new Set(sentences.slice(100).map(sentence => sentence.id));
  let batch = view.nextBatch();
  assert.equal(batch.length, CACHED_BATCH);
  batch.forEach(sentence => { sentence.loading = true; });
  batch = view.nextBatch();
  assert.equal(batch.length, 20);
  batch.forEach(sentence => { sentence.loading = true; });
  batch = view.nextBatch();
  assert.deepEqual(batch.map(sentence => sentence.id), ['s101', 's102', 's103', 's104', 's105', 's106']);
  assert.equal(batch.length, FRESH_BATCH);
  view.visible = new Set();
  assert.deepEqual(view.nextBatch(), []);
  view.loadAll = true;
  assert.equal(view.nextBatch()[0].id, 's71');
});

test('without a key the loader stops and the sentences stay pending; failed requests retry once', async () => {
  const prepared = () => ({ text: '', words: 4, sentences: [
    { id: 's1', paragraph: 1, text: 'Es regnet.', cached: false, error: null },
    { id: 's2', paragraph: 1, text: 'Es regnet sehr.', cached: false, error: null },
  ] });
  const { view, requests } = loaderView([prepared(), { sentences: [{ text: 'Es regnet.', error: 'Schlüssel fehlt', chunks: [] }], key_missing: true }]);
  await view.analyzeText('Es regnet. Es regnet sehr.');
  view.handleVisibility([{ target: { dataset: { sentence: 's1' } }, isIntersecting: true }]);
  await afterScroll();
  assert.equal(view.loadStopped, 'Schlüssel fehlt');
  assert.equal(view.reading.byId.get('s1').status, 'pending');
  view.handleVisibility([{ target: { dataset: { sentence: 's2' } }, isIntersecting: true }]);
  await afterScroll();
  assert.equal(requests.length, 2, 'no more requests after key_missing');

  const flaky = loaderView([prepared(), new TypeError('offline'), new TypeError('offline')]);
  await flaky.view.analyzeText('Es regnet. Es regnet sehr.');
  flaky.view.handleVisibility([{ target: { dataset: { sentence: 's1' } }, isIntersecting: true }]);
  await afterScroll();
  await settle();
  assert.equal(flaky.requests.length, 3);
  assert.deepEqual(flaky.view.reading.sentences.map(sentence => sentence.status), ['error', 'pending'], 'only the sentence on screen was tried');
  assert.equal(flaky.view.reading.sentences[0].error, 'Keine Verbindung zum Server.');
});

test('prepare errors become a German message; too many words are refused before sending', async () => {
  let calls = 0;
  const view = reader(async () => {
    calls += 1;
    return { ok: false, json: async () => ({ detail: 'Bitte höchstens 15.000 Wörter.' }) };
  });
  const statuses = [];
  view.setStatus = (kind, text) => statuses.push([kind, text]);
  await view.analyzeText('Ganz neuer Text.');
  assert.deepEqual(statuses.at(-1), ['error', 'Bitte höchstens 15.000 Wörter.']);
  assert.equal(view.reading, null);
  await view.analyzeText(Array(15_001).fill('Wort').join(' '));
  assert.match(statuses.at(-1)[1], /höchstens 15\.000 Wörter auf einmal \(dein Text: 15\.001\)/);
  assert.equal(calls, 1);
});

test('a sample text is shown without a server call', async () => {
  const view = reader(async () => { throw new Error('no network expected'); });
  await view.analyzeText(` ${SAMPLE_PARAGRAPHS[1].text.replace(/\s+/g, '  ')} `);
  assert.equal(view.reading.sentences.length, 3);
  assert.equal(view.reading.sentences[0].structure, 'Hauptsatz + Relativsatz');
});

test('the KI-Tutor sends the sentence and the marked words and escapes the answer', async () => {
  const requests = [];
  const box = { hidden: true, innerHTML: '' };
  const view = reader(async (url, options) => {
    requests.push([url, JSON.parse(options.body)]);
    return { ok: true, json: async () => ({ points: ['<b>last</b> summer', 'Akkusativ'], error: null }) };
  });
  view.root.querySelector = selector => (selector === '#sm-tutor' ? box : null);
  view.reading = buildReading(umzug());
  view.selection = [0, 1];
  await view.askTutor();
  assert.deepEqual(requests, [['/api/mira/satzmaschine/explain', {
    sentence: 'Letzten Sommer ist meine Schwester mit ihrem Freund nach Berlin gezogen.', selection: 'Letzten Sommer',
  }]]);
  assert.equal(box.hidden, false);
  assert.match(box.innerHTML, /<li>&lt;b&gt;last&lt;\/b&gt; summer<\/li>/);

  const offline = reader(async () => ({ ok: true, json: async () => ({ points: [], error: 'Schlüssel fehlt' }) }));
  offline.root.querySelector = selector => (selector === '#sm-tutor' ? box : null);
  offline.reading = buildReading(umzug());
  offline.activeSentenceId = 's2';
  await offline.askTutor();
  assert.match(box.innerHTML, /role="alert">Schlüssel fehlt</);
});

test('a text with up to 2,000 new words is analysed completely without scrolling', async () => {
  const prepared = { text: '', words: 9, sentences: [
    { id: 's1', paragraph: 1, text: 'Es regnet.', cached: false, error: null },
    { id: 's2', paragraph: 1, text: 'Es regnet sehr.', cached: false, error: null },
    { id: 's3', paragraph: 2, text: 'Es regnet heute.', cached: false, error: null },
  ] };
  const { view, requests } = loaderView([prepared, { sentences: ['Es regnet.', 'Es regnet sehr.', 'Es regnet heute.'].map(ready), key_missing: false }], { autoAnalyseWords: AUTO_ANALYSE_WORDS });
  await view.analyzeText('Es regnet. Es regnet sehr.\n\nEs regnet heute.');
  await settle();
  assert.equal(view.loadAll, true);
  assert.equal(requests.length, 2, 'prepare + one analyse request, nothing seen on screen');
  assert.deepEqual(requests[1][1].sentences, ['Es regnet.', 'Es regnet sehr.', 'Es regnet heute.']);
  assert.deepEqual(progressOf(view.reading), { ready: 3, error: 0, pending: 0, total: 3 });
});

test('only new words count towards the 2,000: cached and repeated sentences are free', () => {
  const words = Array.from({ length: 10 }, (_, index) => `Wort${index}`).join(' ');
  const sentences = [
    { id: 's1', paragraph: 1, text: `${words}.`, cached: false },
    { id: 's2', paragraph: 1, text: `${words}.`, cached: false },
    { id: 's3', paragraph: 1, text: 'Es regnet heute.', cached: true },
    { id: 's4', paragraph: 1, text: 'Ich gehe nach Hause.', cached: false },
  ];
  assert.equal(newWordCount(buildReading({ sentences })), 14);
  const long = Array.from({ length: 201 }, (_, index) => ({ id: `s${index + 1}`, paragraph: 1, text: `${words} ${index}.`, cached: false }));
  const view = reader(() => new Promise(() => {})); // requests never answer here
  view.reading = buildReading({ sentences: long });
  view.startLoading();
  assert.equal(view.loadAll, false, '2,211 new words: only what is read gets analysed');
  view.reading = buildReading({ sentences: long.slice(0, 180) });
  view.startLoading();
  assert.equal(view.loadAll, true, '1,980 new words: the whole text');
});

test('failed sentences can be sent again; too long ones stay failed', async () => {
  const prepared = { text: '', words: 5, sentences: [
    { id: 's1', paragraph: 1, text: 'Es regnet.', cached: false, error: null },
    { id: 's2', paragraph: 1, text: 'Es regnet sehr.', cached: false, error: null },
    { id: 's3', paragraph: 1, text: `${'x'.repeat(1001)}.`, cached: false, error: 'Dieser Satz ist zu lang.' },
  ] };
  const { view, requests } = loaderView([
    prepared,
    { sentences: [ready('Es regnet.'), { text: 'Es regnet sehr.', error: 'Modell antwortet nicht.', chunks: [] }], key_missing: false },
    { sentences: [ready('Es regnet sehr.')], key_missing: false },
  ], { autoAnalyseWords: AUTO_ANALYSE_WORDS });
  await view.analyzeText('Es regnet. Es regnet sehr.');
  await settle();
  assert.deepEqual(view.failedSentences().map(sentence => sentence.id), ['s2']);
  view.retryFailed();
  await settle();
  assert.deepEqual(requests[2][1].sentences, ['Es regnet sehr.']);
  assert.deepEqual(view.reading.sentences.map(sentence => sentence.status), ['ready', 'ready', 'error']);
  assert.deepEqual(view.failedSentences(), []);
});
