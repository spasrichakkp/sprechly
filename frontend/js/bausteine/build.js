/* The baseplate exercise: pick a brick, then the field it belongs in. A placed brick goes back
   to the box with a click. */
import { button, h, snap } from './dom.js';
import { FIELDS, buildPieces, checkBuild, modelFields, plateFields } from './model.js';

const FIELD_NAMES = { vf: 'Vorfeld', lk: 'Verb 1', mf: 'Mittelfeld', rk: 'Verb 2', nf: 'Nachfeld' };

function shuffledKeys(sentence) {
  const keys = buildPieces(sentence).map(piece => piece.key);
  for (let i = keys.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [keys[i], keys[j]] = [keys[j], keys[i]];
  }
  return keys;
}

export const build = {
  renderBuildExercise(chunk, item) {
    const sentence = item.sentence;
    const step = this.step;
    step.pool ??= shuffledKeys(sentence);
    step.placed ??= Object.fromEntries(FIELDS.map(field => [field, []]));
    const done = step.phase === 'done';
    const task = [
      h('p', { class: 'bst-task' }, 'Build the sentence. Pick a brick, then its field.'),
      h('p', { class: 'bst-gloss' }, sentence.gloss)
    ];
    const model = () => snap(window.Bausteine.Baseplate({
      kind: sentence.kind, sentence: sentence.sentence, gloss: sentence.gloss,
      fields: plateFields(sentence, modelFields(sentence))
    }));
    if (done && step.verdict === 'correct') {
      return [...task, snap(this.ownPlate(sentence, { editable: false }))];
    }
    if (done) {
      return [...task,
        step.verdict ? h('p', { class: 'bst-muted' }, 'Your plate') : null,
        step.verdict ? this.ownPlate(sentence, { editable: false }) : null,
        h('p', { class: 'bst-muted' }, 'The usual order'),
        model()];
    }
    const pieces = new Map(buildPieces(sentence).map(piece => [piece.key, piece.brick]));
    const waiting = step.pool.filter(key => !FIELDS.some(field => step.placed[field].includes(key)));
    return [...task,
      h('div', { class: 'bst-options bst-pool', role: 'group', 'aria-label': 'Bricks to place' }, waiting.map(key => {
        const brick = window.Bausteine.Brick({
          ...pieces.get(key), showLabel: false, className: step.selected === key ? 'bst-selected' : '',
          onClick: () => { step.selected = key; this.render(); }
        });
        brick.setAttribute('aria-pressed', String(step.selected === key));
        brick.dataset.key = key;
        return brick;
      })),
      this.ownPlate(sentence, { editable: true }),
      step.note ? h('p', { class: 'bst-feedback', role: 'status' }, step.note) : null,
      h('div', { class: 'bst-actions' },
        button('Check', () => this.checkPlate(sentence), { primary: true, 'data-key': 'check' }),
        button('Show it', () => void this.finishStep('wrong', ['Here is the sentence. The brick comes back tomorrow.']), { 'data-key': 'show' }))
    ];
  },

  /** The learner's plate. Editable: fields take the picked brick, placed bricks go back. */
  ownPlate(sentence, { editable }) {
    const step = this.step;
    const plate = window.Bausteine.Baseplate({
      kind: sentence.kind,
      fields: plateFields(sentence, step.placed, key => ({
        showLabel: false,
        className: step.misplaced?.includes(key) ? 'bst-misplaced' : '',
        onClick: editable ? event => { event.stopPropagation(); this.takeBack(key); } : undefined
      }))
    });
    if (!editable) return plate;
    for (const cell of plate.querySelectorAll('.bs-field:not([data-off])')) {
      const field = cell.dataset.field;
      const place = h('button', {
        type: 'button', class: 'bs-btn bst-place', 'data-key': `place-${field}`, disabled: !step.selected,
        'aria-label': `Place in ${FIELD_NAMES[field]}`,
        onclick: event => { event.stopPropagation(); this.placeBrick(field); }
      }, 'Place here');
      cell.append(place);
      cell.addEventListener('click', () => this.placeBrick(field));
    }
    return plate;
  },

  placeBrick(field) {
    const step = this.step;
    if (!step.selected) return;
    step.placed[field] = [...step.placed[field], step.selected];
    step.landed = step.selected;
    step.selected = null;
    step.misplaced = [];
    step.note = null;
    this.render();
  },

  takeBack(key) {
    const step = this.step;
    for (const field of FIELDS) step.placed[field] = step.placed[field].filter(placed => placed !== key);
    step.misplaced = [];
    step.note = null;
    step.selected = key;
    this.render();
  },

  checkPlate(sentence) {
    const step = this.step;
    const result = checkBuild(sentence, step.placed);
    if (result.verdict === 'incomplete') {
      step.note = result.issue;
      this.render();
      return;
    }
    step.verdict = result.verdict;
    step.misplaced = result.keys;
    // A first broken rule may be repaired before the usual order is shown.
    if (result.verdict === 'wrong' && !step.tries) {
      step.tries = 1;
      step.note = result.issue;
      this.render();
      return;
    }
    const outcome = result.verdict === 'wrong' ? 'wrong' : result.verdict === 'order' || step.tries ? 'helped' : 'correct';
    void this.finishStep(outcome, [result.verdict === 'correct' ? 'The plate holds.' : result.issue]);
  }
};
