/* Satzmaschine loader: a long text (up to ~15,000 words) is shown at once and analysed
   piece by piece. Cached sentences are fetched right away (no model call, 50 per request).
   A text with up to AUTO_ANALYSE_WORDS new words is analysed completely on its own; in a
   longer one new sentences are analysed only when they come near the screen, or all of them
   after "Alle analysieren", so a learner pays (own OpenRouter key) for what they read.
   Two requests at a time. Failed sentences can be sent again ("Erneut versuchen"). */

import { escapeHTML } from '../shared/html.js';
import { applyReading, newWordCount, progressOf, sentenceOf } from './model.js';
import { AUTO_ANALYSE_WORDS, MAX_SENTENCE_CHARS } from './input-view.js';

export const CACHED_BATCH = 50;
export const FRESH_BATCH = 6; // the server allows 8 new sentences per request
export const PARALLEL_REQUESTS = 2;
export const SETTLE_MS = 500; // a sentence must stay on screen this long (fast scrolling costs nothing)

export const loader = {
  /* A new text is on the reader: forget old requests, watch the pending sentences. */
  startLoading() {
    this.loadGeneration = (this.loadGeneration || 0) + 1;
    this.inflight = 0;
    this.visible = new Set();
    this.loadAll = newWordCount(this.reading) <= (this.autoAnalyseWords ?? AUTO_ANALYSE_WORDS);
    this.loadStopped = '';
    this.retries = new Map();
    this.observer?.disconnect();
    this.observer = null;
    const Observer = this.win.IntersectionObserver;
    if (Observer) {
      this.observer = new Observer(entries => this.handleVisibility(entries), { rootMargin: '150px 0px' });
      for (const element of this.root.querySelectorAll('.sm-sent.is-pending')) this.observer.observe(element);
    }
    this.renderProgress();
    this.pump();
  },

  handleVisibility(entries) {
    for (const entry of entries) {
      const id = entry.target.dataset.sentence;
      if (entry.isIntersecting) this.visible.add(id);
      else this.visible.delete(id);
    }
    // Wait until scrolling settles; only what is still on screen then gets analysed.
    this.win.clearTimeout?.(this.settleTimer);
    this.settleTimer = this.win.setTimeout ? this.win.setTimeout(() => this.pump(), SETTLE_MS) : this.pump();
  },

  /* Watch a sentence element that is (still) waiting for its reading. */
  observeSentence(id) {
    const element = this.root.querySelector(`#sm-s-${id}`);
    if (element && this.observer) this.observer.observe(element);
  },

  /* The next batch: cached sentences first, then new ones on screen, then (after "Alle
     analysieren") the rest in reading order. */
  nextBatch() {
    // A text already on its way is not sent again (repeated sentences cost one call).
    const busy = new Set(this.reading.sentences.filter(sentence => sentence.loading).map(sentence => sentence.text));
    const waiting = this.reading.sentences.filter(sentence => sentence.status === 'pending' && !sentence.loading && !busy.has(sentence.text));
    const unique = (list, size) => {
      const seen = new Set();
      return list.filter(sentence => !seen.has(sentence.text) && seen.add(sentence.text)).slice(0, size);
    };
    const cached = waiting.filter(sentence => sentence.cached);
    if (cached.length) return unique(cached, CACHED_BATCH);
    if (this.loadStopped) return [];
    const onScreen = waiting.filter(sentence => this.visible.has(sentence.id));
    if (onScreen.length) return unique(onScreen, FRESH_BATCH);
    return this.loadAll ? unique(waiting, FRESH_BATCH) : [];
  },

  /* Pending sentences with the same text as one that just got its reading. */
  twinsOf(sentence) {
    return this.reading.sentences.filter(other => other !== sentence && other.status === 'pending' && !other.loading && other.text === sentence.text);
  },

  pump() {
    if (!this.reading) return;
    while (this.inflight < PARALLEL_REQUESTS) {
      const batch = this.nextBatch();
      if (!batch.length) break;
      this.loadBatch(batch);
    }
    this.renderProgress();
  },

  async loadBatch(batch) {
    const generation = this.loadGeneration;
    this.inflight += 1;
    for (const sentence of batch) {
      sentence.loading = true;
      this.root.querySelector(`#sm-s-${sentence.id}`)?.classList.add('is-loading');
    }
    let results = null;
    let failure = '';
    try {
      const resp = await this.fetchImpl('/api/mira/satzmaschine/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sentences: batch.map(sentence => sentence.text) }),
      });
      const body = await resp.json().catch(() => ({}));
      if (resp.ok && Array.isArray(body.sentences) && body.sentences.length === batch.length) {
        results = body;
      } else {
        failure = typeof body.detail === 'string' ? body.detail : 'Die Analyse ist gerade nicht erreichbar.';
      }
    } catch (err) {
      console.warn('[Satzmaschine] Batch failed:', err);
      failure = 'Keine Verbindung zum Server.';
    }
    if (generation !== this.loadGeneration) return; // a new text replaced this one
    this.inflight -= 1;
    if (results) {
      if (results.key_missing) this.loadStopped = results.sentences.find(item => item.error)?.error || 'Kein OpenRouter-Schlüssel.';
      batch.forEach((sentence, index) => {
        sentence.loading = false;
        const data = results.sentences[index];
        // Without a key the sentence stays pending (it would work once a key is saved).
        if (results.key_missing && data.error) {
          this.root.querySelector(`#sm-s-${sentence.id}`)?.classList.remove('is-loading');
          return;
        }
        for (const target of [sentence, ...this.twinsOf(sentence)]) {
          applyReading(this.reading, target.id, data);
          this.refreshSentence(target.id);
        }
      });
    } else {
      for (const sentence of batch) this.retryLater(sentence, failure);
    }
    this.afterBatch();
    this.pump();
  },

  /* A failed request: try each sentence once more, then show the error on it. */
  retryLater(sentence, failure) {
    sentence.loading = false;
    const tries = (this.retries.get(sentence.id) || 0) + 1;
    this.retries.set(sentence.id, tries);
    if (tries < 2) {
      this.root.querySelector(`#sm-s-${sentence.id}`)?.classList.remove('is-loading');
      return;
    }
    applyReading(this.reading, sentence.id, { error: failure });
    this.refreshSentence(sentence.id);
  },

  afterBatch() {
    this.renderConcepts();
    if (this.focusId == null) {
      const first = this.reading.sentences.find(sentence => sentence.tokenIds.length);
      if (first) {
        this.focusId = first.tokenIds[0];
        this.root.querySelector(`#sm-t-${this.focusId}`)?.setAttribute('tabindex', '0');
        if (!this.selection.length) this.showFocus(this.reading.tokens.get(this.focusId));
      }
    }
    const wanted = sentenceOf(this.reading, this.selectWhenReady);
    if (wanted && wanted.status !== 'pending') {
      this.selectWhenReady = null;
      if (wanted.status === 'ready') this.selectSentence(wanted.id);
    }
  },

  toggleLoadAll() {
    this.loadAll = !this.loadAll;
    this.pump();
  },

  /* Sentences that failed (model or connection error) are sent once more, then all of the
     text's pending sentences follow. Sentences the server refuses as too long stay failed. */
  failedSentences() {
    return (this.reading?.sentences || []).filter(sentence => sentence.status === 'error' && sentence.text.length <= MAX_SENTENCE_CHARS);
  },

  retryFailed() {
    if (!this.reading || this.loadStopped) return;
    for (const sentence of this.failedSentences()) {
      this.retries.delete(sentence.id);
      applyReading(this.reading, sentence.id, { error: null });
      this.refreshSentence(sentence.id); // pending again: watched by the loader
    }
    this.loadAll = true;
    this.pump();
  },

  renderProgress() {
    const box = this.root.querySelector('#sm-progress');
    if (!box || !this.reading) return;
    const { ready, error, pending, total } = progressOf(this.reading);
    box.hidden = total < 2 && !pending;
    const busy = this.inflight > 0;
    const retryable = !pending && !this.loadStopped ? this.failedSentences().length : 0;
    const action = pending && !this.loadStopped
      ? `<button type="button" class="sm-ghost-btn" data-action="load-all" aria-pressed="${this.loadAll}">${this.loadAll ? 'Anhalten' : `Alle analysieren (${pending} übrig)`}</button>`
      : retryable ? `<button type="button" class="sm-ghost-btn" data-action="retry-failed">Erneut versuchen (${retryable})</button>` : '';
    const working = this.loadAll ? 'Mira analysiert den ganzen Text.' : 'Mira analysiert die Sätze, die du gerade liest.';
    const note = this.loadStopped
      ? `<span class="sm-progress-note" role="alert">${escapeHTML(this.loadStopped)}</span>`
      : `<span class="sm-progress-note">${pending ? working : 'Ganzer Text analysiert.'}${error ? ` ${error} ohne Analyse.` : ''}</span>`;
    box.innerHTML = `
      <div class="sm-progress-row">
        <span class="sm-progress-count">${busy ? '<span class="sm-spinner" aria-hidden="true"></span>' : ''}${ready} von ${total} Sätzen analysiert</span>
        ${note}${action}
      </div>
      <div class="sm-progress-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${ready}"><span style="width:${total ? (100 * (ready + error)) / total : 0}%"></span></div>`;
  },
};
