import test from 'node:test';
import assert from 'node:assert/strict';

const {
  brickAt, choicesAt, compose, fits, isComplete, isOriginal, kindLabel, listSignature, looseBricks, originalChoice,
  scattered, swappable
} = await import('../frontend/js/bausteine/sentence-model.js');
const { MiraBausteine } = await import('../frontend/js/bausteine.js');
const { GENERATE_COUNT } = await import('../frontend/js/bausteine/sentences.js');

const brick = (text, extra = {}) => ({ text, tail: '', family: 'angabe', fills: null, needs: [], order: null, options: [], ...extra });
const options = (...texts) => texts.map(text => ({ text, gloss: `meaning of ${text}` }));

// Heute beschwere ich mich über den Lärm.
const plates = {
  gloss: 'Today I complain about the noise.', checked: true,
  bricks: [
    brick('Heute', { options: options('jetzt', 'morgen') }),
    brick('beschwere', { family: 'verb' }),
    brick('ich', { family: 'nomen', fills: 'N' }),
    brick('mich', { family: 'verb' }),
    brick('über', { family: 'verb', needs: ['A'] }),
    brick('den Lärm', { family: 'nomen', fills: 'A', tail: '.', options: options('den Gestank') })
  ],
  clauses: [{ kind: 'main', leads: false, fields: { p0: [], vf: [0], lk: [1], mf: [2, 3, 4, 5], rk: [], nf: [] } }]
};

test('a place offers its own word and the proofread swaps; fixed bricks offer nothing', () => {
  assert.deepEqual(swappable(plates), [0, 5]);
  assert.deepEqual(choicesAt(plates, 5).map(choice => choice.text), ['den Lärm', 'den Gestank']);
  assert.deepEqual(choicesAt(plates, 2), []);
});

test('only a brick made for a place goes into it', () => {
  assert.equal(fits(plates, 5, 'den Gestank'), true);
  assert.equal(fits(plates, 5, 'jetzt'), false);
  assert.equal(fits(plates, 2, 'den Gestank'), false);
});

test('the sentence reads as it stands, capitalised at its start and with its punctuation', () => {
  assert.equal(compose(plates), 'Heute beschwere ich mich über den Lärm.');
  assert.equal(compose(plates, { 0: 'jetzt', 5: 'den Gestank' }), 'Jetzt beschwere ich mich über den Gestank.');
  assert.equal(compose(plates, scattered(plates)), '… beschwere ich mich über ….');
  assert.equal(brickAt(plates, 0, 'morgen').text, 'Morgen');
  assert.equal(brickAt(plates, 5).fills, 'A');
});

test('scattering makes every swappable brick loose; a placed brick is not loose', () => {
  assert.equal(looseBricks(plates, scattered(plates)).length, 5);
  const loose = looseBricks(plates, originalChoice(plates));
  assert.deepEqual(loose.map(item => item.text).sort(), ['den Gestank', 'jetzt', 'morgen']);
  assert.equal(isComplete(originalChoice(plates)), true);
  assert.equal(isComplete(scattered(plates)), false);
  assert.equal(isOriginal(plates, originalChoice(plates)), true);
});

test('loose bricks keep their order and tilt when redrawn', () => {
  const first = looseBricks(plates, scattered(plates));
  const again = looseBricks(plates, scattered(plates));
  assert.deepEqual(first, again);
  assert.ok(first.every(item => item.tilt >= -6 && item.tilt <= 6 && item.drop >= 0 && item.drop <= 14));
});

test('a verb-first clause is a question only with a question mark', () => {
  const clause = { kind: 'question', fields: { lk: [0], mf: [1] } };
  const sentence = tail => ({ bricks: [brick('Komm'), brick('bitte', { tail })] });
  assert.match(kindLabel(sentence('?'), clause), /Ja\/Nein-Frage/);
  const followed = { bricks: [brick('Meinst'), brick('du', { tail: ',' }), brick('dass'), brick('ja', { tail: '?' })] };
  assert.match(kindLabel(followed, clause), /Ja\/Nein-Frage/);
  assert.equal(kindLabel(sentence('!'), clause), 'Verb auf Position 1');
  assert.match(kindLabel(plates, { kind: 'main', leads: true, fields: {} }), /Nebensatz davor/);
});

/* ---------- The swapping game ---------- */

function game() {
  const view = new MiraBausteine(null, null);
  view.render = () => {};
  view.lines.lists = { tafel: { sentences: [{ id: 7, plates }], pending: 0, earlier: 0 } };
  view.openSwap(7);
  return view;
}

test('placing a brick swaps it; a brick that does not fit stays out', () => {
  const view = game();
  view.putBrick(5, 'jetzt');
  assert.equal(view.swapping.chosen[5], 'den Lärm');
  assert.match(view.swapping.feedback, /does not fit/);
  view.putBrick(5, 'den Gestank');
  assert.equal(view.swapping.chosen[5], 'den Gestank');
  assert.match(view.swapping.feedback, /meaning of den Gestank/);
});

test('picking a brick and then its place builds a scattered sentence', () => {
  const view = game();
  view.resetSwap(scattered(plates), null);
  for (const text of ['morgen', 'den Lärm']) {
    const loose = looseBricks(plates, view.swapping.chosen).find(item => item.text === text);
    view.pickLoose(loose);
    view.tapPlace(loose.index);
  }
  assert.equal(view.swapping.feedback, 'Sentence complete.');
  assert.equal(compose(plates, view.swapping.chosen), 'Morgen beschwere ich mich über den Lärm.');
});

test('dragging a placed brick onto the pile empties its place', () => {
  const view = game();
  view.dragOut(0, { dataset: { drop: '5' } });
  assert.equal(view.swapping.chosen[0], 'Heute');
  view.dragOut(0, { dataset: { drop: 'pile' } });
  assert.equal(view.swapping.chosen[0], null);
  view.dropLoose({ text: 'jetzt' }, null);
  assert.equal(view.swapping.chosen[0], null);
  view.dropLoose({ text: 'jetzt' }, { dataset: { drop: '0' } });
  assert.equal(view.swapping.chosen[0], 'jetzt');
});

/* ---------- Collecting and generating ---------- */

const json = body => ({ ok: true, json: async () => body });

function sentenceView(handler) {
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push(`${options.method || 'GET'} ${url}`);
    return handler(url, options);
  };
  const view = new MiraBausteine(null, null);
  view.paintSentences = () => {};
  view.data = { sets: [{ id: 'b2-meinung', title: 'Meinung', chunks: [] }] };
  return { view, calls };
}

test('waiting corrections are collected once at a time and not after a failure', async () => {
  let answer = { ok: false, status: 503, json: async () => ({ detail: 'The model cannot be reached.' }) };
  const { view, calls } = sentenceView(url => (url.includes('collect')
    ? answer : json({ sentences: [], pending: 2, earlier: 0 })));
  await view.refreshSentences('tafel');
  assert.equal(view.lines.notes.collect, 'The model cannot be reached.');
  await view.refreshSentences('tafel');
  assert.equal(calls.filter(call => call.startsWith('POST')).length, 1, 'paused after the failure');
  view.lines.pausedUntil = 0;
  answer = json({ sentences: [{ id: 1, said_at: 'now', plates }], pending: 0, earlier: 0 });
  await view.collectCorrections();
  assert.equal(view.lines.lists.tafel.sentences.length, 1);
  assert.ok(view.lines.fresh.has(1), 'the arriving sentence snaps in');
  assert.equal(view.lines.notes.collect, undefined);
});

test('generating asks in parts until ten sentences arrived', async () => {
  const asked = [];
  const { view } = sentenceView((url, options) => {
    if (!url.endsWith('/write')) return json({ sentences: [], pending: 0, earlier: 0 });
    const { count } = JSON.parse(options.body);
    asked.push(count);
    const usable = asked.length === 1 ? count - 2 : count; // two unusable ones the first time
    return json(Array.from({ length: usable }, (_, i) => ({ id: asked.length * 10 + i })));
  });
  await view.generateSentences();
  assert.deepEqual(asked, [5, 5, 2]);
  assert.equal(view.lines.written, GENERATE_COUNT);
  assert.equal(view.lines.writing, false);
});

test('a request without a usable sentence does not stop the others, and a shortfall is named', async () => {
  let requests = 0;
  const { view } = sentenceView(url => {
    if (!url.endsWith('/write')) return json({ sentences: [], pending: 0, earlier: 0 });
    requests += 1;
    return json(requests === 2 ? [{ id: 1 }, { id: 2 }] : []);
  });
  await view.generateSentences();
  assert.equal(requests, 4);
  assert.match(view.lines.notes.write, /^2 of 10/);
});

test('only a changed list is repainted', () => {
  const list = { sentences: [{ id: 1, said_at: 'a', plates: null }], pending: 0, earlier: 0 };
  assert.equal(listSignature(list), listSignature(structuredClone(list)));
  assert.notEqual(listSignature(list), listSignature({ ...list, pending: 1 }));
});
