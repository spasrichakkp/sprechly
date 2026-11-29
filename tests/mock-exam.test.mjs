import test from 'node:test';
import assert from 'node:assert/strict';
import { DRAFT_KEY, MiraMockExam } from '../frontend/js/mock-exam.js';
import {
  answeredCount, countWords, examMinutes, formatClock, formatPoints, newPaperId, scoresBySkill, splitGaps, writingBonuses,
} from '../frontend/js/mock-exam/model.js';
import { teile } from '../frontend/js/mock-exam/teile.js';
import { layout } from '../frontend/js/mock-exam/layout.js';
import { attachmentName } from '../frontend/js/mock-exam/downloads.js';
import { ACCOUNT_SCOPED_KEYS } from '../frontend/js/shared/account.js';
import { SPEAKER_KEY, chooseSpeaker, listSpeakers } from '../frontend/js/shared/audio-output.js';

// A root without a page: views that need the DOM do nothing, state logic still runs.
const fakeRoot = () => ({
  innerHTML: '', querySelector: () => null, querySelectorAll: () => [], contains: () => true, addEventListener() {},
});

function memoryStorage() {
  const data = new Map();
  return {
    getItem: key => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: key => data.delete(key),
  };
}

const section = (key, extra = {}) => ({
  section: key, title: key, skill: key.split('_')[0], focus: '', instruction: '', status: 'ready',
  first_item: 1, item_count: 5, max_score: 25, plays: 0, revision: 0, answers: {}, content: null,
  score: null, results: null, writing: null, ...extra,
});

const LESEN_1 = {
  headlines: 'abcdefghij'.split('').map(letter => ({ letter, text: `Überschrift ${letter}` })),
  texts: [1, 2, 3, 4, 5].map(number => ({ number, text: `Text <b>${number}</b>` })),
};

function paper(mode, sections, extra = {}) {
  return {
    id: 'mx-1', level: 'B1', mode, status: 'open', started_at: null, submitted_at: null, revealed: mode === 'practice',
    total_score: null, max_score: mode === 'full' ? 225 : 25, pass_score: mode === 'full' ? 135 : 15, passed: null,
    writing_assessed: null, sections,
    blocks: mode === 'full' ? [
      { id: 'lesen_sprachbausteine', title: 'Leseverstehen und Sprachbausteine', minutes: 90, sections: ['lesen_1', 'lesen_2'] },
      { id: 'hoeren', title: 'Hörverstehen', minutes: 30, sections: ['hoeren_1'] },
    ] : [],
    ...extra,
  };
}

/* A server: answers by path, records every call as [method, path, body]. */
function server(routes) {
  const calls = [];
  const fetchImpl = async (url, options = {}) => {
    const path = url.replace('/api/mira/mock-exam', '');
    const method = options.method || 'GET';
    const body = options.body ? JSON.parse(options.body) : undefined;
    calls.push([method, path, body]);
    const route = routes[`${method} ${path.split('?')[0]}`];
    const [status, reply] = typeof route === 'function' ? route(body) : route || [404, { detail: 'nicht gefunden' }];
    return { ok: status < 400, status, json: async () => reply, blob: async () => ({}) };
  };
  return { calls, fetchImpl };
}

function exam(fetchImpl, { storage = memoryStorage(), win = {} } = {}) {
  const timers = new Map();
  let nextTimer = 0;
  const controller = new MiraMockExam(fakeRoot(), {
    fetchImpl,
    storage,
    win: {
      setTimeout: fn => { nextTimer += 1; timers.set(nextTimer, fn); return nextTimer; },
      clearTimeout: id => timers.delete(id),
      setInterval: () => 1,
      clearInterval() {},
      confirm: () => true,
      URL: { createObjectURL: () => 'blob:clip', revokeObjectURL() {} },
      ...win,
    },
  });
  controller.flushTimers = async () => {
    for (const [id, fn] of [...timers]) {
      timers.delete(id);
      await fn();
    }
  };
  return controller;
}

test('clock, words, gaps and points follow the telc paper', () => {
  assert.equal(formatClock(90 * 60 * 1000), '1:30:00');
  assert.equal(formatClock(61 * 1000 - 1), '01:01');
  assert.equal(formatClock(-5), '00:00');
  assert.equal(countWords('Liebe Anna, wie geht’s? Ich-Erzähler 2026!'), 6);
  assert.deepEqual(splitGaps('Ich [21] dich [22].'), [
    { type: 'text', value: 'Ich ' }, { type: 'gap', number: 21 }, { type: 'text', value: ' dich ' },
    { type: 'gap', number: 22 }, { type: 'text', value: '.' },
  ]);
  assert.equal(formatPoints(37.5), '37,5');
  assert.equal(answeredCount(section('lesen_1'), { 1: 'a', 3: 'c', 9: 'b' }), 2);
  assert.equal(answeredCount(section('schreiben', { item_count: 0 }), { text: 'Hallo' }), 1);
  assert.match(newPaperId(1, () => 0.5), /^mx-[a-z0-9]+-[a-z0-9]+$/);
  const scored = paper('full', [
    section('lesen_1', { score: 20 }), section('lesen_2', { score: 5 }),
    section('sprachbausteine_1', { score: 15, max_score: 15 }),
  ]);
  assert.deepEqual(scoresBySkill(scored).map(s => [s.id, s.score, s.max]), [['lesen', 25, 50], ['sprachbausteine', 15, 15]]);
  assert.equal(examMinutes({ ...scored, sections: [section('lesen_1'), section('hoeren_1')] }), 120);
  assert.equal(examMinutes({ ...scored, sections: [section('lesen_1', { status: 'scored' }), section('hoeren_1')] }), 30);
});

test('the draft key is cleared with the account', () => {
  assert.ok(ACCOUNT_SCOPED_KEYS.includes(DRAFT_KEY));
});

test('model text is escaped; texts and headlines sit side by side with one picker per text', () => {
  const fake = { answers: { lesen_1: { 2: 'c' } }, paneView: {} };
  const html = teile.renderLesen.call(fake, section('lesen_1', { content: LESEN_1 }));
  assert.ok(html.includes('Text &lt;b&gt;1&lt;/b&gt;'));
  assert.ok(!html.includes('<b>1</b>'));
  assert.equal((html.match(/<select class="mx-pick/g) || []).length, 5);
  assert.match(html, /<option value="c" selected>c · Überschrift c<\/option>/); // the choice reads as text
  assert.match(html, /class="mx-pick is-set" data-number="2"/);
  assert.match(html, /mx-pane--material[\s\S]*mx-pane--tasks/); // texts | headlines
  assert.equal((html.match(/data-used="[a-j]"/g) || []).length, 10); // each headline shows where it is used
});

test('used headlines are marked with the texts that use them', () => {
  const marks = {};
  const items = {};
  const element = (store, key, data) => (store[key] = {
    dataset: data, textContent: '', classList: { toggle: (name, on) => { store[key][name] = on; } }, closest: () => null,
  });
  const view = {
    usage: layout.usage,
    current: 'lesen_1',
    answers: { lesen_1: { 1: 'b', 3: 'b', 4: 'd' } },
    root: { querySelectorAll: selector => (selector === '[data-used]'
      ? ['b', 'd', 'e'].map(letter => element(marks, letter, { used: letter }))
      : ['1', '2'].map(number => element(items, number, { item: number }))) },
  };
  layout.refreshUsage.call(view, 'lesen_1');
  assert.equal(marks.b.textContent, '→ 1, 3');
  assert.equal(marks.d.textContent, '→ 4');
  assert.equal(marks.e.textContent, '');
  assert.equal(items['1']['is-answered'], true);
  assert.equal(items['2']['is-answered'], false);
});

test('a practice Teil: create, prepare, autosave with revisions, submit, results', async () => {
  const prepared = section('lesen_1', { content: LESEN_1 });
  const scored = paper('practice', [{ ...prepared, status: 'scored', score: 10, results: [] }], { status: 'scored', total_score: 10, passed: false });
  const { calls, fetchImpl } = server({
    'POST /papers': body => [200, paper('practice', [section(body.sections[0])])],
    'POST /papers/mx-1/sections/lesen_1/prepare': [200, prepared],
    'PUT /papers/mx-1/sections/lesen_1/answers': [200, { revision: 1, saved: true }],
    'POST /papers/mx-1/submit': [200, scored],
  });
  const storage = memoryStorage();
  const view = exam(fetchImpl, { storage });
  view.init();
  await view.startPaper('practice', ['lesen_1']);
  await view.preparation; // a practice paper opens by itself once its Teil is written
  assert.equal(view.view, 'paper');
  assert.equal(view.current, 'lesen_1');
  assert.deepEqual(calls[0].slice(0, 2), ['POST', '/papers']);
  assert.equal(calls[0][2].mode, 'practice');
  assert.deepEqual(calls[1].slice(0, 2), ['POST', '/papers/mx-1/sections/lesen_1/prepare']);
  assert.equal(view.sectionOf('lesen_1').content.texts.length, 5);
  assert.equal(view.isRunning, false); // practice has no clock

  view.chooseAnswer('lesen_1', '1', 'd');
  view.chooseAnswer('lesen_1', '2', 'a');
  await view.flushTimers();
  const saves = calls.filter(([method]) => method === 'PUT');
  assert.equal(saves.length, 1); // the two clicks share one autosave
  assert.deepEqual(saves[0][2], { revision: 1, answers: { 1: 'd', 2: 'a' } });
  assert.deepEqual(JSON.parse(storage.getItem(DRAFT_KEY)).answers.lesen_1, { 1: 'd', 2: 'a' });

  await view.submitCurrent();
  const submit = calls.find(([method, path]) => method === 'POST' && path.endsWith('/submit'));
  assert.deepEqual(submit[2], { sections: ['lesen_1'], answers: { lesen_1: { revision: 2, answers: { 1: 'd', 2: 'a' } } } });
  assert.equal(view.view, 'results');
  assert.match(view.root.innerHTML, /<strong>10<\/strong> von 25 Punkten/);
  assert.equal(storage.getItem(DRAFT_KEY), null);
});

test('practice: every module is a tab; switching adds the Teil, and only answered Teile are handed in', async () => {
  const lesen = section('lesen_1', { content: LESEN_1 });
  const hoeren = section('hoeren_1', { first_item: 41, plays: 1, content: { clips: [], statements: [] } });
  const sb = section('sprachbausteine_1', { first_item: 21, content: { title: 'Brief', text: '', gaps: [] } });
  const asked = [];
  const { calls, fetchImpl } = server({
    'POST /papers': [200, paper('practice', [section('hoeren_1', { first_item: 41 })])],
    'POST /papers/mx-1/sections/hoeren_1/prepare': [200, hoeren],
    'POST /papers/mx-1/sections/sprachbausteine_1/prepare': [200, sb],
    'POST /papers/mx-1/sections/lesen_1/prepare': [200, lesen],
    'POST /papers/mx-1/submit': [200, paper('practice', [{ ...lesen, status: 'scored', score: 5, results: [] }], { status: 'scored', total_score: 5 })],
  });
  const view = exam(fetchImpl, { win: { confirm: text => { asked.push(text); return true; } } });
  const nav = { innerHTML: '', querySelector: () => null };
  view.root.querySelector = selector => (selector === '#mx-teile' ? nav : null);
  view.init();
  await view.startPaper('practice', ['hoeren_1']);
  await view.preparation;

  assert.equal(view.visibleSections().length, 9); // all modules, not just the Teil that was chosen
  for (const name of ['Lesen', 'Sprachbausteine', 'Hören', 'Schreiben']) {
    assert.ok(nav.innerHTML.includes(`<span class="mx-module-name" aria-hidden="true">${name}</span>`), name);
  }
  assert.equal((nav.innerHTML.match(/data-action="teil"/g) || []).length, 9);
  assert.equal((nav.innerHTML.match(/ is-new/g) || []).length, 8);
  assert.equal(calls.filter(([, path]) => path.endsWith('/prepare')).length, 1); // nothing written unasked

  await view.openSection('sprachbausteine_1');
  view.chooseAnswer('hoeren_1', '41', 'r');
  await view.openSection('lesen_1');
  assert.deepEqual(view.paper.sections.map(item => item.section), ['lesen_1', 'sprachbausteine_1', 'hoeren_1']);
  view.chooseAnswer('lesen_1', '1', 'd');
  await view.openSection('hoeren_1'); // back again: stored, answers kept, no second call
  assert.deepEqual(view.answers.hoeren_1, { 41: 'r' });
  assert.equal(calls.filter(([, path]) => path.endsWith('/prepare')).length, 3);
  assert.match(nav.innerHTML, /Lesen 1, 1 von 5 beantwortet/);

  await view.submitCurrent();
  const submit = calls.find(([, path]) => path.endsWith('/submit'));
  assert.deepEqual(submit[2].sections, ['lesen_1', 'hoeren_1']); // the Teil only looked at is left out
  assert.match(asked.at(-1), /^Ausgewertet wird: Lesen 1, Hören 1\. /);
  assert.equal(view.view, 'results');
});

test('a Teil that cannot be written in practice offers a retry and leaves the others usable', async () => {
  const lesen = section('lesen_1', { content: LESEN_1 });
  const { fetchImpl } = server({
    'POST /papers/mx-1/sections/lesen_2/prepare': [503, { detail: 'Nicht zuverlässig.' }],
  });
  const view = exam(fetchImpl);
  const body = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [], insertAdjacentHTML() {} };
  view.root.querySelector = selector => (selector === '#mx-body' ? body : null);
  view.paper = paper('practice', [lesen]);
  view.view = 'paper';
  view.current = 'lesen_1';
  await view.openSection('lesen_2');
  assert.match(body.innerHTML, /Nicht zuverlässig\.[\s\S]*data-action="retry"/);
  assert.deepEqual(view.paper.sections.map(item => item.section), ['lesen_1']);
  await view.openSection('lesen_1');
  assert.match(body.innerHTML, /mx-teil-sheet--lesen/);
});

test('a B2 result shows the own aspect, the Leitpunkte rule and an off-topic notice', () => {
  const rated = (extra) => section('schreiben', {
    skill: 'schreiben', status: 'scored', score: 27, max_score: 45,
    content: {
      min_words: 150, form: 'email', leitpunkte_rule: 'Bearbeiten Sie drei der Punkte oder zwei Punkte und einen eigenen Aspekt',
      tasks: [{ letter: 'A', title: 'Anfrage', leitpunkte: ['a', 'b', 'c', 'd'] }],
    },
    writing: {
      assessed: true, score: 27, max_score: 45, message: '', summary: '', improved_version: '', word_count: 160,
      criteria: [{ criterion: 'leitpunkte', title: 'I. Aufgabenbewältigung', grade: 'A', comment: '' }],
      leitpunkte_covered: [true, true, false, false], corrections: [], ...extra,
    },
  });
  const view = exam(async () => ({ ok: true, status: 200, json: async () => ({}) }));
  view.paper = paper('practice', [rated({ own_aspect: true })], { level: 'B2', status: 'scored', total_score: 27 });
  view.renderResults();
  assert.match(view.root.innerHTML, /Eigener Aspekt/);
  assert.match(view.root.innerHTML, /Bearbeiten Sie drei der Punkte/);
  assert.doesNotMatch(view.root.innerHTML, /Thema verfehlt/);
  view.paper = paper('practice', [rated({ off_topic: true })], { level: 'B2', status: 'scored', total_score: 0 });
  view.renderResults();
  assert.match(view.root.innerHTML, /Thema verfehlt/);
  assert.doesNotMatch(view.root.innerHTML, /Eigener Aspekt/);
});

test('the Schreiben task names the level\'s Leitpunkte rule and text frame', () => {
  const view = exam(async () => ({ ok: true, status: 200, json: async () => ({}) }));
  const task = { letter: 'A', title: 'Anfrage', situation: 'Anzeige', task: 'Schreiben Sie.', formality: 'halbformell', leitpunkte: ['a', 'b', 'c', 'd'] };
  const b2 = view.renderSchreiben(section('schreiben', { skill: 'schreiben', content: {
    min_words: 150, form: 'email', leitpunkte_rule: 'Bearbeiten Sie drei der Punkte', tasks: [task, { ...task, letter: 'B' }],
  } }));
  assert.match(b2, /Bearbeiten Sie drei der Punkte/);
  assert.match(b2, /placeholder="Betreff: …/);
  const b1 = view.renderSchreiben(section('schreiben', { skill: 'schreiben', content: { min_words: null, tasks: [task] } }));
  assert.match(b1, /Schreiben Sie etwas zu allen vier Punkten/); // older views without the rule
  assert.match(b1, /placeholder="Ort, Datum/);
});

test('the B1 word meter counts words without a target; B2 keeps its target', () => {
  const view = exam(async () => ({ ok: true, status: 200, json: async () => ({}) }));
  const b1 = view.wordCountHTML('Liebe Frau Beck, ich komme gern.', null);
  assert.match(b1, /6 Wörter/);
  assert.doesNotMatch(b1, /Ziel|mx-wordmeter-track/);
  assert.equal(view.wordCountText('ein zwei drei', null), '3 Wörter');
  assert.match(view.wordCountHTML('ein zwei', 150), /Ziel: etwa 150/);
});

test('the Schreiben result shows a bonus point only when it was awarded', () => {
  assert.deepEqual(writingBonuses({ bonus_variety: true, bonus_scope: false }), ['sprachliche Vielfalt']);
  assert.deepEqual(writingBonuses({}), []); // a report saved before bonus points existed
  const rated = (bonus) => section('schreiben', {
    skill: 'schreiben', status: 'scored', score: 45, max_score: 45,
    content: { min_words: null, tasks: [{ letter: 'A', title: 'Brief', leitpunkte: ['a', 'b', 'c', 'd'] }] },
    writing: {
      assessed: true, score: 45, max_score: 45, message: '', summary: '', improved_version: '', word_count: 120,
      criteria: [{ criterion: 'leitpunkte', title: 'I. Leitpunkte', grade: 'A', comment: '' }],
      leitpunkte_covered: [true, true, true, true], corrections: [], ...bonus,
    },
  });
  const view = exam(async () => ({ ok: true, status: 200, json: async () => ({}) }));
  view.paper = paper('practice', [rated({ bonus_variety: true, bonus_scope: true })], { status: 'scored', total_score: 45 });
  view.renderResults();
  assert.match(view.root.innerHTML, /Zusatzpunkt: sprachliche Vielfalt/);
  assert.match(view.root.innerHTML, /Zusatzpunkt: inhaltlicher Umfang/);
  view.paper = paper('practice', [rated({})], { status: 'scored', total_score: 45 });
  view.renderResults();
  assert.doesNotMatch(view.root.innerHTML, /Zusatzpunkt/);
});

test('a full paper is written completely before its one clock starts; every module is open and handed in once', async () => {
  const lesen = [section('lesen_1', { first_item: 1 }), section('lesen_2', { first_item: 6 })];
  const lesen2Ready = section('lesen_2', { first_item: 6, content: LESEN_1 });
  const hoerenReady = section('hoeren_1', { first_item: 41, plays: 1, content: { clips: [{ index: 0, title: 'Text 1' }, { index: 1, title: 'Text 2' }], statements: [] } });
  const done = paper('full', [lesen2Ready, hoerenReady].map(item => ({ ...item, status: 'scored', score: 0, results: [] })),
    { status: 'scored', total_score: 0, passed: false });
  let lesen2 = [503, { detail: 'Dieser Prüfungsteil konnte nicht zuverlässig erstellt werden.' }];
  const { calls, fetchImpl } = server({
    'POST /papers': [200, paper('full', [...lesen, section('hoeren_1', { first_item: 41, plays: 1 })])],
    'POST /papers/mx-1/sections/lesen_1/prepare': [200, section('lesen_1', { content: LESEN_1 })],
    'POST /papers/mx-1/sections/lesen_2/prepare': () => lesen2,
    'POST /papers/mx-1/sections/hoeren_1/prepare': [200, hoerenReady],
    'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}],
    'GET /papers/mx-1/sections/hoeren_1/clips/1/audio': [200, {}],
    'POST /papers/mx-1/submit': [200, done],
  });
  const view = exam(fetchImpl);
  view.init();
  await view.startPaper('full', []);
  await view.preparation;
  // Every Teil was requested at once, the Hören audio loaded; the clock has not started.
  assert.equal(view.view, 'preparing');
  assert.equal(view.deadline, null);
  for (const key of ['lesen_1', 'lesen_2', 'hoeren_1']) {
    assert.ok(calls.some(([, path]) => path === `/papers/mx-1/sections/${key}/prepare`), key);
  }
  assert.equal(calls.filter(([, path]) => path.endsWith('/lesen_2/prepare')).length, 2); // one quiet retry
  assert.deepEqual(calls.filter(([, path]) => path.endsWith('/audio')).map(([, path]) => path.split('/').at(-2)), ['0', '1']);
  assert.equal(view.audio.urls['mx-1:hoeren_1:0'], 'blob:clip');
  assert.match(view.errors.lesen_2, /zuverlässig/);
  assert.deepEqual(view.unpreparedSections(), ['lesen_2']);

  lesen2 = [200, lesen2Ready];
  view.retryPreparing('lesen_2');
  await view.preparation;
  assert.deepEqual(view.unpreparedSections(), []);
  assert.equal(view.view, 'preparing'); // a full paper waits for "Prüfung beginnen"

  view.beginPaper();
  await view.preparation;
  assert.equal(view.isRunning, true);
  assert.equal(view.current, 'lesen_1');
  assert.ok(view.deadline > Date.now() + 119 * 60 * 1000); // one clock: 90 + 30 minutes
  const before = calls.length;

  // Another module opens at once, on the same clock.
  const deadline = view.deadline;
  assert.deepEqual(view.visibleSections(), ['lesen_1', 'lesen_2', 'hoeren_1']);
  await view.openSection('hoeren_1');
  assert.equal(view.current, 'hoeren_1');
  await view.openSection('lesen_2');
  assert.equal(view.deadline, deadline);

  await view.submitCurrent();
  assert.equal(calls.slice(before).filter(([, path]) => path.endsWith('/prepare')).length, 0); // nothing written late
  const submit = calls.find(([, path]) => path.endsWith('/submit'));
  assert.deepEqual(submit[2].sections, ['lesen_1', 'lesen_2', 'hoeren_1']);
  assert.equal(view.view, 'results');
  assert.equal(view.deadline, null);
});

test('a running paper is handed in when its time is up', async () => {
  let submitted = 0;
  const view = exam(async () => ({ ok: true, status: 200, json: async () => ({}) }));
  view.paper = paper('full', [section('lesen_1', { content: LESEN_1 }), section('lesen_2')]);
  view.view = 'paper';
  view.current = 'lesen_1';
  view.submitCurrent = async () => { submitted += 1; };
  view.deadline = Date.now() - 1;
  view.updateClock();
  view.updateClock();
  assert.equal(submitted, 1);
  assert.equal(view.expiring, true);
});

test('Hören plays each text only as often as telc allows in a full paper', async () => {
  const played = [];
  class FakeAudio {
    constructor(url) { this.url = url; this.listeners = {}; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
    play() { played.push(this); return Promise.resolve(); }
    pause() {}
  }
  const hoeren = section('hoeren_1', { first_item: 41, plays: 1, content: { clips: [{ index: 0, title: 'N1' }], statements: [] } });
  const { calls, fetchImpl } = server({ 'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}] });
  const view = exam(fetchImpl, { win: { Audio: FakeAudio } });
  view.paper = paper('full', [hoeren]);
  view.current = 'hoeren_1';
  await view.playClip('hoeren_1', 0);
  assert.equal(played.length, 1);
  await view.playClip('hoeren_1', 0); // still playing
  played[0].listeners.ended();
  await view.playClip('hoeren_1', 0); // no plays left
  assert.equal(played.length, 1);
  assert.equal(calls.length, 1);

  view.paper = paper('practice', [hoeren]);
  await view.playClip('hoeren_1', 0); // practice: again, from the cached audio
  assert.equal(played.length, 2);
  assert.equal(calls.length, 1);
});

test('a timed B2 Teil runs like the recording: reading time, then every text once in a row', async () => {
  const played = [];
  class FakeAudio {
    constructor() { this.listeners = {}; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
    play() { played.push(this); return Promise.resolve(); }
    pause() {}
  }
  const clips = [{ index: 0, title: 'N1' }, { index: 1, title: 'N2' }];
  const hoeren = section('hoeren_1', { first_item: 41, plays: 1, content: { clips, statements: [] } });
  const { calls, fetchImpl } = server({
    'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}],
    'GET /papers/mx-1/sections/hoeren_1/clips/1/audio': [200, {}],
  });
  const view = exam(fetchImpl, { win: { Audio: FakeAudio } });
  view.paper = paper('full', [hoeren], { level: 'B2' });
  view.current = 'hoeren_1';
  assert.match(view.renderHoeren(hoeren), /30 Sekunden Lesezeit/);
  assert.doesNotMatch(view.renderHoeren(hoeren), /data-action="play"/); // no per-text buttons
  assert.match(view.runControls(hoeren), /Teil abspielen/);

  const turn = () => new Promise(resolve => setImmediate(resolve));
  const run = view.playPart('hoeren_1');
  for (let second = 0; second < 30; second += 1) {
    assert.equal(played.length, 0, `nothing plays during the reading time (second ${second})`);
    await view.flushTimers();
    await turn();
  }
  assert.equal(played.length, 1);
  await view.playClip('hoeren_1', 1); // the learner cannot jump ahead
  assert.equal(played.length, 1);
  played[0].listeners.ended();
  await turn();
  await view.flushTimers(); // the short gap between two texts
  await turn();
  assert.equal(played.length, 2);
  played[1].listeners.ended();
  await run;
  assert.equal(calls.length, 2);
  assert.match(view.runControls(hoeren), /Aufnahme beendet/);

  // Practice and B1 keep one button per text.
  view.paper = paper('full', [hoeren]);
  view.audio.plays = {};
  assert.match(view.renderHoeren(hoeren), /data-action="play"/);
});

test('leaving a Teil stops its recording; the texts not yet heard can be continued', async () => {
  class FakeAudio {
    addEventListener() {}
    play() { return Promise.resolve(); }
    pause() {}
  }
  const clips = [{ index: 0, title: 'N1' }, { index: 1, title: 'N2' }];
  const hoeren = section('hoeren_3', { first_item: 56, plays: 1, content: { clips, statements: [] } });
  const { calls, fetchImpl } = server({ 'GET /papers/mx-1/sections/hoeren_3/clips/0/audio': [200, {}] });
  const view = exam(fetchImpl, { win: { Audio: FakeAudio } });
  view.paper = paper('full', [hoeren], { level: 'B2' });
  view.current = 'hoeren_3';
  const run = view.playPart('hoeren_3'); // Teil 3 has no reading time
  await new Promise(resolve => setImmediate(resolve));
  view.stopClip();
  await run;
  assert.equal(calls.length, 1);
  assert.match(view.runControls(hoeren), /Weiterhören/);
});

test('a text that is still loading when the learner leaves does not start', async () => {
  const played = [];
  class FakeAudio {
    addEventListener() {}
    play() { played.push(this); return Promise.resolve(); }
    pause() {}
  }
  const hoeren = section('hoeren_1', { first_item: 41, plays: 1, content: { clips: [{ index: 0, title: 'N1' }], statements: [] } });
  const { fetchImpl } = server({ 'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}] });
  const view = exam(fetchImpl, { win: { Audio: FakeAudio } });
  view.paper = paper('full', [hoeren]);
  view.current = 'hoeren_1';
  const loading = view.playClip('hoeren_1', 0);
  view.stopClip();
  await loading;
  assert.equal(played.length, 0);
  await view.playClip('hoeren_1', 0); // the play was not used up
  assert.equal(played.length, 1);
});

test('a second preparation run and the play button share the one audio download', async () => {
  const played = [];
  class FakeAudio {
    addEventListener() {}
    play() { played.push(this); return Promise.resolve(); }
    pause() {}
  }
  const clips = [{ index: 0, title: 'N1' }, { index: 1, title: 'N2' }];
  const hoeren = section('hoeren_1', { first_item: 41, plays: 1, content: { clips, statements: [] } });
  const { calls, fetchImpl } = server({
    'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}],
    'GET /papers/mx-1/sections/hoeren_1/clips/1/audio': [200, {}],
  });
  const view = exam(fetchImpl, { win: { Audio: FakeAudio } });
  view.paper = paper('full', [hoeren]);
  view.current = 'hoeren_1';
  const runs = [view.preloadAudio('hoeren_1', 'mx-1'), view.preloadAudio('hoeren_1', 'mx-1'), view.playClip('hoeren_1', 0)];
  await Promise.all(runs);
  assert.deepEqual(calls.map(([, path]) => path.split('/clips/')[1]), ['0/audio', '1/audio']);
  assert.equal(played.length, 1);
});

const OUTPUTS = [
  { kind: 'audioinput', deviceId: 'mic', label: 'MacBook Pro Microphone (Built-in)' },
  { kind: 'audiooutput', deviceId: 'default', label: 'Default - BlackHole 2ch (Virtual)' },
  { kind: 'audiooutput', deviceId: 'bh', label: 'BlackHole 2ch (Virtual)' },
  { kind: 'audiooutput', deviceId: 'mbp', label: 'MacBook Pro Speakers (Built-in)' },
  { kind: 'audiooutput', deviceId: 'pods', label: 'AirPods Pro (Bluetooth)' },
];

function speakerWindow(outputs, localStorage = memoryStorage()) {
  const routed = [];
  class FakeAudio {
    constructor(url) { this.url = url; this.listeners = {}; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
    setSinkId(id) { routed.push(id); return Promise.resolve(); }
    play() { return Promise.resolve(); }
    pause() {}
  }
  const win = {
    Audio: FakeAudio, localStorage, HTMLMediaElement: { prototype: { setSinkId() {} } },
    navigator: { mediaDevices: { enumerateDevices: async () => outputs } },
  };
  return { routed, win };
}

test('Hören never plays on a virtual system output such as BlackHole', async () => {
  const speakers = await listSpeakers(speakerWindow(OUTPUTS).win);
  assert.deepEqual(speakers.map(speaker => speaker.deviceId), ['default', 'bh', 'mbp', 'pods']);
  assert.equal(speakers[0].label, 'BlackHole 2ch (Virtual)');
  assert.equal(chooseSpeaker(speakers), 'pods'); // headphones before the built-in speakers
  assert.equal(chooseSpeaker(speakers.filter(speaker => speaker.deviceId !== 'pods')), 'mbp');
  assert.equal(chooseSpeaker(speakers, 'bh'), 'bh'); // the learner's own choice wins
  assert.equal(chooseSpeaker(speakers, 'unplugged'), 'pods');
  const physical = [{ ...speakers[0], label: 'MacBook Pro Speakers', isVirtual: false }, speakers[2]];
  assert.equal(chooseSpeaker(physical), 'default'); // a real system output is kept

  const hoeren = section('hoeren_1', { first_item: 41, plays: 2, content: { clips: [{ index: 0, title: 'N1' }], statements: [] } });
  const { fetchImpl } = server({ 'GET /papers/mx-1/sections/hoeren_1/clips/0/audio': [200, {}] });
  const { routed, win } = speakerWindow(OUTPUTS);
  const view = exam(fetchImpl, { win });
  view.paper = paper('practice', [hoeren]);
  view.current = 'hoeren_1';
  await view.playClip('hoeren_1', 0);
  assert.deepEqual(routed, ['pods']);

  await view.chooseHoerenSpeaker('default'); // moves the running clip, kept as a device preference
  assert.deepEqual(routed, ['pods', '']);
  assert.equal(win.localStorage.getItem(SPEAKER_KEY), 'default');
  assert.ok(!ACCOUNT_SCOPED_KEYS.includes(SPEAKER_KEY));
});

test('the Hören speaker picker warns when the sound goes to a virtual device', async () => {
  const slot = { hidden: true, innerHTML: '' };
  const only = OUTPUTS.filter(device => device.deviceId === 'default' || device.deviceId === 'bh');
  const view = exam(async () => ({}), { win: speakerWindow(only).win });
  view.root = { ...fakeRoot(), querySelector: selector => (selector === '#mx-speaker' ? slot : null) };
  await view.refreshSpeaker();
  assert.equal(slot.hidden, false);
  assert.match(slot.innerHTML, /virtuelles Gerät/);
  assert.match(slot.innerHTML, /Systemausgabe \(BlackHole 2ch \(Virtual\)\)/);

  view.win = speakerWindow(OUTPUTS).win;
  await view.refreshSpeaker();
  assert.match(slot.innerHTML, /<option value="pods" selected>AirPods Pro/);
  assert.doesNotMatch(slot.innerHTML, /mx-speaker-warn/);
});

test('an unfinished full paper is resumed from the draft after a reload', async () => {
  const storage = memoryStorage();
  storage.setItem(DRAFT_KEY, JSON.stringify({
    paperId: 'mx-1', current: 'lesen_2', startedAt: Date.now() - 60 * 60 * 1000,
    answers: { lesen_1: { 1: 'b' } }, revisions: { lesen_1: 3 },
  }));
  const open = paper('full', [section('lesen_1', { content: LESEN_1, revision: 3 }), section('lesen_2', { content: LESEN_1 })]);
  const { calls, fetchImpl } = server({ 'GET /papers/mx-1': [200, open] });
  const view = exam(fetchImpl, { storage });
  await view.open();
  assert.equal(calls[0][1], '/papers/mx-1');
  assert.equal(view.current, 'lesen_2');
  assert.deepEqual(view.answers.lesen_1, { 1: 'b' });
  const left = view.deadline - Date.now();
  assert.ok(left < 31 * 60 * 1000 && left > 29 * 60 * 1000); // the clock did not restart
});

test('a reload during a started paper goes straight back in and writes missing Teile quietly', async () => {
  const { calls, fetchImpl } = server({
    'POST /papers/mx-1/sections/lesen_2/prepare': [200, section('lesen_2', { first_item: 6, content: LESEN_1 })],
  });
  const view = exam(fetchImpl);
  view.init();
  const started = Date.now() - 5 * 60 * 1000;
  view.loadPaper(paper('full', [section('lesen_1', { content: LESEN_1 }), section('lesen_2', { first_item: 6 })]),
    { current: 'lesen_1', startedAt: started });
  await view.preparation;
  assert.equal(view.view, 'paper');
  assert.equal(view.current, 'lesen_1');
  assert.ok(view.deadline <= started + 90 * 60 * 1000); // the clock kept running
  assert.ok(calls.some(([, path]) => path.endsWith('/lesen_2/prepare')));
  assert.deepEqual(view.unpreparedSections(), []);
});

test('a refused key stops the preparation and is said once', async () => {
  const limit = 'Das Ausgabenlimit deines OpenRouter-Schlüssels ist erreicht.';
  const { calls, fetchImpl } = server({
    'POST /papers': [200, paper('full', [section('lesen_1'), section('lesen_2', { first_item: 6 }), section('hoeren_1', { first_item: 41 })])],
    'POST /papers/mx-1/sections/lesen_1/prepare': [403, { detail: limit }],
    'POST /papers/mx-1/sections/lesen_2/prepare': [403, { detail: limit }],
    'POST /papers/mx-1/sections/hoeren_1/prepare': [403, { detail: limit }],
  });
  const view = exam(fetchImpl);
  view.init();
  await view.startPaper('full', []);
  await view.preparation;
  assert.equal(view.accountProblem, limit);
  assert.deepEqual(view.errors, {}); // not repeated on every Teil
  // Four workers start together, nothing is retried, and no worker picks up more Teile.
  assert.ok(calls.filter(([, path]) => path.endsWith('/prepare')).length <= 3);
  assert.equal(view.deadline, null);
});

test('Sprachbausteine gaps stay whole inside a letter with line breaks', () => {
  const content = { title: 'Brief', text: 'Liebe Anna,\nich [21] dich.\n\nViele Grüße', gaps: [{ number: 21, options: [
    { letter: 'a', text: 'grüße' }, { letter: 'b', text: 'grüßt' }, { letter: 'c', text: 'grüßen' }] }] };
  const html = teile.renderSprachbausteine.call({ answers: { sprachbausteine_1: { 21: 'a' } }, paneView: {} },
    section('sprachbausteine_1', { content }));
  assert.match(html, /<select class="is-set" data-number="21" aria-label="Lücke 21"><option value="">……<\/option><option value="a" selected>grüße<\/option>/);
  assert.ok(!/<select[^>]*<br>/.test(html));
  assert.match(html, /Liebe Anna,<br>ich /);
});

test('the paper downloads as PDF; a full paper offers its audio only after the hand-in', async () => {
  assert.equal(attachmentName('attachment; filename="Sprechly-Modelltest-B1-2026-10-17.pdf"'), 'Sprechly-Modelltest-B1-2026-10-17.pdf');
  assert.equal(attachmentName(null), '');
  const requests = [];
  let reply = { ok: true, status: 200, name: 'Sprechly-Modelltest-B1-2026-10-17.pdf' };
  const fetchImpl = async url => {
    requests.push(url);
    return {
      ok: reply.ok, status: reply.status,
      headers: { get: name => (name === 'Content-Disposition' ? `attachment; filename="${reply.name}"` : null) },
      blob: async () => ({ size: 3 }),
      json: async () => ({ detail: 'Die Hörtexte einer kompletten Prüfung kannst du nach der Abgabe herunterladen.' }),
    };
  };
  const view = exam(fetchImpl);
  const saved = [];
  view.saveBlob = (blob, name) => saved.push(name);
  const hoeren = section('hoeren_1', { skill: 'hoeren', content: { clips: [{ index: 0, title: 'Text 1' }], statements: [] } });
  view.paper = paper('full', [section('lesen_1', { content: LESEN_1 }), hoeren]);

  const buttons = view.downloadButtons();
  assert.match(buttons, /data-kind="pdf"/);
  assert.match(buttons, /data-kind="audio" disabled/);
  assert.match(buttons, /Hörtexte nach der Abgabe/);
  await view.download('audio');
  assert.deepEqual(requests, []); // locked: no request at all

  const pending = view.download('pdf');
  assert.equal(view.downloading.pdf, true);
  assert.match(view.downloadButtons(), /PDF wird erstellt/);
  await pending;
  assert.deepEqual(requests, ['/api/mira/mock-exam/papers/mx-1/export/pdf']);
  assert.deepEqual(saved, ['Sprechly-Modelltest-B1-2026-10-17.pdf']);
  assert.equal(view.downloading.pdf, false);

  view.paper = { ...view.paper, status: 'scored' };
  assert.doesNotMatch(view.downloadButtons(), /disabled/);
  reply = { ok: false, status: 503 };
  await view.download('audio');
  assert.equal(requests.at(-1), '/api/mira/mock-exam/papers/mx-1/export/audio');
  assert.equal(saved.length, 1);
  assert.match(view.downloadNote, /nach der Abgabe/); // the server's reason is shown
  assert.match(view.downloadButtons(true), /data-kind="pdf"/); // the exam header only offers the PDF
  assert.doesNotMatch(view.downloadButtons(true), /audio/);
});
