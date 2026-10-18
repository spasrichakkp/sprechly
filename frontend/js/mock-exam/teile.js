/* Modelltest: Leseverstehen 1–3 and Sprachbausteine 1–2. Reading material on one side,
   the questions on the other (Lesen 1: texts | headlines, Lesen 2: article | questions,
   Lesen 3: ads | situations, Sprachbausteine 2: text | word bank). Matching tasks answer
   with one picker that shows the chosen text; used headlines, ads and words are marked. */

import { escapeHTML } from '../shared/html.js';
import { singleView, splitView, usageMark } from './layout.js';
import { splitGaps } from './model.js';

/* Paragraphs of a model text: blank lines or single line breaks both start one. */
export function paragraphs(text) {
  return String(text || '').split(/\n+/).map(part => part.trim()).filter(Boolean)
    .map(part => `<p>${escapeHTML(part)}</p>`).join('');
}

/* One row of answer buttons (Hören: richtig / falsch). */
export function choiceButtons(number, letters, chosen, labels = {}) {
  return `<div class="mx-choices" role="group" aria-label="Antwort zu Aufgabe ${number}">${letters.map(letter => {
    const isChosen = chosen === letter;
    return `<button type="button" class="mx-choice${isChosen ? ' is-chosen' : ''}" data-action="answer"
      data-number="${number}" data-value="${letter}" aria-pressed="${isChosen}">${escapeHTML(labels[letter] || letter)}</button>`;
  }).join('')}</div>`;
}

/* A picker for matching tasks: "b · Wohnung in Zürich" stays readable once chosen. */
export function pickSelect(number, options, chosen, placeholder) {
  const items = options.map(option => `<option value="${option.letter}"${chosen === option.letter ? ' selected' : ''}>${
    escapeHTML(`${option.letter} · ${option.text}`)}</option>`).join('');
  return `<select class="mx-pick${chosen ? ' is-set' : ''}" data-number="${number}" aria-label="Antwort zu Aufgabe ${number}">
    <option value="">${escapeHTML(placeholder)}</option>${items}</select>`;
}

/* One line on purpose: gapText turns line breaks of the letter into <br>. */
function gapSelect(number, words, chosen) {
  const items = words.map(word => `<option value="${word.letter}"${chosen === word.letter ? ' selected' : ''}>${escapeHTML(word.text)}</option>`).join('');
  const select = `<select class="${chosen ? 'is-set' : ''}" data-number="${number}" aria-label="Lücke ${number}"><option value="">……</option>${items}</select>`;
  return `<span class="mx-gap"><span class="mx-gap-number" aria-hidden="true">${number}</span>${select}</span>`;
}

function gapText(text, gapFor) {
  return splitGaps(text).map(part => (part.type === 'gap' ? gapFor(part.number) : escapeHTML(part.value)))
    .join('')
    .split(/\n\s*\n/)
    .map(block => `<p>${block.replace(/\n/g, '<br>')}</p>`)
    .join('');
}

/* A reference card (headline, ad, word) with its letter and where it is used. */
function refCard(letter, body, extra = '') {
  return `<li class="mx-ref ${extra}"><span class="mx-letter">${letter}</span><div class="mx-ref-body">${body}</div>${usageMark(letter)}</li>`;
}

const answered = (answers, number) => (answers[String(number)] ? ' is-answered' : '');

export const teile = {
  renderLesen(section) {
    const answers = this.answers[section.section] || {};
    const content = section.content;
    const view = this.paneView[section.section] || 'material';
    if (section.section === 'lesen_1') {
      const options = content.headlines;
      const texts = content.texts.map(text => `
        <article class="mx-text${answered(answers, text.number)}" data-item="${text.number}">
          <header class="mx-text-head"><span class="mx-item-number">${text.number}</span><span class="mx-muted">Text ${text.number}</span></header>
          <div class="mx-read">${paragraphs(text.text)}</div>
          <label class="mx-pick-row"><span>Überschrift</span>${pickSelect(text.number, options, answers[String(text.number)], 'Überschrift wählen …')}</label>
        </article>`).join('');
      const headlines = `<p class="mx-pane-note">Jede Überschrift passt höchstens einmal. Fünf passen zu keinem Text.</p>
        <ol class="mx-refs">${options.map(h => refCard(h.letter, `<p>${escapeHTML(h.text)}</p>`)).join('')}</ol>`;
      return splitView(section.section, view, { label: 'Texte', html: texts }, { label: 'Überschriften', html: headlines });
    }
    if (section.section === 'lesen_2') {
      const article = `<article class="mx-article mx-read"><h4 class="mx-article-title">${escapeHTML(content.title)}</h4>${paragraphs(content.text)}</article>`;
      const questions = content.questions.map(question => `
        <fieldset class="mx-question${answered(answers, question.number)}" data-item="${question.number}">
          <legend><span class="mx-item-number">${question.number}</span><span>${escapeHTML(question.stem)}</span></legend>
          ${question.options.map(option => {
            const chosen = answers[String(question.number)] === option.letter;
            return `<button type="button" class="mx-option${chosen ? ' is-chosen' : ''}" data-action="answer"
              data-number="${question.number}" data-value="${option.letter}" aria-pressed="${chosen}">
              <span class="mx-letter">${option.letter}</span><span>${escapeHTML(option.text)}</span></button>`;
          }).join('')}
        </fieldset>`).join('');
      return splitView(section.section, view, { label: 'Text', html: article }, { label: 'Fragen', html: questions });
    }
    const ads = [...content.ads.map(ad => ({ letter: ad.letter, text: ad.title })), { letter: 'x', text: 'keine passende Anzeige' }];
    const adCards = `<ol class="mx-refs mx-refs--ads">${content.ads.map(ad => refCard(ad.letter,
      `<h4>${escapeHTML(ad.title)}</h4>${paragraphs(ad.text)}`, 'mx-ad')).join('')}</ol>`;
    const situations = `<p class="mx-pane-note">Jede Anzeige passt höchstens einmal. Für Situationen ohne passende Anzeige wählen Sie x.</p>
      ${content.situations.map(situation => `
        <div class="mx-situation${answered(answers, situation.number)}" data-item="${situation.number}">
          <p><span class="mx-item-number">${situation.number}</span><span>${escapeHTML(situation.text)}</span></p>
          ${pickSelect(situation.number, ads, answers[String(situation.number)], 'Anzeige wählen …')}
        </div>`).join('')}
      <p class="mx-used-x">${usageMark('x')}</p>`;
    return splitView(section.section, view, { label: 'Anzeigen', html: adCards }, { label: 'Situationen', html: situations });
  },

  renderSprachbausteine(section) {
    const answers = this.answers[section.section] || {};
    const content = section.content;
    const title = content.title ? `<h4 class="mx-article-title">${escapeHTML(content.title)}</h4>` : '';
    if (section.section === 'sprachbausteine_1') {
      const options = Object.fromEntries(content.gaps.map(gap => [gap.number, gap.options]));
      return singleView(section.section, `<article class="mx-article mx-read mx-gap-text">${title}
        ${gapText(content.text, number => gapSelect(number, options[number] || [], answers[String(number)]))}</article>`);
    }
    const view = this.paneView[section.section] || 'material';
    const text = `<article class="mx-article mx-read mx-gap-text">${title}
      ${gapText(content.text, number => gapSelect(number, content.words, answers[String(number)]))}</article>`;
    const bank = `<p class="mx-pane-note">Jedes Wort passt höchstens einmal. Fünf Wörter bleiben übrig.</p>
      <ol class="mx-refs mx-refs--words">${content.words.map(word => refCard(word.letter, `<p>${escapeHTML(word.text)}</p>`)).join('')}</ol>`;
    return splitView(section.section, view, { label: 'Text', html: text }, { label: 'Wörter', html: bank });
  },
};
