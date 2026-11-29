import assert from 'node:assert/strict';
import test from 'node:test';

const {
  correctionTrend, dayDescription, longDate, percent, planItems, streakLabel, streakText, weeklyRate
} = await import('../frontend/js/app/today-model.js');
const { logPracticeResult, newPracticeId } = await import('../frontend/js/shared/practice-log.js');

const base = {
  date: '2026-10-24', level: 'B1', goals: { cards: 20, turns: 20, fixes: 5 },
  today: { date: '2026-10-24', turns: 7, cards: 3, fixes: 5, exam: 0 },
  cards_due: 314,
  focus: { id: 'satzbau', label: 'Satzbau & Wortstellung', open: 114, recent: 56, practice: [{}, {}, {}] },
  next_exam: { kind: 'oral', key: '3', title: 'Teil 3: Gemeinsam planen', last_ratio: 0.36, practised_today: false }
};

test('the plan has four tasks with progress toward small daily goals', () => {
  const [speak, cards, fix, exam] = planItems(base);
  assert.deepEqual([speak.value, speak.goal, speak.done], [7, 20, false]);
  assert.equal(speak.detail, '7 von 20 Beiträgen im Gespräch');
  assert.deepEqual([cards.value, cards.goal], [3, 20], 'at most 20 cards a day, however many are due');
  assert.match(cards.detail, /314 fällig/);
  assert.deepEqual([fix.done, fix.button], [true, '3 Fehler üben']);
  assert.equal(fix.detail, 'Fokus: Satzbau & Wortstellung · 114 offene Fehler');
  assert.deepEqual([exam.title, exam.detail, exam.button], ['Teil 3: Gemeinsam planen', 'Mündlich · zuletzt 36 %', 'Teil üben']);
  assert.deepEqual(exam.action, { type: 'exam', kind: 'oral', key: '3' });
});

test('a day without due cards, focus or exam part still gives a sensible plan', () => {
  const items = planItems({ ...base, cards_due: 0, today: { turns: 0, cards: 0, fixes: 0, exam: 0 }, focus: null, next_exam: null });
  assert.equal(items.length, 3);
  assert.deepEqual([items[1].goal, items[1].done, items[1].detail], [0, true, 'Heute ist keine Karte fällig.']);
  assert.equal(items[2].button, null, 'nothing to practise without mistakes');
  const written = planItems({ ...base, next_exam: { kind: 'written', key: 'lesen_2', title: 'Leseverstehen, Teil 2', last_ratio: null } })[3];
  assert.deepEqual([written.detail, written.button], ['Schriftlich · noch nie geübt', 'Schriftlich üben']);
});

test('trends compare weeks only with enough talk, per turn', () => {
  assert.deepEqual(correctionTrend(3, 9), { word: 'seltener', direction: 'down' });
  assert.equal(correctionTrend(0, 0), null);
  const rate = weeklyRate({ this: { turns: 40, corrections: 20 }, last: { turns: 50, corrections: 40 } });
  assert.deepEqual([rate.thisRate, rate.lastRate, rate.trend.word], [0.5, 0.8, 'seltener']);
  assert.equal(weeklyRate({ this: { turns: 4, corrections: 1 }, last: { turns: 50, corrections: 9 } }).trend, null);
});

test('labels in German: dates, days, streaks, results', () => {
  assert.equal(longDate('2026-10-24'), 'Samstag, 24. Oktober');
  assert.equal(dayDescription({ turns: 1, cards: 2, fixes: 0, exam: 1 }), '1 Beitrag · 2 Karten · 1 Prüfungsteil');
  assert.equal(dayDescription({}), 'nicht geübt');
  assert.equal(streakText(0, {}), 'Starte heute deine Serie.');
  assert.equal(streakText(3, { turns: 0 }), '3 Tage in Folge – heute noch üben');
  assert.equal(streakText(1, { cards: 1 }), '1 Tag in Folge');
  assert.equal(streakLabel(4, { turns: 2 }), 'Tage in Folge', 'the tile shows the number once, beside the label');
  assert.equal(percent(0.355), '36 %');
});

test('a practised fix is sent once per result with its id, and a bad outcome is not sent', async () => {
  const id = newPracticeId();
  assert.match(id, /^fx-[A-Za-z0-9-]{6,72}$/, 'the id passes the server pattern');
  const sent = [];
  const send = (url, init) => { sent.push([url, JSON.parse(init.body), init.keepalive]); return Promise.resolve({ ok: true }); };
  logPracticeResult(id, { outcome: 'accepted', hintsUsed: 9 }, { category: 'case' }, send);
  logPracticeResult(id, { outcome: 'flipped' }, {}, send);
  assert.deepEqual(sent, [['/api/mira/practice/result', { id, outcome: 'accepted', category: 'case', hints_used: 5 }, true]]);
});
