/* Satzmaschine input view: the text box, samples, the analysis request and its states,
   the page shell of the reader and the "Eigener Satz" dialog that adds sentences later. */

import { escapeHTML } from '../shared/html.js';
import { appendSentences, countWords } from './model.js';

export const MAX_CHARS = 120000; // about 15,000 German words (the server counts words exactly)
export const MAX_WORDS = 15000;
export const AUTO_ANALYSE_WORDS = 2000; // up to this many new words, the whole text is analysed at once
export const MAX_SENTENCE_CHARS = 1000;

const formatNumber = value => value.toLocaleString('de-DE');

const normalise = text => String(text || '').replace(/\s+/g, ' ').trim();

export const inputView = {
  renderShell() {
    const samples = this.samples.map(sample => `
      <button type="button" class="sm-sample" data-action="sample" data-sample="${escapeHTML(sample.id)}">
        <strong>${escapeHTML(sample.title)}</strong><span>${escapeHTML(sample.text)}</span>
      </button>`).join('');
    this.root.innerHTML = `
      <section class="sm-input" data-view="input" aria-labelledby="sm-input-title">
        <div class="sm-intro">
          <p class="sm-kicker">GRAMMATIK-RÖNTGEN FÜR DEINEN TEXT</p>
          <h2 id="sm-input-title">Satzmaschine</h2>
          <p>Füge einen deutschen Text ein. Mira zerlegt jeden Satz in Bausteine: Zeig auf ein Wort und
            du siehst sofort Übersetzung, Fall und Grundform. Markiere mehrere Wörter, um die Grammatik
            dahinter zu verstehen. Leerzeilen trennen Absätze. Texte bis ${formatNumber(AUTO_ANALYSE_WORDS)} Wörter
            analysiert Mira ganz; längere (bis ${formatNumber(MAX_WORDS)} Wörter) erscheinen sofort, und Mira
            analysiert die Sätze, während du liest.</p>
        </div>
        <label class="sm-label" for="sm-text">Dein deutscher Text</label>
        <textarea id="sm-text" class="sm-textarea" rows="6" maxlength="${MAX_CHARS}" spellcheck="false"
          placeholder="z. B. Letzten Sommer bin ich mit dem Zug nach Wien gefahren. Weil es geregnet hat, sind wir im Museum gewesen."></textarea>
        <div class="sm-input-actions">
          <button type="button" class="sm-primary" data-action="analyze" id="sm-analyze">Analysieren</button>
          <button type="button" class="sm-ghost-btn" data-action="open-file">Textdatei laden (.txt)</button>
          <input type="file" id="sm-file" accept=".txt,text/plain" hidden>
          <span class="sm-counter" id="sm-counter" aria-live="off">0 Wörter</span>
          <span class="sm-shortcut">⌘/Strg + Enter</span>
        </div>
        <div class="sm-status" id="sm-status" role="status" aria-live="polite"></div>
        <div class="sm-samples">
          <p class="sm-label">Oder starte mit einem Beispiel (sofort, ohne Analyse):</p>
          <div class="sm-sample-list">${samples}</div>
        </div>
      </section>
      <section class="sm-reader" data-view="reader" hidden aria-label="Satzmaschine: dein Text">
        <div class="sm-toolbar">
          <button type="button" class="sm-ghost-btn" data-action="new-text">← Neuer Text</button>
          <div class="sm-lenses" id="sm-lenses" role="group" aria-label="Grammatik-Linse"></div>
          <button type="button" class="sm-toggle" data-action="interlinear" aria-pressed="false" title="Englische Übersetzung unter jedem Satz">Übersetzung unter jedem Satz</button>
          <span class="sm-toolbar-space"></span>
          <button type="button" class="sm-ghost-btn" data-action="clear" id="sm-clear" hidden>✕ Auswahl lösen</button>
          <button type="button" class="sm-ghost-btn sm-accent" data-action="open-add">+ Eigener Satz</button>
        </div>
        <div class="sm-progress" id="sm-progress" aria-live="polite" hidden></div>
        <div class="sm-concepts" id="sm-concepts" role="group" aria-label="Grammatikthemen im Text" hidden></div>
        <div class="sm-layout">
          <div class="sm-main">
            <div class="sm-bar-box">
              <div class="sm-legend" id="sm-legend" hidden></div>
              <div class="sm-bar" id="sm-bar" aria-live="polite"></div>
              <p class="sm-selection-state" id="sm-selection-state"></p>
            </div>
            <article class="sm-text lens-clean" id="sm-text-box" aria-label="Text: Wörter mit Pfeiltasten durchgehen, Enter markiert, Umschalt+Pfeil erweitert"></article>
          </div>
          <aside class="sm-side" aria-label="Analyse">
            <section class="sm-card">
              <div class="sm-card-head">
                <h3>Wort & Phrase</h3>
                <div class="sm-card-actions">
                  <button type="button" class="sm-ghost-btn" data-action="speak" title="Vorlesen (Markierung oder ganzer Satz)">🔊 Anhören</button>
                  <button type="button" class="sm-ghost-btn sm-accent" data-action="tutor" title="Mira erklärt die Markierung">✨ KI-Tutor</button>
                </div>
              </div>
              <div id="sm-inspector" aria-live="polite"></div>
              <div class="sm-tutor" id="sm-tutor" hidden aria-live="polite"></div>
            </section>
            <section class="sm-card">
              <div class="sm-card-head"><h3>Satzbau & Verbklammer</h3><span class="sm-badge" id="sm-structure"></span></div>
              <div id="sm-blueprint"></div>
            </section>
            <section class="sm-card">
              <div class="sm-card-head"><h3>TeKaMoLo</h3><span class="sm-muted sm-small">Angaben im Satz</span></div>
              <div class="sm-slots" id="sm-tekamolo"></div>
            </section>
          </aside>
        </div>
        <p class="sm-disclaimer">Analyse von Mira (KI): Sie kann sich irren. Andere Wortstellungen im Vorfeld sind oft genauso richtig.</p>
      </section>
      <div class="sm-hud" id="sm-hud" hidden aria-hidden="true"></div>
      <div class="sm-dialog-backdrop" id="sm-add" hidden>
        <div class="sm-dialog" role="dialog" aria-modal="true" aria-labelledby="sm-add-title">
          <h3 id="sm-add-title">Eigenen Satz hinzufügen</h3>
          <p class="sm-muted">Mira zerlegt ihn in Fälle, TeKaMoLo und Satzklammer und hängt ihn als neuen Absatz an.</p>
          <textarea id="sm-add-text" class="sm-textarea" rows="3" maxlength="5000" spellcheck="false"
            placeholder="z. B. Trotz des schlechten Wetters fuhr er gestern mit seinem alten Fahrrad nach Bonn."></textarea>
          <div class="sm-status" id="sm-add-status" role="status" aria-live="polite"></div>
          <div class="sm-dialog-actions">
            <button type="button" class="sm-ghost-btn" data-action="close-add">Abbrechen</button>
            <button type="button" class="sm-primary" data-action="submit-add" id="sm-add-submit">Analysieren & hinzufügen</button>
          </div>
        </div>
      </div>
      <div class="sm-live visually-hidden" aria-live="assertive"></div>`;
  },

  showView(view) {
    this.hideHud?.();
    for (const section of this.root.querySelectorAll('[data-view]')) {
      section.hidden = section.dataset.view !== view;
    }
    if (view === 'input') this.root.querySelector('#sm-text')?.focus();
    else this.root.querySelector('.sm-reader')?.scrollIntoView?.({ block: 'start' });
  },

  handleInput(event) {
    if (event.target.id !== 'sm-text') return;
    const counter = this.root.querySelector('#sm-counter');
    if (!counter) return;
    const words = countWords(event.target.value);
    counter.textContent = `${formatNumber(words)} / ${formatNumber(MAX_WORDS)} Wörter`;
    counter.classList.toggle('is-over', words > MAX_WORDS);
  },

  openFilePicker() {
    this.root.querySelector('#sm-file')?.click();
  },

  /* A .txt file goes into the text box (UTF-8); the learner still presses Analysieren. */
  async loadFile(input) {
    const file = input?.files?.[0];
    if (!file) return;
    input.value = '';
    if (file.size > MAX_CHARS * 4) {
      this.setStatus('error', `Die Datei ist zu groß. Bitte höchstens ${formatNumber(MAX_WORDS)} Wörter.`);
      return;
    }
    const text = (await file.text()).replace(/\r\n?/g, '\n');
    const textarea = this.root.querySelector('#sm-text');
    if (!textarea) return;
    textarea.value = text.slice(0, MAX_CHARS);
    this.handleInput({ target: textarea });
    this.setStatus(text.length > MAX_CHARS ? 'error' : '', text.length > MAX_CHARS
      ? `Die Datei war länger als ${formatNumber(MAX_CHARS)} Zeichen; nur der Anfang wurde übernommen.` : `„${file.name}“ geladen.`);
  },

  setStatus(kind, text, selector = '#sm-status') {
    const status = this.root.querySelector(selector);
    if (!status) return;
    status.className = `sm-status${kind ? ` is-${kind}` : ''}`;
    status.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    status.innerHTML = kind === 'loading'
      ? `<span class="sm-spinner" aria-hidden="true"></span>${escapeHTML(text)}`
      : escapeHTML(text);
  },

  sampleForText(text) {
    const wanted = normalise(text);
    return this.samples.find(sample => normalise(sample.text) === wanted) || null;
  },

  loadSample(id) {
    const sample = this.samples.find(item => item.id === id);
    if (!sample) return;
    const textarea = this.root.querySelector('#sm-text');
    if (textarea) {
      textarea.value = sample.text;
      this.handleInput({ target: textarea });
    }
    this.setStatus('', '');
    this.showParagraph(structuredClone(sample.analysis));
  },

  analyzeInput() {
    return this.analyzeText(this.root.querySelector('#sm-text')?.value || '');
  },

  /* Split the text on the server (no model call); resolves to { text, words, sentences }
     or throws an Error with a German message. The loader analyses the sentences later. */
  async requestAnalysis(text) {
    const resp = await this.fetchImpl('/api/mira/satzmaschine/prepare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
    const body = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(typeof body.detail === 'string' ? body.detail : `Bitte prüfe deinen Text (höchstens ${formatNumber(MAX_WORDS)} Wörter).`);
    }
    if (!body.sentences?.length) throw new Error('In diesem Text wurde kein Satz gefunden.');
    return body;
  },

  failureMessage(err) {
    console.warn('[Satzmaschine] Analysis failed:', err);
    return err instanceof TypeError ? 'Keine Verbindung zum Server. Bitte versuche es noch einmal.' : err.message;
  },

  async analyzeText(raw) {
    const text = String(raw || '').trim();
    if (this.loading) return;
    if (!text) {
      this.showView('input');
      this.setStatus('error', 'Bitte gib zuerst einen deutschen Text ein.');
      return;
    }
    if (countWords(text) > MAX_WORDS || text.length > MAX_CHARS) {
      this.showView('input');
      this.setStatus('error', `Bitte höchstens ${formatNumber(MAX_WORDS)} Wörter auf einmal (dein Text: ${formatNumber(countWords(text))}).`);
      return;
    }
    const sample = this.sampleForText(text);
    if (sample) {
      this.loadSample(sample.id);
      return;
    }
    this.loading = true;
    const button = this.root.querySelector('#sm-analyze');
    if (button) button.disabled = true;
    this.showView('input');
    this.setStatus('loading', 'Mira teilt deinen Text in Sätze …');
    try {
      const body = await this.requestAnalysis(text);
      this.setStatus('', '');
      this.showParagraph(body);
    } catch (err) {
      this.setStatus('error', this.failureMessage(err));
    } finally {
      this.loading = false;
      if (button) button.disabled = false;
    }
  },

  openAddDialog() {
    const dialog = this.root.querySelector('#sm-add');
    if (!dialog) return;
    this.dialogReturn = this.doc.activeElement;
    dialog.hidden = false;
    this.setStatus('', '', '#sm-add-status');
    this.root.querySelector('#sm-add-text')?.focus();
  },

  closeAddDialog() {
    const dialog = this.root.querySelector('#sm-add');
    if (!dialog || dialog.hidden) return;
    dialog.hidden = true;
    this.dialogReturn?.focus?.();
  },

  async submitAddDialog() {
    const field = this.root.querySelector('#sm-add-text');
    const text = String(field?.value || '').trim();
    if (this.loading) return;
    if (!text) {
      this.setStatus('error', 'Bitte gib einen deutschen Satz ein.', '#sm-add-status');
      return;
    }
    this.loading = true;
    const button = this.root.querySelector('#sm-add-submit');
    if (button) button.disabled = true;
    this.setStatus('loading', 'Mira bereitet deinen Satz vor …', '#sm-add-status');
    try {
      const body = await this.requestAnalysis(text);
      const firstNew = (this.paragraph?.sentences.length || 0) + 1;
      this.showParagraph(appendSentences(this.paragraph, body.sentences));
      if (field) field.value = '';
      this.closeAddDialog();
      // Marked as soon as its reading is there (now, if it was cached).
      this.selectWhenReady = `s${firstNew}`;
      this.afterBatch();
      this.root.querySelector(`#sm-s-s${firstNew}`)?.scrollIntoView?.({ block: 'center' });
    } catch (err) {
      this.setStatus('error', this.failureMessage(err), '#sm-add-status');
    } finally {
      this.loading = false;
      if (button) button.disabled = false;
    }
  },
};
