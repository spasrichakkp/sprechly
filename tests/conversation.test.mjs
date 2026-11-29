import assert from 'node:assert/strict';
import test from 'node:test';

const elements = new Map();
function node(extra = {}) {
  const children = [];
  const listeners = {};
  const attributes = {};
  return {
    children, listeners, attributes, dataset: {}, className: '', textContent: '', hidden: false,
    style: { setProperty() {} },
    addEventListener(type, handler) { listeners[type] = handler; },
    setAttribute(name, value) { attributes[name] = value; },
    appendChild(child) { children.push(child); },
    replaceChildren(...next) { children.splice(0, children.length, ...next); },
    querySelectorAll() { return children.filter(child => child.className === 'msg-better'); },
    ...extra
  };
}
const element = id => {
  if (!elements.has(id)) elements.set(id, node({ value: 'balanced' }));
  return elements.get(id);
};
globalThis.document = {
  getElementById: element,
  createElement: () => node(),
  querySelector: () => null,
  body: { classList: { add() {}, remove() {} } }
};
globalThis.window = { isSecureContext: true, addEventListener() {} };
globalThis.WebSocket = { OPEN: 1 };
globalThis.fetch = async () => ({ ok: true, json: async () => ({ configured: true }) });

const { betterVersion } = await import('../frontend/js/shared/tafel-corrections.js');
const { liveTafel } = await import('../frontend/js/app/live-tafel.js');
const { scenarios } = await import('../frontend/js/app/scenarios.js');
const { chatMessages } = await import('../frontend/js/app/chat-messages.js');
const { talkHelp, TALK_STARTERS, TALK_PHRASES } = await import('../frontend/js/app/talk-help.js');
const { MiraLiveConversation } = await import('../frontend/js/live-conversation.js');

const fix = (category, explanation) => ({ wrong: 'a', right: 'b', category, explanation });

test('the strip gives one reason: word choice first, the rest only counted', () => {
  const line = betterVersion({
    corrected: 'Das ist unverzichtbar.',
    fixes: [fix('case', 'Dativ nach mit.'), fix('vocabulary', 'Hier passt „unverzichtbar“. Merk dir das.')]
  });
  assert.deepEqual(line, { text: 'Das ist unverzichtbar.', reason: 'Hier passt „unverzichtbar“.', more: 1 });
});

test('a reason is cut after its first sentence, not at an abbreviation', () => {
  const tip = reason => betterVersion({ kind: 'rewrite', corrected: 'x', fixes: [], tip: reason }).reason;
  assert.equal(tip('Nach „mit“ steht der Dativ. Das Verb passt nicht.'), 'Nach „mit“ steht der Dativ.');
  assert.equal(tip('Nimm z. B. „unverzichtbar“ statt „obligatorisch“.'), 'Nimm z. B. „unverzichtbar“ statt „obligatorisch“.');
  assert.equal(tip('Sag „Ich komme.“ So klingt es natürlich.'), 'Sag „Ich komme.“');
  assert.equal(tip(undefined), '');
});

function stripApp() {
  const toasts = [];
  const app = {
    ...liveTafel,
    tafelCorrections: new Map(),
    unseenTafelIds: new Set(),
    isCurrentTafelVisible: () => false,
    renderLiveTafelButton() {},
    scrollToBottom() {},
    addTafelMark: () => { throw new Error('a spoken sentence gets the strip, not the dot'); },
    showTafelToast: corrections => toasts.push(corrections[0].id)
  };
  return { app, toasts };
}

test('a spoken correction is one strip under the sentence, without a second notice', () => {
  const { app, toasts } = stripApp();
  const row = node();
  const correction = { id: 'c1', kind: 'rewrite', corrected: 'So sagt man es.', tip: 'Kürzer ist besser.', fixes: [] };
  element('pane-conversation').classList = { contains: () => true };

  app.handleLearnerCorrection(correction, { row, strip: true });
  app.handleLearnerCorrection(correction, { row, strip: true });

  assert.equal(row.children.length, 1);
  const parts = row.children[0].children.map(part => part.textContent ?? part);
  assert.deepEqual(parts.filter(part => typeof part === 'string' && part !== ' '), ['Besser:', 'So sagt man es.', 'Kürzer ist besser.']);
  assert.deepEqual(toasts, []);
});

test('on another tab, or without its sentence, the correction is still announced', () => {
  const { app, toasts } = stripApp();
  element('pane-conversation').classList = { contains: () => false };
  app.handleLearnerCorrection({ id: 'away', kind: 'rewrite', corrected: 'x', fixes: [] }, { row: node(), strip: true });
  element('pane-conversation').classList = { contains: () => true };
  app.handleLearnerCorrection({ id: 'no-row', kind: 'rewrite', corrected: 'x', fixes: [] }, { strip: true });
  assert.deepEqual(toasts, ['away', 'no-row']);
});

test('one topic serves typed and spoken turns: free until a situation is chosen', () => {
  const app = { ...scenarios, scenarios: [{ id: 'beim_arzt', title: 'Beim Arzt' }], currentScenarioId: 'beim_arzt', useScenarioTopic: false };
  assert.equal(app.activeTopicId(), 'free_conversation');
  app.setScenarioTopic(true);
  assert.equal(app.activeTopicId(), 'beim_arzt');
  assert.equal(element('btn-topic-scenario').textContent, 'Beim Arzt');
  assert.equal(element('btn-topic-scenario').attributes['aria-pressed'], 'true');
  assert.equal(element('btn-topic-free').attributes['aria-pressed'], 'false');
});

test('new messages are followed only while the learner is at the end', () => {
  const history = node({ scrollHeight: 1000, scrollTop: 600, clientHeight: 400 });
  const app = { ...chatMessages, chatHistoryEl: history };
  app.bindChatScroll();

  history.scrollTop = 100;
  history.listeners.scroll();
  app.scrollToBottom();
  assert.equal(history.scrollTop, 100);
  assert.equal(element('btn-chat-jump').hidden, false);

  element('btn-chat-jump').listeners.click();
  assert.equal(history.scrollTop, 1000);
  assert.equal(element('btn-chat-jump').hidden, true);
});

test('a starter opens one free conversation with its sentence', () => {
  const started = [];
  const app = {
    ...talkHelp,
    setScenarioTopic: use => started.push(use),
    live: { active: false, connecting: false, start: options => started.push(options.opener) }
  };
  app.startTalking('Lass uns über Reisen sprechen.');
  app.live.active = true;
  app.startTalking('Noch eins.');
  assert.deepEqual(started, [false, 'Lass uns über Reisen sprechen.']);
  for (const level of ['B1', 'B2']) assert.ok(TALK_STARTERS[level].length && TALK_PHRASES[level].length);
});

test('the opening sentence is sent once, when the call is ready, not after a reconnect', () => {
  const live = new MiraLiveConversation({ voice: { setState() {}, setLiveAudioLevel() {} }, speech: {} });
  const sent = [];
  live.transport = 'pipecat';
  live.sendText = text => sent.push(text);
  live.opener = 'Lass uns über Reisen sprechen.';
  live.ready({});
  live.ready({});
  assert.deepEqual(sent, ['Lass uns über Reisen sprechen.']);
  live.stop();
  assert.equal(live.opener, null);
});
