/* The swapping game: a sentence on its baseplates and, strewn below it, the bricks that fit its
   places. A brick is dragged to a place, or picked and then the place; only a brick made for
   a place goes in. */
import { draggable } from './drag.js';
import { button, h, snap } from './dom.js';
import {
  brickAt, choicesAt, compose, fits, isComplete, isOriginal, looseBricks, originalChoice, scattered
} from './sentence-model.js';

const MISFIT = 'That brick does not fit this place.';

export const swap = {
  openSwap(id) {
    const item = Object.values(this.lines.lists).flatMap(list => list.sentences).find(entry => entry.id === id);
    if (!item?.plates) return;
    this.swapping = {
      item, chosen: originalChoice(item.plates), picked: null, focus: null, landed: null, feedback: null
    };
    this.view = 'swap';
    this.render();
  },

  renderSwap() {
    const state = this.swapping;
    const plates = state.item.plates;
    const complete = isComplete(state.chosen);
    const sentence = compose(plates, state.chosen);
    const loose = looseBricks(plates, state.chosen);
    const content = [
      h('div', { class: 'bst-actions' },
        button('Back to sentences', () => this.showSentences(), { 'data-focus': '' }),
        button('Scatter all', () => this.resetSwap(scattered(plates), 'Every swappable brick is loose. Build the sentence.'), { 'data-key': 'scatter' }),
        button('Start over', () => this.resetSwap(originalChoice(plates), null), { 'data-key': 'restart' })),
      h('p', { class: 'bst-task' }, 'Swap the underlined bricks. Drag a loose brick to its place, or pick it and then the place.'),
      this.platesView(plates, index => this.swapPlace(index)),
      h('p', { class: 'bst-muted' }, complete && !isOriginal(plates, state.chosen) ? 'Your sentence' : 'Sentence'),
      h('p', { class: 'bst-sentence', lang: 'de' }, sentence),
      h('div', { class: 'bst-actions' }, button('Listen', () => this.app.speech.speakGerman(sentence), {
        disabled: !complete, 'data-key': 'listen'
      })),
      h('p', { class: 'bst-gloss' }, `Meaning of the original: ${plates.gloss}`),
      h('div', { class: 'bst-dock' },
        h('p', { class: 'bst-feedback', role: 'status' }, state.feedback || 'Pick a brick to see what it means.'),
        h('div', { class: 'bst-pile', role: 'group', 'aria-label': 'Loose bricks', 'data-drop': 'pile' },
          loose.length ? loose.map(brick => this.looseBrick(brick)) : h('span', { class: 'bst-muted' }, 'No loose bricks.')))
    ];
    state.landed = null;
    return content;
  },

  swapPlace(index) {
    const state = this.swapping;
    const plates = state.item.plates;
    if (!choicesAt(plates, index).length) return window.Bausteine.Brick(brickAt(plates, index));
    const wanted = state.picked ? fits(plates, index, state.picked.text) : state.focus === index;
    const text = state.chosen[index];
    let node;
    if (text === null) {
      const { family, fills } = plates.bricks[index];
      const name = [window.Bausteine.FAMILIES[family].name, window.Bausteine.CASES[fills]?.tag].filter(Boolean).join(' · ');
      node = h('button', {
        type: 'button', class: `bst-hole${wanted ? ' bst-fits' : ''}`, 'aria-label': `Empty place: ${name}`,
        onclick: () => this.tapPlace(index)
      }, name);
    } else {
      node = window.Bausteine.Brick(brickAt(plates, index, text, {
        className: `bst-swappable${wanted ? ' bst-fits' : ''}`, onClick: () => this.tapPlace(index)
      }));
      draggable(node, { host: this.root, onDrop: target => this.dragOut(index, target) });
      if (state.landed === index) snap(node);
    }
    node.dataset.drop = String(index);
    node.dataset.key = `place-${index}`;
    return node;
  },

  looseBrick(brick) {
    const state = this.swapping;
    const picked = state.picked?.key === brick.key;
    const node = window.Bausteine.Brick(brickAt(state.item.plates, brick.index, brick.text, {
      className: picked ? 'bst-selected' : '', onClick: () => this.pickLoose(brick)
    }));
    node.setAttribute('aria-pressed', String(picked));
    node.dataset.key = `loose-${brick.key}`;
    draggable(node, { host: this.root, onDrop: target => this.dropLoose(brick, target) });
    const dimmed = state.focus !== null && state.focus !== brick.index;
    return h('span', {
      class: `bst-loose${dimmed ? ' bst-dim' : ''}`, style: `--tilt: ${brick.tilt}deg; --drop: ${brick.drop}px`
    }, node);
  },

  meaningOf(brick) {
    return `${brick.text}: ${brick.original ? 'the word of the original sentence' : brick.gloss || 'no translation'}`;
  },

  pickLoose(brick) {
    const state = this.swapping;
    const again = state.picked?.key === brick.key;
    state.picked = again ? null : brick;
    state.focus = again ? null : brick.index;
    state.feedback = again ? null : this.meaningOf(brick);
    this.render();
  },

  tapPlace(index) {
    const state = this.swapping;
    if (state.picked) {
      this.putBrick(index, state.picked.text);
      return;
    }
    state.focus = state.focus === index ? null : index;
    state.feedback = state.focus === null ? null : 'The bricks that fit this place stay bright.';
    this.render();
  },

  /** Puts a brick into a place made for it; the brick that was there becomes loose. */
  putBrick(index, text) {
    const state = this.swapping;
    const plates = state.item.plates;
    if (!fits(plates, index, text)) {
      state.feedback = MISFIT;
      this.render();
      return;
    }
    const wasComplete = isComplete(state.chosen);
    state.chosen = { ...state.chosen, [index]: text };
    Object.assign(state, { picked: null, focus: null, landed: index });
    const brick = choicesAt(plates, index).find(choice => choice.text === text);
    state.feedback = !wasComplete && isComplete(state.chosen) ? 'Sentence complete.' : this.meaningOf(brick);
    this.render();
  },

  dropLoose(brick, target) {
    const place = target?.dataset.drop;
    if (place === undefined || place === 'pile') return;
    this.putBrick(Number(place), brick.text);
  },

  /** A placed brick dragged onto the loose ones leaves its place empty. */
  dragOut(index, target) {
    if (target?.dataset.drop !== 'pile') return;
    this.resetSwap({ ...this.swapping.chosen, [index]: null }, null);
  },

  resetSwap(chosen, feedback) {
    Object.assign(this.swapping, { chosen, feedback, picked: null, focus: null, landed: null });
    this.render();
  }
};
