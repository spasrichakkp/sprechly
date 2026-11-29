/* Three exercises: snap the noun that fits the notch, choose the word order a brick demands,
   and type a chunk from its meaning. The correction is the brick itself: a tab that does not
   fit its notch, or the order the label names. */
import { button, german, h, snap } from './dom.js';
import { brickProps, caseOptions, checkRecall, clauseOptions, completion, maskText } from './model.js';

const CASE_NAMES = { A: 'Akkusativ', D: 'Dativ', G: 'Genitiv' };

export const exercises = {
  renderCaseExercise(chunk) {
    this.step.options ??= caseOptions(chunk);
    const { options, picked } = this.step;
    const task = [
      h('p', { class: 'bst-task' }, 'Which noun phrase fits this brick?'),
      h('p', { class: 'bst-gloss' }, chunk.gloss)
    ];
    if (picked === undefined) {
      return [...task,
        window.Bausteine.Brick(brickProps(chunk, { needs: [], order: undefined, showLabel: false, couplings: false })),
        h('div', { class: 'bst-options' }, options.map(option => window.Bausteine.Brick({
          text: option.text, family: 'nomen', showLabel: false, couplings: false,
          onClick: () => this.pickCase(chunk, option)
        })))];
    }
    const demanded = chunk.needs[0];
    // BrickRow couples the two only when the tab matches the notch.
    const row = fitting => window.Bausteine.BrickRow([
      brickProps(chunk, { needs: [demanded] }),
      { text: fitting.text, family: 'nomen', fills: fitting.fills }
    ]);
    if (picked.fits) return [...task, snap(row(picked))];
    return [...task, row(picked),
      h('p', { class: 'bst-muted' }, 'The tab does not fit the notch. This one does:'),
      snap(row(options.find(option => option.fits))),
      window.Bausteine.Coupling({ kase: demanded })];
  },

  pickCase(chunk, option) {
    this.step.picked = option;
    const name = CASE_NAMES[chunk.needs[0]];
    void this.finishStep(option.fits ? 'correct' : 'wrong',
      option.fits ? [`It fits: ${name}.`] : [german(chunk.text), ` takes the ${name}.`]);
  },

  renderOrderExercise(chunk) {
    this.step.options ??= clauseOptions(chunk);
    const { options, picked } = this.step;
    const answered = picked !== undefined;
    const right = options.find(option => option.fits);
    return [
      h('p', { class: 'bst-task' }, 'What can follow this brick?'),
      h('p', { class: 'bst-gloss' }, chunk.gloss),
      window.Bausteine.Brick(answered ? brickProps(chunk) : brickProps(chunk, { needs: [], order: undefined, showLabel: false, couplings: false })),
      h('div', { class: 'bst-options' }, options.map(option => button(german(`… ${option.text}`), () => this.pickOrder(option), {
        disabled: answered, 'data-verdict': answered && (option.fits ? 'fits' : option === picked ? 'misfit' : null)
      }))),
      answered ? h('p', { class: 'bst-sentence', lang: 'de' }, completion(chunk, right.text)) : null
    ];
  },

  pickOrder(option) {
    this.step.picked = option;
    void this.finishStep(option.fits ? 'correct' : 'wrong',
      [option.fits ? 'That is the order.' : 'Not this order. The marked one is right.']);
  },

  renderRecallExercise(chunk) {
    const step = this.step;
    const done = step.phase === 'done';
    // The masked brick keeps its notch and studs: the case and the word count are the clue.
    const brick = window.Bausteine.Brick(brickProps(chunk, { text: done ? chunk.text : maskText(chunk.text, step.hint) }));
    const input = h('input', {
      type: 'text', class: 'bst-input', lang: 'de', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false',
      'aria-label': 'The German chunk', 'data-focus': !done, 'data-key': 'answer', disabled: done,
      oninput: event => { step.answer = event.target.value; }
    });
    input.value = step.answer || '';
    return [
      h('p', { class: 'bst-task' }, 'Type the German chunk.'),
      h('p', { class: 'bst-gloss' }, chunk.gloss),
      done ? snap(brick) : brick,
      step.hint && !done ? h('p', { class: 'bst-sentence', lang: 'de' }, chunk.example.replace(/\[\[[^\]]+\]\]/g, '…')) : null,
      h('form', { class: 'bst-answer', onsubmit: event => { event.preventDefault(); this.checkTyped(chunk); } },
        input,
        done ? null : h('button', { type: 'submit', class: 'bs-btn bs-btn-primary' }, 'Check'),
        done || step.hint ? null : button('Hint', () => { step.hint = true; this.render(); }),
        done ? null : button('Show it', () => void this.finishStep('wrong', ['Here it is. It comes back tomorrow.']))),
      step.note && !done ? h('p', { class: 'bst-feedback', role: 'status' }, step.note) : null
    ];
  },

  checkTyped(chunk) {
    const step = this.step;
    const { verdict, reason, token } = checkRecall(step.answer, chunk);
    if (verdict === 'empty') return;
    if (verdict === 'correct') {
      const helped = step.hint || step.tries;
      const note = reason === 'umlaut' ? `Right. Written with umlaut: ${token}.` : 'Right.';
      void this.finishStep(helped ? 'helped' : 'correct', [note]);
      return;
    }
    // One near miss or wrong answer may be corrected before the brick is shown.
    if (step.tries) {
      void this.finishStep('wrong', ['Not yet. Compare it with the brick; it comes back tomorrow.']);
      return;
    }
    step.tries = 1;
    step.note = verdict === 'close'
      ? `Close. Look at “${token}” (${reason === 'case' ? 'capital letter' : reason}) and check again.`
      : 'Not yet. Try once more, or take the hint.';
    this.render();
  }
};
