/**
 * The Bausteine tab: German chunks as bricks (design system "Bausteine"; its components are
 * js/vendor/bausteine.js, unchanged). Views: a set as a tray, one brick's card, a round of
 * exercises with its summary, a live call in which the bricks are Mira's hidden goals, the
 * learner's sentences as bricks, and the game of swapping a sentence's bricks.
 */
import { installMethods } from './shared/methods.js';
import { fetchBausteine } from './bausteine/api.js';
import { button, h } from './bausteine/dom.js';
import { home } from './bausteine/home.js';
import { round } from './bausteine/round.js';
import { exercises } from './bausteine/exercises.js';
import { build } from './bausteine/build.js';
import { voice } from './bausteine/voice.js';
import { emptyLines, sentences } from './bausteine/sentences.js';
import { swap } from './bausteine/swap.js';

export class MiraBausteine {
  constructor(root, app) {
    this.root = root;
    this.app = app;
    this.data = null; // GET /api/mira/bausteine for the training level
    this.view = 'home';
    this.setId = null;
    this.cardId = null;
    this.round = null;
    this.step = null;
    this.call = null; // the running or just finished brick call
    this.legendOpen = undefined;
    this.lines = emptyLines(); // the sentence view: its lists and what is under way
    this.swapping = null; // the sentence whose bricks are being swapped
    this.watchTimer = null;
    this.talkWindow = null;
  }

  // The tab opens: a running round or call stays, everything else shows fresh data.
  async open() {
    if (this.data && (this.view === 'round' || this.view === 'voice')) return;
    if (!this.data) this.root.replaceChildren(h('p', { class: 'bst-muted' }, 'Loading bricks …'));
    if (await this.load()) this.render();
  }

  /** The sets belong to the training level: a switch starts again from the new level's home. */
  async setLevel() {
    if (!this.data) return;
    this.round = null;
    this.call = null;
    this.view = ['sentences', 'swap'].includes(this.view) ? 'sentences' : 'home';
    this.swapping = null;
    this.setId = null;
    if (await this.load()) this.render();
  }

  /** Fetches the sets; shows the failure and returns false when that is not possible. */
  async load() {
    try {
      if (!window.Bausteine) throw new Error('The Bausteine components did not load.');
      this.data = await fetchBausteine();
      return true;
    } catch (error) {
      console.warn('[Bausteine] Could not load the bricks:', error);
      this.root.replaceChildren(
        h('p', { class: 'bst-error', role: 'alert' }, 'The bricks could not be loaded.'),
        button('Try again', () => void this.open()));
      return false;
    }
  }

  currentSet() {
    return this.data.sets.find(set => set.id === (this.view === 'round' || this.view === 'summary' ? this.round.setId : this.setId))
      || this.data.sets[0];
  }

  chunk(id) {
    for (const set of this.data?.sets || []) {
      const found = set.chunks.find(chunk => chunk.id === id);
      if (found) return found;
    }
    return null;
  }

  chooseSet(id) {
    this.setId = id;
    this.render();
  }

  showHome() {
    this.view = 'home';
    this.round = null;
    this.render();
  }

  showCard(id) {
    const set = this.data.sets.find(item => item.chunks.some(chunk => chunk.id === id));
    if (!set) return;
    this.setId = set.id;
    this.cardId = id;
    this.view = 'card';
    this.round = null;
    this.render();
  }

  /** Rebuilds the current view. Keyboard focus stays on the control with the same data-key;
      on a new view or step it moves to the element marked data-focus. A new page (view, card
      or brick of a round) starts at the top. */
  render() {
    if (!this.data) return;
    const focused = this.root.contains(document.activeElement) ? document.activeElement.dataset?.key : null;
    const page = [this.view, this.cardId, this.round?.index, this.swapping?.item.id].join(':');
    const place = `${page}:${this.step?.phase}`;
    const views = {
      home: this.renderHome, card: this.renderCard, round: this.renderRound, summary: this.renderSummary,
      voice: this.renderVoice, sentences: this.renderSentences, swap: this.renderSwap
    };
    if (this.view !== 'sentences') this.stopWatching();
    // Sentences need no brick set; every other view does.
    const content = this.data.sets.length || this.view === 'sentences' || this.view === 'swap'
      ? views[this.view].call(this)
      : [...this.pageHead(), h('p', { class: 'bst-muted' }, 'There are no brick sets for this level yet.')];
    this.root.replaceChildren(...content.flat().filter(Boolean));
    const newPage = page !== this.shownPage;
    const newPlace = place !== this.shownPlace;
    this.shownPage = page;
    this.shownPlace = place;
    // A hidden tab must not scroll or take the focus from the tab the learner is on.
    if (this.root.offsetParent === null) return;
    if (newPage) {
      this.root.parentElement.scrollTop = 0; // the pane scrolls on wide screens …
      window.scrollTo(0, 0); // … the document on narrow ones
    }
    // A placed brick leaves its control disabled: the focus moves on to the next brick to place.
    const target = (focused && !newPlace && (this.root.querySelector(`[data-key="${focused}"]:not(:disabled)`)
      || this.root.querySelector('.bst-pool [data-key], .bst-pile [data-key]')))
      || (newPlace ? this.root.querySelector('[data-focus]:not(:disabled)') : null);
    target?.focus({ preventScroll: newPage || !newPlace });
  }
}

installMethods(MiraBausteine, home, round, exercises, build, voice, sentences, swap);
