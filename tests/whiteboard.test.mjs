import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

const source = await readFile(new URL('../frontend/js/whiteboard.js', import.meta.url), 'utf8');
const sandbox = {
  window: {},
  document: {
    heights: {},
    getElementById(id) {
      return { offsetHeight: Object.hasOwn(this.heights, id) ? this.heights[id] : 170 };
    }
  }
};
vm.runInNewContext(
  `${source}\nglobalThis.whiteboardHelpers = { findChangedSentenceTokens, identifyVerbFrame, buildLearnerCorrectionMarkup, locateFragment };`,
  sandbox
);

const { findChangedSentenceTokens, identifyVerbFrame, buildLearnerCorrectionMarkup, locateFragment } = sandbox.whiteboardHelpers;
const MiraWhiteboard = sandbox.window.MiraWhiteboard;

test('correction comparison highlights the whole reordered phrase', () => {
  const changed = findChangedSentenceTokens(
    ['Gestern', 'ich', 'habe', 'gegessen'],
    ['Gestern', 'habe', 'ich', 'gegessen.']
  );

  assert.deepEqual([...changed.original], [1, 2]);
  assert.deepEqual([...changed.corrected], [1, 2]);
});

test('sentence focus draws a modal verb bracket only when both verb parts are visible', () => {
  const frame = identifyVerbFrame('Ich kann heute in die Stadt fahren.');

  assert.equal(frame.left, 'kann');
  assert.equal(frame.middle, 'heute in die Stadt');
  assert.equal(frame.right, 'fahren.');
});

test('sentence focus draws the Perfekt bracket around the auxiliary and participle', () => {
  const frame = identifyVerbFrame('Ich habe heute eingekauft.');

  assert.equal(frame.left, 'habe');
  assert.equal(frame.middle, 'heute');
  assert.equal(frame.right, 'eingekauft.');

  const inseparablePrefix = identifyVerbFrame('Ich habe meinen Freund besucht.');
  assert.equal(inseparablePrefix.left, 'habe');
  assert.equal(inseparablePrefix.right, 'besucht.');
});

test('sentence focus leaves ordinary sentences as a word flow instead of inventing a bracket', () => {
  assert.equal(identifyVerbFrame('Ich lerne heute Deutsch.'), null);
  assert.equal(identifyVerbFrame('Ich möchte das gern.'), null);
});

test('sentence focus links a separable prefix across the middle field', () => {
  const frame = identifyVerbFrame('Ich rufe dich später an.');

  assert.equal(frame.left, 'rufe');
  assert.equal(frame.middle, 'dich später');
  assert.equal(frame.right, 'an.');
});

test('sentence focus identifies a subordinate-clause ending without claiming a main-clause V2 bracket', () => {
  const frame = identifyVerbFrame('weil ich heute Zeit habe.');

  assert.equal(frame.leftLabel, 'Nebensatz-Einleitung');
  assert.equal(frame.left, 'weil');
  assert.equal(frame.rightLabel, 'Finites Verb am Ende');
  assert.equal(frame.right, 'habe.');
});

test('sentence bracket placement uses the rendered height of long cards', () => {
  const board = Object.create(MiraWhiteboard.prototype);
  board.items = new Map([
    ['long-sentence', {
      id: 'long-sentence',
      item_type: 'sentence_bracket',
      data: { x: 120, y: 280 }
    }]
  ]);
  sandbox.document.heights['long-sentence'] = 420;

  const position = board.findAvailablePosition('sentence_bracket', 580, 170);
  assert.equal(position.x, 120);
  assert.equal(position.y, 728);
});

test('sentence bracket placement uses a safe height while the board is hidden', () => {
  const board = Object.create(MiraWhiteboard.prototype);
  board.items = new Map([
    ['hidden-sentence', {
      id: 'hidden-sentence',
      item_type: 'sentence_bracket',
      data: { x: 120, y: 280 }
    }]
  ]);
  sandbox.document.heights['hidden-sentence'] = 0;

  const position = board.findAvailablePosition('sentence_bracket', 580, 170);
  assert.equal(position.x, 120);
  assert.equal(position.y, 588);
});

test('Tafel arrow, frame, and circle tools draw shapes on the shared canvas', () => {
  const board = Object.create(MiraWhiteboard.prototype);
  const operations = [];
  board.currentColor = '#38bdf8';
  board.drawingCtx = Object.fromEntries(
    ['save', 'restore', 'beginPath', 'moveTo', 'lineTo', 'strokeRect', 'ellipse', 'stroke'].map(
      name => [name, (...args) => operations.push([name, ...args])]
    )
  );

  for (const tool of ['arrow', 'rectangle', 'ellipse']) {
    operations.length = 0;
    board.currentTool = tool;
    board.drawSegment({ x: 10, y: 20 }, { x: 50, y: 60 });
    assert.ok(operations.some(([name]) => name === ({
      arrow: 'lineTo',
      rectangle: 'strokeRect',
      ellipse: 'ellipse'
    })[tool]));
  }
});

test('live correction strikes the learner words and handwrites each fix above them', () => {
  const html = buildLearnerCorrectionMarkup({
    original: 'Ich gehen fruh am Morgen ins Cafe',
    corrected: 'Ich gehe früh am Morgen ins Cafe',
    fixes: [
      { wrong: 'gehen', right: 'gehe', category: 'verb_form', explanation: 'Nach ich: gehe.' },
      { wrong: 'fruh', right: 'früh', category: 'spelling', explanation: 'früh mit ü.' }
    ]
  });

  const wrong = [...html.matchAll(/<span class="lc-word">([^<]+)<svg/g)].map(m => m[1]);
  const written = [...html.matchAll(/<span class="lc-handwrite">([^<]+)<\/span>/g)].map(m => m[1]);
  const marked = [...html.matchAll(/<mark class="lc-hl"[^>]*>([^<]+)<\/mark>/g)].map(m => m[1]);
  assert.deepEqual(wrong, ['gehen', 'fruh']);
  assert.deepEqual(written, ['gehe', 'früh']);
  assert.deepEqual(marked, ['gehe', 'früh']);
  assert.equal((html.match(/class="lc-strike"/g) || []).length, 2);
  assert.match(html, /Verbform/);
  assert.match(html, /Schreibung/);
  // Each fix is drawn after the previous one.
  assert.match(html, /--lc-delay:0\.0s[\s\S]*--lc-delay:1\.1s/);
});

test('live correction marks a multi-word word-order fix as one pen stroke', () => {
  const tokens = ['Gestern', 'ich', 'habe', 'Fußball', 'gespielt'];
  assert.deepEqual({ ...locateFragment(tokens, 'Gestern ich habe') }, { start: 0, end: 3 });
  assert.equal(locateFragment(tokens, 'gegessen'), null);

  const html = buildLearnerCorrectionMarkup({
    original: 'Gestern ich habe Fußball gespielt',
    corrected: 'Gestern habe ich Fußball gespielt',
    fixes: [{ wrong: 'Gestern ich habe', right: 'Gestern habe ich', category: 'word_order', explanation: 'Verb auf Position 2.' }]
  });
  assert.equal((html.match(/class="lc-strike"/g) || []).length, 1);
  assert.match(html, /<span class="lc-word">Gestern ich habe<svg/);
});

test('live correction escapes learner text before drawing it', () => {
  const html = buildLearnerCorrectionMarkup({
    original: 'Ich <b>gehen</b> heim',
    corrected: 'Ich gehe heim',
    fixes: [{ wrong: '<b>gehen</b>', right: 'gehe', category: 'verb_form', explanation: '<script>' }]
  });
  assert.doesNotMatch(html, /<b>|<script>/);
});

test('live correction teaches the broken rule with an example for every mistake', () => {
  const html = buildLearnerCorrectionMarkup({
    original: 'Ich habe nicht Zeit, weil ich muss arbeiten morgen',
    corrected: 'Ich habe keine Zeit, weil ich morgen arbeiten muss.',
    sentence_structure: 'Ein weil-Satz ist ein Nebensatz: das konjugierte Verb steht am Ende.',
    fixes: [
      { wrong: 'nicht Zeit', right: 'keine Zeit', category: 'negation', explanation: 'Vor Nomen: kein.',
        rule_name: 'Verneinung mit kein', rule: 'Nomen ohne Artikel verneint man mit kein.', example: 'Ich habe kein Geld.' },
      { wrong: 'muss arbeiten morgen', right: 'morgen arbeiten muss', category: 'word_order', explanation: 'Verb ans Ende.',
        rule_name: 'Nebensatz: Verb am Ende', rule: 'Nach weil steht das konjugierte Verb am Ende.', example: 'Ich bleibe zu Hause, weil ich lernen muss.' }
    ]
  });

  assert.equal((html.match(/class="lc-rule"/g) || []).length, 2);
  assert.match(html, /📘 Regel · Verneinung mit kein/);
  assert.match(html, /Ich habe kein Geld\./);
  assert.match(html, /🧩 Satzbau/);
  assert.match(html, /2 Fehler · 2 Regeln/);
  assert.match(html, /Verneinung/);
});

test('one phrase breaking two rules is struck once and numbered for both notes', () => {
  const html = buildLearnerCorrectionMarkup({
    original: 'Ich gehe mit mein neue Freundin',
    corrected: 'Ich gehe mit meiner neuen Freundin',
    fixes: [
      { wrong: 'mein neue Freundin', right: 'meiner neuen Freundin', category: 'case', explanation: 'Dativ nach mit.', rule_name: 'Dativ nach mit', rule: 'mit + Dativ.' },
      { wrong: 'mein neue Freundin', right: 'meiner neuen Freundin', category: 'adjective_ending', explanation: 'Endung -en.', rule_name: 'Adjektivendung im Dativ', rule: 'Im Dativ: -en.' }
    ]
  });
  assert.equal((html.match(/class="lc-strike"/g) || []).length, 1);
  assert.match(html, /<sup class="lc-num">1·2<\/sup>/);
  assert.equal((html.match(/<li /g) || []).length, 2);
});

test('older saved corrections without rule fields still render', () => {
  const html = buildLearnerCorrectionMarkup({
    original: 'Ich gehen ins Kino',
    corrected: 'Ich gehe ins Kino',
    fixes: [{ wrong: 'gehen', right: 'gehe', category: 'verb_form', explanation: 'ich gehe' }]
  });
  assert.doesNotMatch(html, /lc-rule"|lc-structure/);
  assert.match(html, /1 Fehler · 1 Regel/);
});
