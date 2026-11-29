import test from 'node:test';
import assert from 'node:assert/strict';

const {
  buildPieces, caseOptions, cardChunk, checkBuild, checkRecall, completion, dueText, exerciseFor, maskText,
  modelFields, plateFields, planRound
} = await import('../frontend/js/bausteine/model.js');
const { MiraBausteine } = await import('../frontend/js/bausteine.js');
const { MiraLiveConversation } = await import('../frontend/js/live-conversation.js');
const { nounPhrase } = await import('../frontend/js/bausteine/voice.js');

const chunk = (id, state = {}, extra = {}) => ({
  id, text: id, family: 'verb', needs: [], gloss: id, example: `[[${id}]]`, partner: null, clause: null,
  state: { mastery: 'new', reviews: 0, due: null, is_due: false, spoken: 0, ...state }, ...extra
});
const brick = (text, family = 'nomen', extra = {}) => ({ text, family, ...extra });

// Morgen nehmen wir an der Diskussion teil.
const sentence = {
  id: 's', chunk_id: 'teilnehmen-an', kind: 'main', opens: 1,
  left: brick('nehmen', 'verb'), right: brick('teil', 'verb'),
  middle: [
    { bricks: [brick('wir')], can_open: true },
    { bricks: [brick('morgen', 'angabe')], can_open: true },
    { bricks: [brick('an', 'verb', { needs: ['D'] }), brick('der Diskussion', 'nomen', { fills: 'D' })], can_open: true }
  ]
};
const plate = (vf, mf, extra = {}) => ({ vf, lk: ['left'], mf, rk: ['right'], nf: [], ...extra });
const PAIR = ['m2-0', 'm2-1'];

test('the model plate puts one constituent in the Vorfeld and the verb in the bracket', () => {
  assert.deepEqual(modelFields(sentence), plate(['m1-0'], ['m0-0', ...PAIR]));
  assert.equal(checkBuild(sentence, modelFields(sentence)).verdict, 'correct');
  assert.equal(buildPieces(sentence).length, 6);
});

test('German allows other openers: any one constituent may take the Vorfeld', () => {
  assert.equal(checkBuild(sentence, plate(['m0-0'], ['m1-0', ...PAIR])).verdict, 'correct', 'Wir … morgen');
  assert.equal(checkBuild(sentence, plate(PAIR, ['m0-0', 'm1-0'])).verdict, 'correct', 'An der Diskussion …');
});

test('an unusual Mittelfeld order is compared, not called wrong', () => {
  const result = checkBuild(sentence, plate(['m1-0'], [...PAIR, 'm0-0']));
  assert.equal(result.verdict, 'order');
});

test('broken word-order rules are named and the brick marked', () => {
  const two = checkBuild(sentence, plate(['m1-0', 'm0-0'], PAIR));
  assert.deepEqual([two.verdict, two.keys], ['wrong', ['m1-0', 'm0-0']]);
  assert.match(two.issue, /exactly one brick/);
  const split = checkBuild(sentence, plate(['m1-0'], ['m2-0', 'm0-0', 'm2-1']));
  assert.match(split.issue, /stay together/);
  const verb = checkBuild(sentence, { vf: ['m1-0'], lk: ['right'], mf: ['m0-0', ...PAIR], rk: ['left'], nf: [] });
  assert.match(verb.issue, /finite verb/);
  assert.equal(checkBuild(sentence, plate(['m1-0'], ['m0-0'])).verdict, 'incomplete');
});

test('questions keep the Vorfeld empty and reflexives stay in the Mittelfeld', () => {
  const question = { ...sentence, kind: 'question', opens: null };
  assert.equal(checkBuild(question, plate([], ['m0-0', 'm1-0', ...PAIR])).verdict, 'correct');
  assert.match(checkBuild(question, plate(['m0-0'], ['m1-0', ...PAIR])).issue, /stays empty/);
  const reflexive = { ...sentence, middle: [sentence.middle[0], { bricks: [brick('uns', 'verb')], can_open: false }, sentence.middle[2]], opens: 0 };
  assert.match(checkBuild(reflexive, plate(['m1-0'], ['m0-0', ...PAIR])).issue, /stays in the Mittelfeld/);
});

test('the brick that opens a sentence is capitalised, a Nebensatz konnektor is not', () => {
  assert.equal(plateFields(sentence, modelFields(sentence)).vf[0].text, 'Morgen');
  const question = { ...sentence, kind: 'question', opens: null };
  assert.equal(plateFields(question, modelFields(question)).lk[0].text, 'Nehmen');
  const sub = { ...sentence, kind: 'sub', opens: null, left: brick('obwohl', 'konnektor') };
  assert.equal(plateFields(sub, modelFields(sub)).lk[0].text, 'obwohl');
});

test('one noun form fits the notch; the others carry the tab of a case they can be', () => {
  const plan = chunk('teilnehmen-an', {}, { needs: ['D'], partner: { N: 'der Plan', A: 'den Plan', D: 'dem Plan', G: 'des Plans' } });
  const options = caseOptions(plan, () => 0);
  assert.equal(options.length, 4);
  assert.deepEqual(options.filter(option => option.fits).map(option => [option.text, option.fills]), [['dem Plan', 'D']]);
  assert.equal(options.find(option => option.text === 'den Plan').fills, 'A');
  const feminine = { ...plan, partner: { N: 'die Stadt', A: 'die Stadt', D: 'der Stadt', G: 'der Stadt' } };
  assert.deepEqual(caseOptions(feminine, () => 0).map(option => `${option.text}/${option.fills}`).sort(), ['der Stadt/D', 'die Stadt/A']);
});

test('a round takes due bricks first, then new ones; otherwise it is free practice', () => {
  const set = { sentences: [], chunks: [
    chunk('new'),
    chunk('later', { reviews: 1, mastery: 'learning', due: '2026-12-09' }),
    chunk('due', { reviews: 2, mastery: 'learning', due: '2026-11-29', is_due: true })
  ] };
  const plan = planRound(set);
  assert.deepEqual([plan.free, plan.items.map(item => [item.id, item.meet])], [false, [['due', false], ['new', true]]]);
  const idle = planRound({ sentences: [], chunks: [set.chunks[1]] });
  assert.deepEqual([idle.free, idle.items.length], [true, 1]);
});

test('a brick moves through its exercises review by review', () => {
  const target = chunk('teilnehmen-an', {}, { needs: ['D'], partner: { N: 'a', A: 'b', D: 'c', G: 'd' } });
  const types = [0, 1, 2, 3].map(reviews => exerciseFor({ ...target, state: { reviews } }, [sentence]).type);
  assert.deepEqual(types, ['case', 'build', 'recall', 'case']);
  assert.equal(exerciseFor(chunk('plain'), []).type, 'recall');
});

test('typing a chunk: capitals of nouns count, the ellipsis does not', () => {
  assert.equal(checkRecall('sich Sorgen machen um', { text: 'sich Sorgen machen um' }).verdict, 'correct');
  assert.equal(checkRecall('sich sorgen machen um', { text: 'sich Sorgen machen um' }).verdict, 'close');
  assert.equal(checkRecall('Es kommt darauf an, ob', { text: 'Es kommt darauf an, ob …' }).verdict, 'correct');
  assert.equal(checkRecall('Sorgen machen um', { text: 'sich Sorgen machen um' }).verdict, 'wrong');
  assert.equal(maskText('Es kommt an, ob …'), '__ _____ __, __ …');
  assert.equal(maskText('warten auf', true), 'w_____ a__');
});

test('a frame is completed with its clause; a two-part connector by its first part', () => {
  assert.equal(completion({ text: 'Ich bin der Meinung, dass …' }, 'Sport wichtig ist'), 'Ich bin der Meinung, dass Sport wichtig ist');
  assert.equal(completion({ text: 'einerseits … andererseits' }, 'spart man Zeit'), 'einerseits spart man Zeit');
});

test('card props use short English due dates', () => {
  assert.deepEqual(['2026-11-29', '2026-11-30', '2026-12-08', null].map(due => dueText(due, '2026-11-29')),
    ['today', 'tomorrow', 'in 9 days', null]);
  const card = cardChunk(chunk('x', { due: '2026-11-30', spoken: 2 }), { title: 'Set' }, 'B1', '2026-11-29');
  assert.deepEqual([card.due, card.spoken, card.setName, card.level], ['tomorrow', 2, 'Set', 'B1']);
});

/* ---------- The brick call ---------- */

const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    value: id === 'live-provider' ? 'openrouter' : 'balanced',
    style: { setProperty() {} }, dataset: {}, textContent: '',
    addEventListener() {}, setAttribute() {}
  });
  return elements.get(id);
}

test('a brick call uses a server-transcribed connection, sends its goals and reports its end', async () => {
  globalThis.document = { getElementById: element, body: { classList: { add() {}, remove() {} } } };
  globalThis.window = { isSecureContext: true, addEventListener() {} };
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ configured: true }) });
  const previousNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  Object.defineProperty(globalThis, 'navigator', { value: { mediaDevices: { getUserMedia() {} } }, configurable: true });
  // Stop at the first audio step: what matters is decided before it.
  globalThis.AudioContext = class { constructor() { throw new Error('no audio in tests'); } };
  const events = [];
  const app = {
    voice: { setState() {} }, speech: { stopListening() {}, stopSpeaking() {} },
    activeTopicId: () => 'flat_hunting',
    bausteine: { liveStatus: state => events.push(state), liveStopped: () => events.push('stopped'), handleLiveEvent: event => events.push(event) }
  };
  try {
    const live = new MiraLiveConversation(app);
    let chosen;
    live.fail = () => { chosen = { transport: live.transport, goals: live.brickGoals }; };
    await live.start({ brickGoals: ['weil'] });
    assert.deepEqual(chosen, { transport: 'pipecat', goals: ['weil'] });
    live.handleOpenRouterEvent({ type: 'brick_hit', chunk_id: 'weil', turn_id: 99 });
    live.stop();
    assert.equal(live.brickGoals, null);
    assert.deepEqual(events, ['connecting', { type: 'brick_hit', chunk_id: 'weil', turn_id: 99 }, 'idle', 'stopped']);
  } finally {
    Object.defineProperty(globalThis, 'navigator', previousNavigator);
  }
});

test('slots follow the call: said first, wrong tab, or said by Mira first', () => {
  const tab = new MiraBausteine({}, {});
  tab.call = { ended: false, slots: ['a', 'b'].map(id => ({ id, hits: 0, misfit: null, prompted: false, landed: false })) };
  tab.handleLiveEvent({ type: 'brick_misfit', chunk_id: 'a', produced: 'D', phrase: 'auf dem Bus' });
  assert.deepEqual(tab.call.slots[0].misfit, { produced: 'D', phrase: 'auf dem Bus' });
  tab.handleLiveEvent({ type: 'brick_hit', chunk_id: 'a' });
  assert.deepEqual([tab.call.slots[0].hits, tab.call.slots[0].misfit], [1, null]);
  tab.handleLiveEvent({ type: 'brick_prompted', chunk_id: 'b' });
  assert.equal(tab.call.slots[1].prompted, true);
  tab.handleLiveEvent({ type: 'brick_hit', chunk_id: 'unknown' });
  tab.liveStatus('listening');
  assert.match(tab.call.status, /listening/);
});

test('a misfit shows the noun the learner said, keeping a fused preposition', () => {
  assert.equal(nounPhrase('mit den Chef', { text: 'sich treffen mit' }), 'den Chef');
  assert.equal(nounPhrase('ins Kurs', { text: 'teilnehmen an' }), 'ins Kurs');
});

test('after the call ends the summary waits for the last save; a lost call keeps its error', () => {
  const tab = new MiraBausteine({}, {});
  tab.call = { ended: false, slots: [] };
  tab.liveStopped();
  clearTimeout(tab.summaryTimer);
  assert.deepEqual([tab.call.ended, tab.call.status], [true, 'Call ended.']);
  tab.liveStatus('listening');
  assert.equal(tab.call.status, 'Call ended.');
  tab.liveStatus('error');
  assert.match(tab.call.status, /interrupted/);
});
