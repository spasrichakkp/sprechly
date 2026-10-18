/* Satzmaschine inspector: the translation bar above the text and the three cards beside it
   (word & phrase analyser, sentence blueprint with the verb rule, TeKaMoLo compass). Hover
   shows a word while nothing is pinned; a pinned selection stays until it is cleared. */

import { escapeHTML } from '../shared/html.js';
import { caseInfo, wordClass } from './labels.js';
import { chunksOf, describeSelection, tekamoloSlots } from './model.js';

const roleShort = role => String(role || '').split('(')[0].trim() || 'Satzteil';

function caseBadge(code) {
  const info = caseInfo(code);
  return info
    ? `<span class="sm-badge case-${code}">${info.name.toUpperCase()} <small>(${info.question})</small></span>`
    : '<span class="sm-badge">OHNE FALL</span>';
}

export const inspector = {
  /* The hovered or focused word (nothing pinned). */
  showFocus(token) {
    if (!token) return;
    this.activeSentenceId = token.sentence.id;
    this.renderBar([token], false);
    this.setHTML('#sm-inspector', this.wordHTML(token));
    this.renderSentenceCards(token.sentence, new Set([token.chunk]));
    this.highlightSentence(token.sentence.id, false);
  },

  /* A pinned selection of one or more words inside one sentence. */
  showSelection(tokens) {
    if (!tokens.length) return;
    const sentence = tokens[0].sentence;
    this.activeSentenceId = sentence.id;
    this.renderBar(tokens, true);
    this.setHTML('#sm-inspector', tokens.length === 1 ? this.wordHTML(tokens[0]) : this.phraseHTML(tokens));
    this.renderSentenceCards(sentence, new Set(chunksOf(tokens)));
    this.highlightSentence(sentence.id, true);
    this.hideTutor();
  },

  renderEmptyInspector() {
    this.setHTML('#sm-inspector', '<p class="sm-muted">Mira analysiert die Sätze, die du gerade siehst. Sobald ein Satz fertig ist, zeig auf ein Wort.</p>');
    this.setHTML('#sm-blueprint', '');
    this.setHTML('#sm-tekamolo', '');
  },

  setHTML(selector, html) {
    const element = this.root.querySelector(selector);
    if (element) element.innerHTML = html;
  },

  renderBar(tokens, pinned) {
    const sentence = tokens[0].sentence;
    const { number } = sentence;
    const phrase = describeSelection(tokens);
    const roles = phrase.chunks.map(chunk => roleShort(chunk.role)).join(' + ');
    const count = `${tokens.length} ${tokens.length === 1 ? 'Wort' : 'Wörter'}`;
    this.setHTML('#sm-bar', `
      <div class="sm-bar-sentence">
        <p class="sm-cap"><span>${pinned ? 'Satz (fixiert)' : 'Satz'} · Nr. ${number}</span><span>${escapeHTML(roleShort(sentence.structure))}</span></p>
        <p class="sm-bar-en" lang="en">${escapeHTML(sentence.translation)}</p>
      </div>
      <div class="sm-bar-focus">
        <p class="sm-cap"><span>${pinned ? `Markiert: ${count}` : 'Wort / Baustein'}</span><span class="sm-bar-role">${escapeHTML(roles)}</span></p>
        <p class="sm-bar-phrase"><span lang="de">„${escapeHTML(phrase.de)}“</span> → <span lang="en">${phrase.approximate ? '≈ ' : ''}${escapeHTML(phrase.en)}</span></p>
      </div>`);
    const counter = this.root.querySelector('#sm-selection-state');
    if (counter) counter.textContent = pinned ? `${count} markiert · Esc löst` : 'Zeigen zum Lesen · Klicken oder Ziehen zum Markieren';
    const clear = this.root.querySelector('#sm-clear');
    if (clear) clear.hidden = !pinned;
  },

  wordHTML(token) {
    const { chunk, data } = token;
    const multi = chunk.tokens.length > 1;
    const lemma = data.lemma ? `<span class="sm-lemma" lang="de">${escapeHTML(data.lemma)}</span>` : '';
    const wordNote = data.note && data.note !== chunk.note
      ? `<p class="sm-word-note"><strong lang="de">${escapeHTML(token.text)}:</strong> ${escapeHTML(data.note)}</p>` : '';
    return `
      <div class="sm-word-card">
        <div class="sm-row"><span class="sm-cap-inline">${escapeHTML(wordClass(data.pos))}${data.case !== 'NONE' && data.case ? ` · ${escapeHTML(caseInfo(data.case)?.name || '')}` : ''}</span>${caseBadge(chunk.case)}</div>
        <p class="sm-word"><strong lang="de">${escapeHTML(token.text)}</strong>${multi ? ` <span class="sm-muted">in</span> <span class="sm-chunk-chip" lang="de">„${escapeHTML(chunk.tokens.map(item => item.text).join(' '))}“</span>` : ''}</p>
        <dl class="sm-meaning">
          <div><dt>Wort</dt><dd lang="en">${escapeHTML(data.translation || chunk.translation)}</dd></div>
          ${multi ? `<div><dt>Baustein</dt><dd lang="en">${escapeHTML(chunk.translation)}</dd></div>` : ''}
          ${lemma ? `<div><dt>Grundform</dt><dd>${lemma}</dd></div>` : ''}
        </dl>
      </div>
      <div class="sm-logic">
        <p class="sm-cap-inline">Grammatik · ${escapeHTML(chunk.role)}</p>
        ${chunk.note ? `<p>${escapeHTML(chunk.note)}</p>` : ''}
        ${wordNote}
      </div>`;
  },

  phraseHTML(tokens) {
    const phrase = describeSelection(tokens);
    const pills = tokens.map(token => {
      const code = token.data.case && token.data.case !== 'NONE' ? token.data.case : token.chunk.case;
      const tag = caseInfo(code)?.mark || wordClass(token.data.pos).slice(0, 4);
      return `<span class="sm-word-pill case-${escapeHTML(code || 'NONE')}"><strong lang="de">${escapeHTML(token.text)}</strong><small>${escapeHTML(tag)}</small><span lang="en">${escapeHTML(token.data.translation)}</span></span>`;
    }).join('');
    const chunks = phrase.chunks.map(chunk => `
      <div class="sm-chunk-explain">
        <div class="sm-row"><strong lang="de">„${escapeHTML(chunk.tokens.map(item => item.text).join(' '))}“</strong>${caseBadge(chunk.case)}</div>
        <p class="sm-cap-inline">${escapeHTML(chunk.role)} · <span lang="en">${escapeHTML(chunk.translation)}</span></p>
        ${chunk.note ? `<p>${escapeHTML(chunk.note)}</p>` : ''}
      </div>`).join('');
    return `
      <div class="sm-phrase-card">
        <p class="sm-phrase" lang="de">„${escapeHTML(phrase.de)}“</p>
        <p class="sm-phrase-en" lang="en">${phrase.approximate ? '≈ ' : ''}${escapeHTML(phrase.en)}</p>
        ${phrase.approximate ? '<p class="sm-muted sm-small">Zusammengesetzt aus den Bausteinen. Für eine genaue Erklärung frag den KI-Tutor.</p>' : ''}
      </div>
      <p class="sm-cap-inline">Wort für Wort</p>
      <div class="sm-word-pills">${pills}</div>
      <p class="sm-cap-inline">Grammatik der Auswahl</p>
      <div class="sm-chunk-list">${chunks}</div>`;
  },

  renderSentenceCards(sentence, activeChunks) {
    const badge = this.root.querySelector('#sm-structure');
    if (badge) badge.textContent = sentence.structure || 'Satz';
    const blocks = sentence.chunks.map((chunk, index) => {
      const info = caseInfo(chunk.case);
      const kind = info ? `case-${chunk.case}` : (chunk.pos === 'VERB' ? 'wc-VERB' : chunk.pos === 'KONJ' ? 'wc-KONJ' : '');
      return `
        <button type="button" class="sm-block ${kind}${activeChunks.has(chunk) ? ' is-active' : ''}" data-action="select-chunk"
          data-sentence="${escapeHTML(sentence.id)}" data-chunk="${index}" aria-pressed="${activeChunks.has(chunk)}">
          <span class="sm-block-role">${escapeHTML(chunk.role)}${chunk.tekamolo ? ` <em>${escapeHTML(chunk.tekamolo)}</em>` : ''}${info ? ` <em>${info.mark}</em>` : ''}</span>
          <span class="sm-block-de" lang="de">${escapeHTML(chunk.tokens.map(token => token.text).join(' '))}</span>
          <span class="sm-block-en" lang="en">${escapeHTML(chunk.translation)}</span>
        </button>`;
    }).join('');
    const rule = sentence.verb_logic
      ? `<div class="sm-verb-rule"><p class="sm-cap-inline">Verb- & Satzklammer-Regel</p><p>${escapeHTML(sentence.verb_logic)}</p></div>` : '';
    this.setHTML('#sm-blueprint', `<div class="sm-blocks">${blocks}</div>${rule}`);
    this.setHTML('#sm-tekamolo', tekamoloSlots(sentence).map(slot => `
      <div class="sm-slot tkml-${slot.code}${slot.values.length ? ' is-filled' : ''}">
        <span class="sm-slot-code">${slot.code}</span>
        <span class="sm-slot-name">${slot.name} <small>${slot.question}</small></span>
        <span class="sm-slot-value" lang="de">${slot.values.length ? escapeHTML(slot.values.join(' · ')) : '—'}</span>
      </div>`).join(''));
  },

  highlightSentence(sentenceId, pinned) {
    if (this.highlightedSentence && this.highlightedSentence !== sentenceId) {
      this.root.querySelector(`#sm-s-${this.highlightedSentence}`)?.classList.remove('is-active', 'is-pinned');
    }
    this.highlightedSentence = sentenceId;
    const element = this.root.querySelector(`#sm-s-${sentenceId}`);
    element?.classList.toggle('is-active', !pinned);
    element?.classList.toggle('is-pinned', pinned);
  },
};
