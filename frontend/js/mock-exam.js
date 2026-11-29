/**
 * Modelltest: the written telc exam (Leseverstehen, Sprachbausteine, Hörverstehen,
 * Schriftlicher Ausdruck) with new tasks every time, at the learner's level (B1/B2).
 *
 * Every module is open: the learner switches between all Teile at any time. A full paper
 * has one clock (telc's 90 min Lesen + Sprachbausteine, Hören and 30 min Schreiben added
 * up), is handed in once and scored out of 225 (pass 135). A practice paper starts with
 * one Teil, without a clock, and grows with each Teil the learner switches to; only the
 * answered ones are evaluated. Before a full paper starts, the server writes every Teil (POST
 * /api/mira/mock-exam/papers/{id}/sections/{teil}/prepare, four at a time, each checked
 * by a blind solver) and the Hören audio is loaded, so no Teil keeps the learner waiting;
 * keeps the keys and Hören transcripts until it is scored, autosaves answers with a
 * revision, and scores everything on POST /papers/{id}/submit. The paper downloads as a
 * PDF and its Hören texts as MP3s (GET /papers/{id}/export/pdf|audio, see downloads.js).
 */

import { installMethods } from './shared/methods.js';
import { api } from './mock-exam/api.js';
import { home } from './mock-exam/home.js';
import { layout } from './mock-exam/layout.js';
import { paperView } from './mock-exam/paper.js';
import { preparing } from './mock-exam/preparing.js';
import { teile } from './mock-exam/teile.js';
import { hoeren } from './mock-exam/hoeren.js';
import { schreiben } from './mock-exam/schreiben.js';
import { timer } from './mock-exam/timer.js';
import { results } from './mock-exam/results.js';
import { downloads } from './mock-exam/downloads.js';

export const DRAFT_KEY = 'sprechly_mock_exam_draft';

export class MiraMockExam {
  constructor(root, { fetchImpl = null, win = globalThis, level = 'B1', storage = undefined } = {}) {
    this.root = root;
    this.win = win;
    this.fetchImpl = fetchImpl || ((...args) => win.fetch(...args));
    this.storage = storage === undefined ? safeStorage(win) : storage;
    this.level = level === 'B2' ? 'B2' : 'B1';

    this.view = 'home'; // home | preparing | paper | results
    this.paper = null; // the paper as the server sends it (MockPaperView)
    this.current = null; // the Teil on screen
    this.answers = {}; // Teil → { item number: letter } (Schreiben: { task, text })
    this.revisions = {}; // Teil → last revision sent
    this.saveTimers = {};
    this.preparing = new Map(); // Teil → pending prepare request
    this.preparation = null; // the running preparation of the whole paper (preparing.js)
    this.accountProblem = null; // the learner's key was refused while preparing (shown once)
    this.paneView = {}; // Teil → 'material' | 'tasks' on narrow screens
    this.scrolls = {}; // "teil:pane" → scrollTop, so a Teil opens where the learner left it
    this.leitpunkteDone = {}; // Schreiben: Leitpunkte the learner ticked off (this visit only)
    this.onlyWrong = false; // results: show only the wrong answers
    this.downloading = {}; // pdf | audio → a download is being built
    this.downloadNote = ''; // why the last download failed, or that it takes a while
    this.errors = {}; // Teil → message of a failed prepare
    this.history = [];
    this.historyError = ''; // why the saved papers could not be loaded
    this.homeView = 'practice'; // start page: practice | history
    this.historyFilter = 'all'; // all | full | practice
    this.startedAt = null; // ms when the clock of a full paper started
    this.deadline = null;
    this.clockTimer = null;
    this.expiring = false;
    this.submitting = false;
    this.audio = { player: null, playing: null, urls: {}, plays: {}, loaded: new Set(), pending: new Map() };
    this.opened = false;
    this.ready = false;
  }

  /* Draw the start page and bind the events once (called when the app starts; no network). */
  init() {
    if (!this.root || this.ready) return;
    this.ready = true;
    this.bindEvents();
    this.renderHome();
  }

  /* First visit of the tab: resume an unfinished paper, else load the history. */
  async open() {
    this.init();
    if (this.opened) return;
    this.opened = true;
    if (!(await this.resumeDraft())) await this.loadHistory();
  }

  get isRunning() {
    return Boolean(this.paper && this.paper.mode === 'full' && this.paper.status === 'open');
  }

  /* The header switch changed the level: a running full paper keeps its level. */
  async setLevel(level) {
    this.level = level === 'B2' ? 'B2' : 'B1';
    if (this.isRunning) return;
    this.closePaper();
    if (this.opened) await this.loadHistory();
  }

  bindEvents() {
    this.root.addEventListener('click', event => this.handleClick(event));
    this.root.addEventListener('change', event => this.handleChange(event));
    this.root.addEventListener('input', event => this.handleInput(event));
    // Headphones plugged in or out: the Hören speaker picker follows.
    this.win.navigator?.mediaDevices?.addEventListener?.('devicechange', () => void this.refreshSpeaker());
  }

  handleClick(event) {
    const button = event.target.closest?.('[data-action]');
    if (!button || !this.root.contains(button)) return;
    const { action, section, number, value, paper, clip, task } = button.dataset;
    const actions = {
      'start-full': () => this.startPaper('full', []),
      'start-practice': () => this.startPaper('practice', [section]),
      'open-paper': () => this.openPaper(paper),
      home: () => this.goHome(),
      'home-view': () => this.showHomeView(value),
      'history-filter': () => this.filterHistory(value),
      teil: () => this.openSection(section),
      answer: () => this.chooseAnswer(this.current, number, value),
      task: () => this.chooseTask(task),
      play: () => this.playClip(this.current, Number(clip)),
      'play-part': () => this.playPart(this.current),
      stop: () => this.stopClip(),
      submit: () => this.submitCurrent(),
      retry: () => this.openSection(this.current, { retry: true }),
      begin: () => this.beginPaper(),
      pane: () => this.showPane(button.dataset.pane),
      'text-smaller': () => this.changeTextSize(-1),
      'text-larger': () => this.changeTextSize(1),
      focus: () => this.toggleFocus(),
      'prev-teil': () => this.stepTeil(section),
      'next-teil': () => this.stepTeil(section),
      leitpunkt: () => this.toggleLeitpunkt(Number(button.dataset.index)),
      'prepare-retry': () => this.retryPreparing(section),
      download: () => this.download(button.dataset.kind),
      jump: () => this.root.querySelector(`#mx-result-${section}`)?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }),
    };
    actions[action]?.();
  }

  handleChange(event) {
    const select = event.target;
    if (select.matches?.('select[data-number]')) this.chooseAnswer(this.current, select.dataset.number, select.value);
    if (select.matches?.('select[data-action="speaker"]')) void this.chooseHoerenSpeaker(select.value);
    if (select.matches?.('[data-action="only-wrong"]')) {
      this.onlyWrong = select.checked;
      this.root.querySelector('.mx-result-list')?.classList.toggle('is-only-wrong', this.onlyWrong);
    }
  }

  handleInput(event) {
    if (event.target.id === 'mx-editor') this.writeLetter(event.target.value);
  }

  /* Short announcement for screen readers. */
  announce(text) {
    const live = this.root.querySelector('.mx-live');
    if (!live) return;
    live.textContent = '';
    this.win.setTimeout?.(() => { live.textContent = text; }, 30);
  }

  readDraft() {
    try {
      return JSON.parse(this.storage?.getItem(DRAFT_KEY) || 'null');
    } catch (_) {
      return null;
    }
  }

  storeDraft() {
    if (!this.paper || this.paper.status !== 'open') return this.clearDraft();
    try {
      this.storage?.setItem(DRAFT_KEY, JSON.stringify({
        paperId: this.paper.id, current: this.current, startedAt: this.startedAt,
        answers: this.answers, revisions: this.revisions,
      }));
    } catch (_) { /* storage full or blocked: the server autosave still has the answers */ }
    return undefined;
  }

  clearDraft() {
    try { this.storage?.removeItem(DRAFT_KEY); } catch (_) { /* blocked */ }
  }
}

function safeStorage(win) {
  try {
    return win.localStorage || null;
  } catch (_) {
    return null;
  }
}

installMethods(MiraMockExam, api, home, layout, paperView, preparing, teile, hoeren, schreiben, timer, results, downloads);
