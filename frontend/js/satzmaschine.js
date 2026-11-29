/**
 * Satzmaschine: an X-ray reader for German texts. Paste a text, then hover any word for its
 * translation, case and base form; click or drag across words to pin them and see the
 * grammar of the selection; switch lenses to colour the cases, TeKaMoLo or the Satzklammer.
 *
 * Texts of up to ~15,000 words: the server splits the text at once (POST
 * /api/mira/satzmaschine/prepare) and the loader fetches readings for the sentences being
 * read (POST /api/mira/satzmaschine/analyze, cached per sentence); a text with up to 2,000 new
 * words is analysed completely on its own. The rest runs in the browser. The KI-Tutor asks
 * Mira about a selection (POST /api/mira/satzmaschine/explain). Samples need no server call.
 */

import { SAMPLE_PARAGRAPHS } from './satzmaschine/samples.js';
import { installMethods } from './shared/methods.js';
import { AUTO_ANALYSE_WORDS, inputView } from './satzmaschine/input-view.js';
import { readerView } from './satzmaschine/reader-view.js';
import { inspector } from './satzmaschine/inspector.js';
import { selection } from './satzmaschine/selection.js';
import { tutor } from './satzmaschine/tutor.js';
import { loader } from './satzmaschine/loader.js';

export class MiraSatzmaschine {
  constructor(root, { fetchImpl = null, samples = SAMPLE_PARAGRAPHS, win = globalThis, autoAnalyseWords = AUTO_ANALYSE_WORDS } = {}) {
    this.root = root;
    this.autoAnalyseWords = autoAnalyseWords; // up to this many new words: analyse the whole text at once
    this.win = win;
    this.fetchImpl = fetchImpl || ((...args) => win.fetch(...args));
    this.samples = samples;

    this.paragraph = null; // the analysed text: { text, sentences: [...] } as the server sends it
    this.reading = null; // buildReading(paragraph): tokens laid over the sentence texts
    this.selection = []; // pinned token ids (one contiguous range inside one sentence)
    this.anchorId = null; // where the pinned range started
    this.focusId = null; // the token with the text's single tab stop
    this.activeSentenceId = null;
    this.drag = null; // a drag-to-mark in progress: { anchorId, pointerId }
    this.lens = 'clean'; // clean | cases | tekamolo | verbs
    this.interlinear = false;
    this.concept = 'ALL';
    this.tutorRequest = 0;
    this.shownSelection = new Set(); // token ids drawn as selected (only these get updated)
    this.mateIds = []; // token ids drawn as the hovered word's block
    this.highlightedSentence = null;
    this.selectWhenReady = null; // sentence to mark once its reading arrives ("+ Eigener Satz")
    // Loader state (see satzmaschine/loader.js).
    this.loadGeneration = 0;
    this.inflight = 0;
    this.visible = new Set();
    this.loadAll = false;
    this.loadStopped = '';
    this.retries = new Map();
    this.observer = null;
    this.dialogReturn = null;
    this.loading = false;
    this.ready = false;
  }

  /* Draw the input view and bind the events once (called when the app starts). */
  init() {
    if (!this.root || this.ready) return;
    this.ready = true;
    this.renderShell();
    this.bindEvents();
  }

  get doc() {
    return this.root.ownerDocument;
  }

  bindEvents() {
    const root = this.root;
    root.addEventListener('click', event => this.handleClick(event));
    root.addEventListener('input', event => this.handleInput(event));
    root.addEventListener('change', event => {
      if (event.target.id === 'sm-file') this.loadFile(event.target);
    });
    root.addEventListener('keydown', event => this.handleKeydown(event));
    root.addEventListener('pointerdown', event => this.handlePointerDown(event));
    root.addEventListener('pointermove', event => this.handlePointerMove(event));
    root.addEventListener('pointerover', event => this.handlePointerOver(event));
    root.addEventListener('pointerout', event => this.handlePointerOut(event));
    root.addEventListener('pointercancel', () => this.handlePointerCancel());
    root.addEventListener('focusin', event => {
      const token = this.tokenFrom(event.target);
      if (token && !this.selection.length) this.showFocus(token);
    });
    // A drag may end outside the text.
    this.doc.addEventListener('pointerup', event => this.handlePointerUp(event));
  }

  handleClick(event) {
    if (event.target.id === 'sm-add') {
      this.closeAddDialog(); // click on the backdrop
      return;
    }
    const button = event.target.closest('[data-action]');
    if (!button || !this.root.contains(button)) return;
    const { action, sample, sentence, chunk, lens, concept } = button.dataset;
    const actions = {
      analyze: () => this.analyzeInput(),
      sample: () => this.loadSample(sample),
      'new-text': () => this.showView('input'),
      lens: () => this.setLens(lens),
      interlinear: () => this.toggleInterlinear(button),
      concept: () => this.setConcept(concept),
      clear: () => this.clearSelection(),
      'select-sentence': () => this.selectSentence(sentence),
      'select-chunk': () => this.selectChunk(sentence, chunk),
      speak: () => this.speak(),
      tutor: () => this.askTutor(),
      'close-tutor': () => this.hideTutor(),
      'open-add': () => this.openAddDialog(),
      'close-add': () => this.closeAddDialog(),
      'submit-add': () => this.submitAddDialog(),
      'open-file': () => this.openFilePicker(),
      'load-all': () => this.toggleLoadAll(),
      'retry-failed': () => this.retryFailed(),
    };
    actions[action]?.();
  }

  handleKeydown(event) {
    const dialogOpen = this.root.querySelector('#sm-add')?.hidden === false;
    if (dialogOpen) {
      if (event.key === 'Escape') {
        event.preventDefault();
        this.closeAddDialog();
      } else if (event.target.id === 'sm-add-text' && event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        this.submitAddDialog();
      }
      return;
    }
    if (event.target.id === 'sm-text' && event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      this.analyzeInput();
      return;
    }
    const token = this.tokenFrom(event.target);
    if (token) {
      if (event.key === 'Escape' && this.selection.length) {
        event.preventDefault();
        this.clearSelection();
        return;
      }
      this.handleTokenKey(event, token);
      return;
    }
    if (event.key === 'Escape' && this.selection.length) {
      event.preventDefault();
      this.clearSelection();
    }
  }

  /* Short announcement for screen readers. */
  announce(text) {
    const live = this.root.querySelector('.sm-live');
    if (!live) return;
    live.textContent = '';
    this.win.setTimeout?.(() => { live.textContent = text; }, 30);
  }

  reducedMotion() {
    return Boolean(this.win.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  }
}

installMethods(MiraSatzmaschine, inputView, readerView, inspector, selection, tutor, loader);
