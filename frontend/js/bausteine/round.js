/* A round: a handful of due and new bricks, one exercise each. The row of slots above fills
   in brick by brick; the summary shows what changed. */
import { button, h, snap } from './dom.js';
import { brickProps, planRound } from './model.js';
import { sendReview } from './api.js';

export const round = {
  startRound() {
    const set = this.currentSet();
    const plan = planRound(set);
    this.round = {
      setId: set.id, free: plan.free, index: 0,
      items: plan.items.map(item => ({ ...item, before: this.chunk(item.id).state.mastery, outcome: null, saved: true }))
    };
    this.view = 'round';
    this.startStep();
  },

  startStep() {
    const item = this.round.items[this.round.index];
    this.step = { phase: item.meet ? 'meet' : 'ask' };
    this.render();
  },

  roundItem() {
    return this.round.items[this.round.index];
  },

  /** Records how the current exercise ended (once) and shows ``feedback`` with a way on. */
  async finishStep(outcome, feedback) {
    const item = this.roundItem();
    if (this.step.phase === 'done') return;
    // The step keeps what was picked, typed or placed: the finished exercise still shows it.
    Object.assign(this.step, { phase: 'done', feedback });
    item.outcome = outcome;
    this.render();
    try {
      const state = await sendReview(item.id, outcome);
      const chunk = this.chunk(item.id); // gone if the level changed meanwhile
      if (chunk) chunk.state = state;
    } catch (error) {
      console.warn('[Bausteine] The review was not saved:', error);
      item.saved = false;
    }
    if (this.view === 'summary' || (this.view === 'round' && this.roundItem() === item)) this.render();
  },

  nextStep() {
    if (this.round.index + 1 < this.round.items.length) {
      this.round.index += 1;
      this.startStep();
      return;
    }
    this.view = 'summary';
    this.render();
  },

  // One slot per brick: empty until it was answered, then the brick as it stands.
  renderSlots() {
    return h('ol', { class: 'bst-slots', 'aria-label': 'Bricks of this round' }, this.round.items.map((item, index) => {
      const current = index === this.round.index;
      let slot;
      if (item.outcome === null) {
        slot = h('span', { class: 'bst-empty', 'aria-label': current ? 'Current brick' : 'Open slot' }, String(index + 1));
      } else {
        slot = window.Bausteine.Brick(brickProps(this.chunk(item.id), { size: 'sm' }));
        if (current) snap(slot);
      }
      return h('li', { class: current ? 'is-current' : null }, slot);
    }));
  },

  renderRound() {
    const item = this.roundItem();
    const chunk = this.chunk(item.id);
    const head = h('div', { class: 'bst-actions' },
      h('h2', { class: 'bst-title' }, this.round.free ? 'Free round' : 'Round'),
      h('span', { class: 'bst-count' }, `${this.round.index + 1} / ${this.round.items.length}`),
      button('End round', () => this.showHome()));
    if (this.step.phase === 'meet') {
      return [head, this.renderSlots(),
        h('p', { class: 'bst-task' }, 'A new brick. Read it, listen to it, then use it.'),
        this.chunkCard(chunk),
        h('div', { class: 'bst-actions' }, button('Continue', () => { this.step = { phase: 'ask' }; this.render(); }, { primary: true, 'data-focus': '' }))];
    }
    const exercise = { case: this.renderCaseExercise, order: this.renderOrderExercise, build: this.renderBuildExercise, recall: this.renderRecallExercise }[item.type];
    const done = this.step.phase === 'done';
    return [head, this.renderSlots(),
      h('section', { class: 'bst-exercise' }, exercise.call(this, chunk, item)),
      done ? h('div', { class: 'bst-feedback', role: 'status' }, this.step.feedback) : null,
      done && !item.saved ? h('p', { class: 'bst-error', role: 'alert' }, 'This answer was not saved. Check your connection.') : null,
      done ? h('div', { class: 'bst-actions' }, button('Continue', () => this.nextStep(), { primary: true, 'data-focus': '' })) : null];
  },

  renderSummary() {
    const set = this.currentSet();
    const bricks = this.round.items.filter(item => item.outcome !== null).map(item => {
      const chunk = this.chunk(item.id);
      const brick = window.Bausteine.Brick(brickProps(chunk, { onClick: () => this.showCard(chunk.id) }));
      return chunk.state.mastery !== item.before ? snap(brick) : brick;
    });
    const unsaved = this.round.items.filter(item => !item.saved).length;
    return [
      h('h2', { class: 'bst-title' }, 'Round done'),
      h('p', { class: 'bst-muted' }, 'The bricks of this round, filled as they stand now.'),
      window.Bausteine.BrickRow(bricks),
      unsaved ? h('p', { class: 'bst-error', role: 'alert' }, `${unsaved} answers were not saved.`) : null,
      h('div', { class: 'bst-actions' },
        button('Back to set', () => this.showHome(), { primary: true, 'data-focus': '' }),
        button('Talk with Mira', () => this.startVoice(set.goals)))
    ];
  }
};
