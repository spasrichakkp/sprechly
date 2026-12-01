/* Sentences as bricks: type one, have some written, or watch the sentences Mira corrects in
   your talks arrive. While this view is open it asks for new Tafel corrections, so a talk in a
   second window fills it. Each sentence stands on its baseplates. */
import {
  collectSentences, fetchSentences, removeSentence, sendTypedSentence, splitSentence, writeSentences
} from './api.js';
import { button, german, h, snap } from './dom.js';
import { brickAt, kindLabel, listSignature, swappable } from './sentence-model.js';

export const GENERATE_COUNT = 10;
const PER_REQUEST = 5; // the server writes at most five at once
const MAX_REQUESTS = 4; // a reply can hold fewer usable sentences than asked for
export const WATCH_MS = 5000;
const PAUSE_AFTER_ERROR_MS = 60000;
const SOURCES = [['tafel', 'From your talks'], ['generated', 'Generated'], ['typed', 'Typed']];
const EMPTY = {
  tafel: 'Nothing yet. Every sentence Mira corrects on the Tafel appears here.',
  generated: 'No generated sentences yet.',
  typed: 'No typed sentences yet.'
};
const SECOND_WINDOW = '/?tab=conversation';

export const emptyLines = () => ({
  source: 'tafel', lists: {}, fresh: new Set(), notes: {}, draft: '',
  typing: false, writing: false, written: 0, collecting: false, splitting: null, pausedUntil: 0
});

const note = text => (text ? h('p', { class: 'bst-error', role: 'alert' }, text) : null);

export const sentences = {
  showSentences() {
    this.view = 'sentences';
    this.round = null;
    this.swapping = null;
    this.render();
  },

  renderSentences() {
    const lines = this.lines;
    this.typedInput = h('input', {
      class: 'bst-input', type: 'text', lang: 'de', maxlength: '300', autocomplete: 'off', spellcheck: 'false',
      placeholder: 'Type a German sentence', 'aria-label': 'Your German sentence', 'data-key': 'typed',
      oninput: event => { lines.draft = event.target.value; }
    });
    this.typedInput.value = lines.draft;
    this.makerNode = h('div', { class: 'bst-maker-more' });
    this.listNode = h('section', { class: 'bst-lines', 'aria-label': 'Your sentences' });
    const form = h('form', {
      class: 'bst-answer', onsubmit: event => { event.preventDefault(); void this.buildTyped(); }
    }, this.typedInput, h('button', { type: 'submit', class: 'bs-btn bs-btn-primary', 'data-key': 'build-typed' }, 'Build bricks'));
    this.paintSentences();
    this.watchSentences();
    return [
      ...this.pageHead(),
      h('section', { class: 'bst-maker' }, h('h3', { class: 'bst-title' }, 'Make bricks'), form, this.makerNode),
      this.listNode
    ];
  },

  /** Redraws what changes, leaving the input the learner may be typing in. */
  paintSentences() {
    if (this.view !== 'sentences') return;
    const focused = this.root.contains(document.activeElement) ? document.activeElement.dataset?.key : null;
    this.makerNode.replaceChildren(...this.makerParts().filter(Boolean));
    this.listNode.replaceChildren(...this.listParts().filter(Boolean));
    if (focused) this.root.querySelector(`[data-key="${focused}"]:not(:disabled)`)?.focus({ preventScroll: true });
  },

  makerParts() {
    const lines = this.lines;
    const topic = this.data.sets.length ? this.currentSet() : null;
    const hasGenerated = Boolean(lines.lists.generated?.sentences.length);
    let label = hasGenerated ? 'Regenerate more sentences' : `Generate ${GENERATE_COUNT} sentences`;
    if (lines.writing) label = `Writing sentences … ${lines.written} of ${GENERATE_COUNT} ready`;
    return [
      lines.typing ? h('p', { class: 'bst-muted', role: 'status' }, 'Building the bricks …') : null,
      note(lines.notes.typed),
      topic ? h('div', { class: 'bst-sets', role: 'group', 'aria-label': 'Topic of the new sentences' },
        this.data.sets.map(set => button(german(set.title), () => { this.setId = set.id; this.paintSentences(); }, {
          'aria-pressed': String(set.id === topic.id), 'data-key': `topic-${set.id}`
        }))) : null,
      topic ? h('div', { class: 'bst-actions' }, button(label, () => void this.generateSentences(), {
        primary: true, disabled: lines.writing, 'data-key': 'generate'
      })) : null,
      note(lines.notes.write)
    ];
  },

  listParts() {
    const lines = this.lines;
    const list = lines.lists[lines.source];
    const waiting = lines.lists.tafel?.pending;
    const filters = h('div', { class: 'bst-sets', role: 'group', 'aria-label': 'Where the sentences come from' },
      SOURCES.map(([source, name]) => button(source === 'tafel' && waiting ? `${name} · ${waiting} waiting` : name,
        () => this.chooseSource(source), { 'aria-pressed': String(source === lines.source), 'data-key': `source-${source}` })));
    return [
      filters,
      ...(lines.source === 'tafel' ? this.tafelParts() : []),
      note(lines.notes.load),
      note(lines.notes.change),
      !list && !lines.notes.load ? h('p', { class: 'bst-muted' }, 'Loading sentences …') : null,
      list && !list.sentences.length ? h('p', { class: 'bst-muted' }, EMPTY[lines.source]) : null,
      ...(list?.sentences || []).map(item => this.sentenceCard(item))
    ];
  },

  tafelParts() {
    const lines = this.lines;
    const earlier = lines.lists.tafel?.earlier;
    return [
      h('p', { class: 'bst-muted' },
        'Talk with Mira in another window: while this view is open, the sentences she corrects arrive here.'),
      h('div', { class: 'bst-actions' },
        button('Talk in a second window', () => this.openSecondWindow(), { 'data-key': 'second-window' }),
        earlier ? button(`Bring in earlier sentences (${earlier})`, () => void this.collectCorrections(true), {
          disabled: lines.collecting, 'data-key': 'earlier'
        }) : null),
      lines.collecting ? h('p', { class: 'bst-muted', role: 'status' }, 'Turning corrected sentences into bricks …') : null,
      note(lines.notes.window),
      note(lines.notes.collect),
      lines.notes.collect ? h('div', { class: 'bst-actions' }, button('Try again', () => {
        lines.pausedUntil = 0;
        void this.collectCorrections();
      }, { 'data-key': 'collect-again' })) : null
    ];
  },

  sentenceCard(item) {
    const plates = item.plates;
    const busy = this.lines.splitting === item.id;
    const card = h('article', { class: 'bst-line' },
      item.original ? h('p', { class: 'bst-muted' }, item.source === 'typed' ? 'You typed: ' : 'You said: ', german(item.original)) : null,
      h('p', { class: 'bst-sentence', lang: 'de' }, item.sentence),
      plates ? h('p', { class: 'bst-gloss' }, plates.gloss) : null,
      plates
        ? this.platesView(plates, index => window.Bausteine.Brick(brickAt(plates, index, undefined, { size: 'sm' })))
        : h('p', { class: 'bst-muted' }, 'This sentence could not be split into bricks.'),
      plates?.doubted
        ? h('p', { class: 'bst-error' }, 'The proofreader doubts this sentence. Check it before you learn it.') : null,
      plates && !plates.checked
        ? h('p', { class: 'bst-muted' }, 'Not proofread: the second model could not check it, so no swaps are offered.') : null,
      h('div', { class: 'bst-actions' },
        plates && swappable(plates).length ? button('Swap bricks', () => this.openSwap(item.id), {
          primary: true, 'data-key': `swap-${item.id}`
        }) : null,
        !plates?.checked ? button(busy ? 'Trying …' : 'Try again', () => void this.splitAgain(item.id), {
          disabled: this.lines.splitting !== null, 'data-key': `split-${item.id}`
        }) : null,
        button('Listen', () => this.app.speech.speakGerman(item.sentence), { 'data-key': `listen-${item.id}` }),
        button('Remove', () => void this.dropSentence(item.id), { 'data-key': `remove-${item.id}` })));
    return this.lines.fresh.delete(item.id) ? snap(card) : card;
  },

  /** The baseplates of a sentence; ``brickNode`` draws the brick of one place. A connector in
      position 0 stands before its plate, which has no field for it. */
  platesView(plates, brickNode) {
    return plates.clauses.map(clause => {
      const fields = Object.fromEntries(Object.entries(clause.fields)
        .filter(([name]) => name !== 'p0')
        .map(([name, indexes]) => [name, indexes.map(brickNode)]));
      const plate = window.Bausteine.Baseplate({ kind: clause.kind, kindLabel: kindLabel(plates, clause), fields });
      if (!clause.fields.p0.length) return plate;
      return h('div', { class: 'bst-clause' },
        h('div', { class: 'bst-zero' }, h('span', { class: 'bs-plate-kind' }, 'Position 0'), clause.fields.p0.map(brickNode)),
        plate);
    });
  },

  chooseSource(source) {
    this.lines.source = source;
    delete this.lines.notes.change;
    this.paintSentences();
    void this.refreshSentences(source);
  },

  watchSentences() {
    this.stopWatching();
    for (const source of new Set([this.lines.source, 'generated', 'tafel'])) void this.refreshSentences(source);
    this.watchTimer = setInterval(() => {
      // Only while someone can see it: a hidden window or another tab asks for nothing.
      if (document.hidden || this.root.offsetParent === null) return;
      void this.refreshSentences('tafel');
    }, WATCH_MS);
  },

  stopWatching() {
    clearInterval(this.watchTimer);
    this.watchTimer = null;
  },

  async refreshSentences(source) {
    try {
      this.takeList(source, await fetchSentences(source));
    } catch (error) {
      console.warn('[Bausteine] Could not load the sentences:', error);
      this.lines.notes.load = 'The sentences could not be loaded.';
      this.paintSentences();
      return;
    }
    if (source === 'tafel') await this.collectCorrections();
  },

  /** Stores a source's list and repaints when it shows something new. */
  takeList(source, list) {
    const before = this.lines.lists[source];
    const failed = Boolean(this.lines.notes.load);
    delete this.lines.notes.load;
    if (before && !failed && listSignature(before) === listSignature(list)) return;
    if (before) {
      const known = new Set(before.sentences.map(item => item.id));
      for (const item of list.sentences) if (!known.has(item.id)) this.lines.fresh.add(item.id);
    }
    this.lines.lists[source] = list;
    this.paintSentences();
  },

  /** Asks the server to turn the next corrected Tafel sentences into bricks. */
  async collectCorrections(earlier = false) {
    const lines = this.lines;
    const waiting = lines.lists.tafel?.[earlier ? 'earlier' : 'pending'];
    if (lines.collecting || !waiting || (!earlier && Date.now() < lines.pausedUntil)) return;
    lines.collecting = true;
    delete lines.notes.collect;
    this.paintSentences();
    try {
      this.takeList('tafel', await collectSentences(earlier));
    } catch (error) {
      console.warn('[Bausteine] Could not collect the corrected sentences:', error);
      // A missing key or an unreachable model: do not ask again every few seconds.
      lines.pausedUntil = Date.now() + PAUSE_AFTER_ERROR_MS;
      lines.notes.collect = error.detail || 'The corrected sentences could not be built.';
    }
    lines.collecting = false;
    this.paintSentences();
  },

  async buildTyped() {
    const lines = this.lines;
    const text = lines.draft.trim();
    if (!text || lines.typing) return;
    lines.typing = true;
    delete lines.notes.typed;
    this.paintSentences();
    try {
      await sendTypedSentence(text);
      if (lines.draft.trim() === text) {
        lines.draft = '';
        if (this.typedInput) this.typedInput.value = '';
      }
      lines.source = 'typed';
      await this.refreshSentences('typed');
    } catch (error) {
      console.warn('[Bausteine] Could not build the typed sentence:', error);
      lines.notes.typed = error.detail || 'The sentence could not be built.';
    }
    lines.typing = false;
    this.paintSentences();
  },

  async generateSentences() {
    const lines = this.lines;
    if (lines.writing) return;
    const topic = this.currentSet().id;
    Object.assign(lines, { writing: true, written: 0, source: 'generated' });
    delete lines.notes.write;
    this.paintSentences();
    try {
      for (let request = 0; request < MAX_REQUESTS && lines.written < GENERATE_COUNT; request += 1) {
        const added = await writeSentences(topic, Math.min(PER_REQUEST, GENERATE_COUNT - lines.written));
        lines.written += added.length;
        await this.refreshSentences('generated');
        this.paintSentences();
      }
      if (lines.written < GENERATE_COUNT) {
        lines.notes.write = `${lines.written} of ${GENERATE_COUNT} sentences passed the checks. Generate again for more.`;
      }
    } catch (error) {
      console.warn('[Bausteine] Could not write sentences:', error);
      lines.notes.write = error.detail || 'No sentences could be written.';
    }
    lines.writing = false;
    this.paintSentences();
  },

  async splitAgain(id) {
    const lines = this.lines;
    if (lines.splitting !== null) return;
    lines.splitting = id;
    delete lines.notes.change;
    this.paintSentences();
    let updated = null;
    try {
      updated = await splitSentence(id);
    } catch (error) {
      console.warn('[Bausteine] Could not split the sentence:', error);
      lines.notes.change = error.detail || 'The sentence could not be split.';
    }
    lines.splitting = null;
    if (updated) {
      for (const list of Object.values(lines.lists)) {
        list.sentences = list.sentences.map(item => (item.id === id ? updated : item));
      }
    }
    this.paintSentences();
  },

  async dropSentence(id) {
    delete this.lines.notes.change;
    try {
      await removeSentence(id);
      for (const list of Object.values(this.lines.lists)) list.sentences = list.sentences.filter(item => item.id !== id);
    } catch (error) {
      console.warn('[Bausteine] Could not remove the sentence:', error);
      this.lines.notes.change = error.detail || 'The sentence could not be removed.';
    }
    this.paintSentences();
  },

  openSecondWindow() {
    // A window already open is only brought forward: loading it again would end its call.
    if (!this.talkWindow || this.talkWindow.closed) {
      this.talkWindow = window.open(SECOND_WINDOW, '_blank', 'popup,width=560,height=860');
    }
    this.talkWindow?.focus();
    this.lines.notes.window = this.talkWindow ? null
      : 'The browser blocked the window. Open Sprechly in a second window yourself.';
    this.paintSentences();
  }
};
