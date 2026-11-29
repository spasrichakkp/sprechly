import assert from 'node:assert/strict';
import test from 'node:test';

// The board module registers itself on window and reads card heights from document.
const sandbox = {
  window: {},
  document: {
    heights: {},
    getElementById(id) {
      return { offsetHeight: Object.hasOwn(this.heights, id) ? this.heights[id] : 170 };
    }
  }
};
globalThis.window = sandbox.window;
globalThis.document = sandbox.document;

const { findChangedSentenceTokens, identifyVerbFrame } = await import('../frontend/js/whiteboard/sentence-analysis.js');
const { buildLearnerCorrectionMarkup, locateFragment } = await import('../frontend/js/whiteboard/correction-markup.js');
const { hasTafelCard, tafelSummary, tafelTip } = await import('../frontend/js/shared/tafel-corrections.js');
const { currentSessionLabel, pastSessionLabel, tafelFixCount } = await import('../frontend/js/whiteboard/session-labels.js');
const { liveTafel } = await import('../frontend/js/app/live-tafel.js');
const { MiraWhiteboard } = await import('../frontend/js/whiteboard.js');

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

test('a rewrite card shows the better version and marks no mistakes', () => {
  const html = buildLearnerCorrectionMarkup({
    kind: 'rewrite',
    original: 'Ein Unterricht <b> vor visuell',
    corrected: 'Mein Unterricht findet online statt.',
    fixes: [],
    tip: 'Muster: „… findet … statt“'
  });

  assert.match(html, /Besser gesagt/);
  assert.match(html, /Du hast gesagt[\s\S]*Ein Unterricht &lt;b&gt; vor visuell[\s\S]*So sagt man es[\s\S]*findet online statt/);
  assert.match(html, /💡 Tipp[\s\S]*findet … statt/);
  assert.match(html, /wb-btn-delete/);
  // No red pen, no mistake count and nothing to quiz.
  assert.doesNotMatch(html, /lc-strike|lc-wrong|lc-notes|Fehler|wb-btn-practice/);
  assert.doesNotMatch(buildLearnerCorrectionMarkup({ kind: 'rewrite', original: 'a', corrected: 'b' }), /Tipp/);
});

test('notices name mistakes and better versions separately', () => {
  const fix = { id: 'f', fixes: [{ wrong: 'gehen', right: 'gehe' }] };
  const better = { id: 'r', kind: 'rewrite', corrected: 'So geht es.', fixes: [] };

  assert.equal(hasTafelCard(fix), true);
  assert.equal(hasTafelCard(better), true);
  assert.equal(hasTafelCard({ id: 'x', fixes: [] }), false);
  assert.equal(tafelSummary([fix]), 'Ein Fehler');
  assert.equal(tafelSummary([better]), 'Besser gesagt');
  assert.equal(tafelSummary([better, better]), '2× besser gesagt');
  assert.equal(tafelSummary([fix, better]), 'Ein Fehler · 1× besser gesagt');
  assert.equal(tafelTip([fix], 'Satz'), 'Ein Fehler in diesem Satz · an der Tafel ansehen');
  assert.equal(tafelTip([better], 'Satz'), 'Besser gesagt · an der Tafel ansehen');
  assert.equal(tafelTip([], 'Beitrag'), 'Fehler in diesem Beitrag · an der Tafel ansehen');
});

test('the session picker does not call a better version a mistake', () => {
  assert.equal(tafelFixCount({ fix_count: 0, rewrite_count: 3, correction_count: 3 }), '3× besser gesagt');
  assert.equal(tafelFixCount({ fix_count: 2, rewrite_count: 1, correction_count: 2 }), '2 Fehler · 1× besser gesagt');
  assert.equal(tafelFixCount({ fix_count: 1, rewrite_count: 0, correction_count: 1 }), '1 Fehler');
  assert.equal(tafelFixCount(null), 'noch keine Fehler');
  assert.match(currentSessionLabel('tafel-1791000000000-a', { rewrite_count: 1 }), /1× besser gesagt$/);
  assert.match(pastSessionLabel({ id: 'tafel-1791000000000-a', correction_count: 1, rewrite_count: 1, item_count: 1, kinds: [] }), /1× besser gesagt$/);
});

test('a better version is drawn, marked under the sentence and announced like a correction', () => {
  const drawn = [];
  const toasts = [];
  const marks = [];
  const app = {
    ...liveTafel,
    tafelCorrections: new Map(),
    whiteboard: { drawLearnerCorrection: correction => drawn.push(correction.id) },
    isCurrentTafelVisible: () => true,
    addTafelMark: (row, corrections) => marks.push(corrections[0].id),
    showTafelToast: corrections => toasts.push(tafelSummary(corrections))
  };

  app.handleLearnerCorrection({ id: 'r1', kind: 'rewrite', corrected: 'So geht es.', fixes: [] }, { row: {} });
  app.handleLearnerCorrection({ id: 'empty', fixes: [] }, { row: {} });

  assert.deepEqual(drawn, ['r1']);
  assert.deepEqual(marks, ['r1']);
  assert.deepEqual(toasts, ['Besser gesagt']);
});
