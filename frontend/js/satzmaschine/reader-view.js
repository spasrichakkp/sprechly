/* Satzmaschine reader: the text as paragraphs of sentences of word tokens, the X-ray
   lenses (cases, TeKaMoLo, Satzklammer), the concept filter and interlinear English. */

import { escapeHTML } from '../shared/html.js';
import { caseInfo, conceptLabel, LENSES } from './labels.js';
import { buildReading, conceptCounts } from './model.js';

export const readerView = {
  /* Put a text into the reader: analysed sentences show at once, pending ones as plain
     text until the loader brings their reading. */
  showParagraph(paragraph) {
    this.paragraph = paragraph;
    this.reading = buildReading(paragraph);
    this.selection = [];
    this.shownSelection = new Set();
    this.mateIds = [];
    this.highlightedSentence = null;
    this.anchorId = null;
    this.concept = 'ALL';
    const first = this.reading.sentences.find(sentence => sentence.tokenIds.length);
    this.focusId = first ? first.tokenIds[0] : null;
    this.showView('reader');
    this.renderReader();
    this.renderConcepts();
    this.renderLensButtons();
    if (first) this.showFocus(this.reading.tokens.get(this.focusId));
    else this.renderEmptyInspector();
    this.startLoading();
  },

  renderReader() {
    const box = this.root.querySelector('#sm-text-box');
    if (!box || !this.reading) return;
    box.innerHTML = this.readerHTML();
    box.className = `sm-text lens-${this.lens}${this.interlinear ? ' with-interlinear' : ''}`;
    this.shownSelection = new Set();
    this.syncSelection();
  },

  readerHTML() {
    return this.reading.paragraphs.map(({ number, sentences }) => `
      <div class="sm-para">
        <p class="sm-para-label"><span>Absatz ${number}</span><span>${sentences.length} ${sentences.length === 1 ? 'Satz' : 'Sätze'}</span></p>
        <p class="sm-para-text" lang="de">${sentences.map(sentence => this.sentenceWrapHTML(sentence)).join(' ')}</p>
      </div>`).join('');
  },

  /* A sentence and its interlinear line, in one wrapper the loader can replace. */
  sentenceWrapHTML(sentence) {
    const interlinear = this.interlinear && sentence.translation
      ? `<span class="sm-inter" lang="en">${escapeHTML(sentence.translation)}</span>` : '';
    // The interlinear line stays outside the sentence span, so a highlighted sentence stays one box.
    return `<span class="sm-sent-wrap" id="sm-w-${escapeHTML(sentence.id)}">${this.sentenceHTML(sentence)}${interlinear}</span>`;
  },

  sentenceHTML(sentence) {
    const { number } = sentence;
    const concept = this.concept !== 'ALL' && sentence.concepts.includes(this.concept);
    const id = escapeHTML(sentence.id);
    if (sentence.status === 'pending') {
      return `<span class="sm-sent is-pending${sentence.loading ? ' is-loading' : ''}" id="sm-s-${id}" data-sentence="${id}" title="Wird analysiert, sobald du hier liest">`
        + `<span class="sm-num" aria-hidden="true">${number}</span>${escapeHTML(sentence.text)}</span>`;
    }
    const classes = ['sm-sent', concept && 'is-concept', sentence.error && 'is-error'].filter(Boolean).join(' ');
    if (sentence.status === 'error') {
      return `<span class="${classes}" id="sm-s-${id}" data-sentence="${id}">`
        + `<span class="sm-num" aria-hidden="true">${number}</span>${escapeHTML(sentence.text)} `
        + `<span class="sm-sent-error" role="note">${escapeHTML(sentence.error || 'Keine Analyse')}</span></span>`;
    }
    const parts = sentence.parts.map(part => (part.kind === 'gap'
      ? escapeHTML(part.text)
      : this.tokenHTML(this.reading.tokens.get(part.id)))).join('');
    return `<span class="${classes}" id="sm-s-${id}" data-sentence="${id}">`
      + `<button type="button" class="sm-num" data-action="select-sentence" data-sentence="${id}"`
      + ` title="Ganzen Satz markieren" aria-label="Satz ${number} ganz markieren">${number}</button>`
      + `${parts}</span>`;
  },

  /* Redraw one sentence after its reading arrived (the rest of the text stays as it is). */
  refreshSentence(sentenceId) {
    const sentence = this.reading?.byId.get(sentenceId);
    const wrap = this.root.querySelector(`#sm-w-${sentenceId}`);
    if (!sentence || !wrap) return;
    wrap.outerHTML = this.sentenceWrapHTML(sentence);
    if (sentence.status === 'pending') this.observeSentence(sentenceId);
  },

  tokenHTML(token) {
    const { chunk, data } = token;
    const info = caseInfo(chunk.case);
    const attrs = [
      `id="sm-t-${token.id}"`,
      `data-token="${token.id}"`,
      `data-case="${escapeHTML(chunk.case || 'NONE')}"`,
      `data-wc="${escapeHTML(data.pos || chunk.pos || 'OTHER')}"`,
      chunk.tekamolo ? `data-tkml="${escapeHTML(chunk.tekamolo)}"` : '',
      token.lastInChunk && info ? `data-case-mark="${info.mark}"` : '',
      token.lastInChunk && chunk.tekamolo ? `data-tkml-mark="${escapeHTML(chunk.tekamolo)}"` : '',
      `tabindex="${token.id === this.focusId ? 0 : -1}"`,
      'role="button"',
      'aria-pressed="false"',
    ].filter(Boolean).join(' ');
    return `<span class="sm-tok" ${attrs}>${escapeHTML(token.text)}</span>`;
  },

  renderLensButtons() {
    const box = this.root.querySelector('#sm-lenses');
    if (!box) return;
    box.innerHTML = LENSES.map(([id, label, title]) => `
      <button type="button" class="sm-lens" data-action="lens" data-lens="${id}" title="${escapeHTML(title)}"
        aria-pressed="${id === this.lens}">${escapeHTML(label)}</button>`).join('');
    const legend = this.root.querySelector('#sm-legend');
    if (legend) legend.hidden = this.lens === 'clean';
    if (legend) legend.innerHTML = this.legendHTML();
  },

  legendHTML() {
    if (this.lens === 'tekamolo') {
      return ['T Temporal (Wann?)', 'K Kausal (Warum?)', 'M Modal (Wie?)', 'L Lokal (Wo/Wohin?)']
        .map((label, index) => `<span class="sm-key tkml-${'TKML'[index]}">${label}</span>`).join('');
    }
    if (this.lens === 'verbs') {
      return '<span class="sm-key wc-VERB">Verbteile (Position 2 und Satzende)</span><span class="sm-key wc-KONJ">Konnektoren</span>';
    }
    const cases = ['NOM', 'AKK', 'DAT', 'GEN'].map(code => {
      const info = caseInfo(code);
      return `<span class="sm-key case-${code}" title="${info.line}">${info.mark} ${info.name} (${info.question})</span>`;
    });
    return [...cases, '<span class="sm-key wc-VERB">Verb</span>'].join('');
  },

  setLens(lens) {
    if (!LENSES.some(([id]) => id === lens)) return;
    this.lens = lens;
    this.renderLensButtons();
    const box = this.root.querySelector('#sm-text-box');
    if (box) box.className = `sm-text lens-${this.lens}${this.interlinear ? ' with-interlinear' : ''}`;
  },

  toggleInterlinear(button) {
    this.interlinear = !this.interlinear;
    button?.setAttribute('aria-pressed', String(this.interlinear));
    this.renderReader();
  },

  renderConcepts() {
    const bar = this.root.querySelector('#sm-concepts');
    if (!bar || !this.reading) return;
    const counts = conceptCounts(this.reading);
    bar.hidden = !counts.length;
    const total = this.reading.sentences.length;
    const pill = (code, label, count) => `
      <button type="button" class="sm-pill" data-action="concept" data-concept="${escapeHTML(code)}"
        aria-pressed="${this.concept === code}">${escapeHTML(label)} <span>${count}</span></button>`;
    bar.innerHTML = `<span class="sm-pill-label">Grammatik im Text:</span>${pill('ALL', 'Alle Sätze', total)}`
      + counts.map(([code, count]) => pill(code, conceptLabel(code), count)).join('');
  },

  /* Highlight the sentences that show a grammar topic and jump to the first one. */
  setConcept(concept) {
    this.concept = this.concept === concept ? 'ALL' : concept;
    this.renderConcepts();
    for (const element of this.root.querySelectorAll('.sm-sent')) {
      const sentence = this.reading.byId.get(element.dataset.sentence);
      element.classList.toggle('is-concept', this.concept !== 'ALL' && Boolean(sentence?.concepts.includes(this.concept)));
    }
    if (this.concept === 'ALL') return;
    const first = this.reading.sentences.find(sentence => sentence.concepts.includes(this.concept) && sentence.tokenIds.length);
    if (!first) return;
    this.root.querySelector(`#sm-s-${first.id}`)?.scrollIntoView?.({ behavior: this.reducedMotion() ? 'auto' : 'smooth', block: 'center' });
    if (!this.selection.length) this.showFocus(this.reading.tokens.get(first.tokenIds[0]));
  },
};
