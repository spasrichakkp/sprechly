import test from 'node:test';
import assert from 'node:assert/strict';

import { inviteHref } from '../frontend/js/site/site.js';
import { arrangement, sentenceText } from '../frontend/js/site/word-order.js';
import { QUESTIONS, createLadder } from '../frontend/js/site/hint-ladder.js';
import { matchesFaq } from '../frontend/js/site/faq.js';
import { SCRIPT, stateLabel } from '../frontend/js/site/hero-call.js';

test('invite links open registration with a cleaned code', () => {
  assert.equal(inviteHref(' abcd-efgh-jkmn '), '/login?invite=ABCD-EFGH-JKMN');
  assert.equal(inviteHref(''), '/login?register');
});

test('word-order demo keeps the verb second and moves the subject behind it', () => {
  assert.equal(sentenceText('ich'), 'Ich gehe heute mit Lena ins Kino.');
  assert.equal(sentenceText('heute'), 'Heute gehe ich mit Lena ins Kino.');
  assert.equal(sentenceText('lena'), 'Mit Lena gehe ich heute ins Kino.');
  assert.equal(sentenceText('kino'), 'Ins Kino gehe ich heute mit Lena.');
  for (const id of ['ich', 'heute', 'lena', 'kino']) assert.equal(arrangement(id)[1].role, 'verb');
  assert.equal(sentenceText('gehe'), 'Ich gehe heute mit Lena ins Kino.', 'the verb cannot be moved in front');
});

test('hint ladder gives three clues before revealing, never the answer first', () => {
  for (const question of QUESTIONS) {
    assert.ok(question.options.includes(question.answer));
    assert.equal(question.clues.length, 3);
    assert.ok(!question.clues[0].includes(` ${question.answer} `), 'clue 1 must not give the answer away');
    const wrong = question.options.filter(option => option !== question.answer);
    const ladder = createLadder(question);
    assert.deepEqual(ladder.attempt(wrong[0]), { result: 'hint', rung: 1, message: question.clues[0] });
    assert.equal(ladder.attempt(wrong[1]).rung, 2);
    assert.equal(ladder.attempt(wrong[2]).result, 'reveal');
    assert.equal(ladder.attempt(question.answer).result, 'done');
  }
  const ladder = createLadder(QUESTIONS[0]);
  assert.equal(ladder.attempt('auf').result, 'correct');
});

test('FAQ filter matches every word and the chosen topic', () => {
  assert.ok(matchesFaq('Do you record my voice?', 'privacy', 'record voice', 'all'));
  assert.ok(!matchesFaq('Do you record my voice?', 'privacy', 'record exam', 'all'));
  assert.ok(!matchesFaq('Do you record my voice?', 'privacy', '', 'plans'));
  assert.ok(matchesFaq('Anything', 'plans', '  ', 'plans'));
});

test('sample call uses only the four voice-presence states', () => {
  for (const step of SCRIPT) assert.ok(['idle', 'listening', 'thinking', 'speaking'].includes(step.state));
  assert.equal(stateLabel('unknown'), stateLabel('idle'));
});
