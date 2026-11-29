import assert from 'node:assert/strict';
import test from 'node:test';

const { answerFrame, checkAnswer, maskAnswer, practiceHints } = await import('../frontend/js/shared/answer-check.js');
const {
  applyFix, parseCardNotes, suggestedGrade, taskFromChatCorrection, taskFromReportSentence,
  taskFromReviewCard, tasksFromTafelCorrection
} = await import('../frontend/js/shared/practice-tasks.js');

const [dativ] = tasksFromTafelCorrection({
  original: 'Optik ist auch wichtig in die Wohnung.',
  corrected: 'Optik ist auch wichtig in der Wohnung.',
  fixes: [{
    wrong: 'in die Wohnung', right: 'in der Wohnung', category: 'case',
    explanation: "Hier beschreibt der Ort, wo etwas wichtig ist, also Dativ: 'in der Wohnung'.",
    rule_name: 'Wechselpräposition: Ort = Dativ', rule: "Bei 'in' + Ort (wo?) steht der Dativ.", example: 'Ich wohne in der Stadt.'
  }]
});
const verdict = (answer, task, options) => checkAnswer(answer, task, options).verdict;

test('the fix counts as typed, as part of the sentence or as the whole sentence', () => {
  assert.equal(verdict('in der Wohnung', dativ), 'correct');
  assert.equal(verdict('In der Wohnung.', dativ), 'correct');
  assert.equal(verdict('„in der Wohnung“', dativ), 'correct');
  assert.equal(verdict('wichtig in der Wohnung', dativ), 'correct');
  assert.equal(verdict('Optik ist auch wichtig in der Wohnung.', dativ), 'correct');
  assert.equal(verdict('   ', dativ), 'empty');
});

test('the grammar point itself must be right: the old form or another ending is not a typo', () => {
  assert.deepEqual(checkAnswer('in die Wohnung', dativ), { verdict: 'wrong', reason: 'unchanged', token: null });
  assert.equal(verdict('in den Wohnung', dativ), 'wrong');
  const sind = tasksFromTafelCorrection({
    original: 'Ich mag sie, weil praktisch und modern ist',
    corrected: 'Ich mag sie, weil sie praktisch und modern sind',
    fixes: [{ wrong: 'weil praktisch und modern ist', right: 'weil sie praktisch und modern sind', category: 'clause_structure', explanation: 'x' }]
  })[0];
  assert.equal(verdict('weil sie praktisch und modern sint', sind), 'wrong');
  assert.deepEqual(checkAnswer('weil sie praktisch und modrn sind', sind), { verdict: 'close', reason: 'typo', token: 'modrn' });
});

test('typed nouns keep their capital letter; spoken answers ignore case', () => {
  assert.deepEqual(checkAnswer('in der wohnung', dativ), { verdict: 'close', reason: 'case', token: 'Wohnung' });
  assert.equal(verdict('in der wohnung', dativ, { spoken: true }), 'correct');
  const [moebel] = tasksFromTafelCorrection({
    original: 'Ich mag meist eine moderne Möbel.', corrected: 'Ich mag meist moderne Möbel.',
    fixes: [{ wrong: 'eine moderne Möbel', right: 'moderne Möbel', category: 'plural', explanation: 'x' }]
  });
  assert.equal(verdict('Moderne Möbel', moebel), 'correct', 'the start of the answer may be capitalised');
  assert.equal(verdict('moderne möbel', moebel), 'close');
});

test('umlauts: ae/oe/ue/ss count, a missing umlaut is close, loanword accents never count', () => {
  const [moebel] = tasksFromTafelCorrection({
    original: 'Ich mag eine moderne Möbel.', corrected: 'Ich mag moderne Möbel.',
    fixes: [{ wrong: 'eine moderne Möbel', right: 'moderne Möbel', category: 'plural', explanation: 'x' }]
  });
  assert.deepEqual(checkAnswer('moderne Moebel', moebel), { verdict: 'correct', reason: 'umlaut', token: 'Möbel' });
  assert.deepEqual(checkAnswer('moderne Mobel', moebel), { verdict: 'close', reason: 'umlaut', token: 'Mobel' });
  const cafe = taskFromChatCorrection({ original: 'im Cafe gehen', corrected: 'ins Café gehen', reason: 'x', category: 'preposition' });
  assert.equal(verdict('ins Cafe gehen', cafe), 'correct');
});

test('a missing comma is right, with a note', () => {
  const card = taskFromReviewCard({
    source: 'tafel', word: 'gemütlich ist man fühlte', definition: 'gemütlich, fühlt man sich',
    context: 'Wenn die Wohnung aufgeräumt ist, gemütlich ist man fühlte sehr glücklich.', example: ''
  });
  assert.deepEqual(checkAnswer('gemütlich fühlt man sich', card), { verdict: 'correct', reason: 'comma', token: null });
});

test('the changed word alone, or with neighbours, is enough; a word-order fix needs every word', () => {
  const chat = taskFromChatCorrection({ original: 'warte auf dem', corrected: 'warte auf den', reason: 'x', category: 'case' }, 'Ich warte auf dem Bus.');
  assert.deepEqual(chat.sentences, ['Ich warte auf den Bus.']);
  assert.equal(verdict('auf den Bus', chat), 'correct');
  assert.equal(verdict('den', chat), 'correct');
  assert.equal(verdict('warte auf der', chat), 'wrong');
  const order = taskFromChatCorrection({ original: 'ich habe', corrected: 'habe ich', reason: 'x', category: 'word_order' }, 'Gestern ich habe gegessen.');
  assert.equal(verdict('habe', order), 'wrong');
  assert.equal(verdict('habe ich', order), 'correct');
  assert.equal(verdict('Gestern habe ich gegessen', order), 'correct');
});

test('a report sentence must be written whole', () => {
  const task = taskFromReportSentence({ spoken: 'Ich gehe morgen in die Kino.', improved: 'Ich gehe morgen ins Kino.', note: 'Kino ist neutral.' });
  assert.equal(verdict('ins Kino', task), 'wrong');
  assert.equal(verdict('Ich gehe morgen ins Kino', task), 'correct');
  assert.equal(checkAnswer('Ich gehe morgen in die Kino.', task).reason, 'unchanged');
});

test('hints never give the answer away and climb from the rule to a frame', () => {
  const hints = practiceHints(dativ);
  assert.deepEqual(hints.map(hint => hint.kind), ['rule', 'frame']);
  assert.match(hints[0].text, /Wechselpräposition/);
  assert.equal(hints[1].text, 'in d__ Wohnung');
  assert.equal(maskAnswer(dativ.explanation, dativ), "Hier beschreibt der Ort, wo etwas wichtig ist, also Dativ: '…'.");
  const chat = taskFromChatCorrection({ original: 'warte auf dem', corrected: 'warte auf den', reason: 'verlangt den Akkusativ (maskulin: der -> den).', category: 'case' });
  assert.match(practiceHints(chat)[0].text, /der -> …\)/);
  const es = taskFromChatCorrection({ original: 'Aber ist wichtig', corrected: 'Aber es ist wichtig', reason: "Im Hauptsatz fehlt das Subjekt 'es'.", category: 'other' });
  assert.equal(practiceHints(es)[0].text, "Im Hauptsatz fehlt das Subjekt '…'.");
  assert.equal(answerFrame(es), 'Aber e_ ist wichtig');
  // An explanation that is only the answer falls back to the kind of mistake.
  const bare = taskFromChatCorrection({ original: 'mit die Freunde', corrected: 'mit den Freunden', reason: 'Richtig ist: mit den Freunden.', category: 'case' });
  assert.equal(practiceHints(bare)[0].text, 'Achte auf: Kasus');
});

test('tasks are built from every kind of correction', () => {
  const tasks = tasksFromTafelCorrection({
    original: 'Ich stimme mit wir, weil es gut ist.', corrected: 'x',
    fixes: [{ wrong: 'mit wir', right: 'mit euch', category: 'case', explanation: 'e' }, { wrong: '', right: 'x', category: 'other', explanation: 'e' }]
  });
  assert.equal(tasks.length, 1, 'a fix without its wrong part is skipped');
  assert.deepEqual(tasks[0].sentences, ['Ich stimme mit euch, weil es gut ist.']);
  assert.equal(tasks[0].categoryLabel, 'Kasus');
  assert.equal(applyFix('Ich warte auf dem  Bus', 'auf dem', 'auf den'), 'Ich warte auf den  Bus');
  assert.equal(applyFix('Ich warte', 'auf dem', 'auf den'), '');
  assert.equal(taskFromReviewCard({ source: null, word: 'die Kaution', definition: 'deposit' }), null);
  assert.deepEqual(parseCardNotes('Nach mit steht Dativ.\n📘 Dativ nach mit – Nach mit immer Dativ\n✓ Ich fahre mit dem Bus.'), {
    explanation: 'Nach mit steht Dativ.', ruleName: 'Dativ nach mit', rule: 'Nach mit immer Dativ', example: 'Ich fahre mit dem Bus.'
  });
});

test('the suggested review rating follows how the fix was found', () => {
  assert.equal(suggestedGrade({ outcome: 'correct', hintsUsed: 0, attempts: 1 }), 4);
  assert.equal(suggestedGrade({ outcome: 'correct', hintsUsed: 1, attempts: 1 }), 3);
  assert.equal(suggestedGrade({ outcome: 'correct', hintsUsed: 0, attempts: 2 }), 3);
  assert.equal(suggestedGrade({ outcome: 'accepted', hintsUsed: 0, attempts: 1 }), 4);
  assert.equal(suggestedGrade({ outcome: 'wrong', attempts: 1 }), 1);
  assert.equal(suggestedGrade({ outcome: 'revealed', attempts: 0 }), 1);
  assert.equal(suggestedGrade({ outcome: 'flipped', attempts: 0 }), null, 'turning the card over without trying suggests nothing');
});
