/* Modelltest: Schriftlicher Ausdruck. The task on one side (stimulus, what to write, the
   four Leitpunkte as a checklist the learner can tick), the editor on the other with a word
   meter. B1 has one letter (all four Leitpunkte), B2 lets the learner choose e-mail A or B
   (three Leitpunkte or two and an own aspect); the text is autosaved while typing and rated
   with the telc criteria on submit. */

import { escapeHTML } from '../shared/html.js';
import { splitView } from './layout.js';
import { countWords } from './model.js';

const FORMALITY = { informell: 'persönlich · du', halbformell: 'halbformell · Sie', formell: 'formell · Sie' };
/* The editor's empty frame: a B1 letter starts with place and date, a B2 e-mail with its subject. */
const PLACEHOLDERS = {
  letter: 'Ort, Datum&#10;&#10;Anrede,&#10;&#10;…&#10;&#10;Gruß',
  email: 'Betreff: …&#10;&#10;Anrede,&#10;&#10;…&#10;&#10;Gruß',
};

export const schreiben = {
  chosenTask(section) {
    const tasks = section.content?.tasks || [];
    const chosen = this.answers[section.section]?.task;
    return tasks.find(task => task.letter === chosen) || tasks[0];
  },

  renderSchreiben(section) {
    const answers = this.answers[section.section] || {};
    const { tasks, min_words: minWords } = section.content;
    const task = this.chosenTask(section);
    const ticked = this.leitpunkteDone[task.letter] || [];
    const picker = tasks.length > 1 ? `
      <div class="mx-task-choice" role="group" aria-label="Aufgabe wählen">
        ${tasks.map(option => {
          const chosen = option.letter === task.letter;
          return `<button type="button" class="mx-option${chosen ? ' is-chosen' : ''}" data-action="task"
            data-task="${option.letter}" aria-pressed="${chosen}"><span class="mx-letter">${option.letter}</span><span>${escapeHTML(option.title)}</span></button>`;
        }).join('')}
      </div>` : '';
    const brief = `
      ${picker}
      <article class="mx-task">
        <h4 class="mx-article-title">${tasks.length > 1 ? `Aufgabe ${task.letter}: ` : ''}${escapeHTML(task.title)}</h4>
        <blockquote class="mx-stimulus mx-read">${escapeHTML(task.situation).replace(/\n/g, '<br>')}</blockquote>
        <p class="mx-task-text">${escapeHTML(task.task)}</p>
        <p class="mx-register"><span class="mx-chip">${escapeHTML(FORMALITY[task.formality] || task.formality)}</span></p>
        <h5 class="mx-leitpunkte-title">${escapeHTML(section.content.leitpunkte_rule || 'Schreiben Sie etwas zu allen vier Punkten')}</h5>
        <ul class="mx-leitpunkte" aria-label="Leitpunkte zum Abhaken">
          ${task.leitpunkte.map((point, index) => {
            const done = ticked.includes(index);
            return `<li><button type="button" class="mx-leitpunkt${done ? ' is-done' : ''}" data-action="leitpunkt" data-index="${index}"
              aria-pressed="${done}"><span class="mx-check" aria-hidden="true">${done ? '✓' : ''}</span><span>${escapeHTML(point)}</span></button></li>`;
          }).join('')}
        </ul>
      </article>`;
    const editor = `
      <div class="mx-writer">
        <label class="mx-editor-label" for="mx-editor">Ihr Text</label>
        <textarea id="mx-editor" class="mx-editor mx-read" spellcheck="false" autocomplete="off"
          placeholder="${PLACEHOLDERS[section.content.form] || PLACEHOLDERS.letter}">${escapeHTML(answers.text || '')}</textarea>
        <div class="mx-wordmeter" id="mx-wordcount" aria-live="polite">${this.wordCountHTML(answers.text, minWords)}</div>
      </div>`;
    return splitView(section.section, this.paneView[section.section] || 'material',
      { label: 'Aufgabe', html: brief }, { label: 'Ihr Text', html: editor });
  },

  /* telc B1 sets no word count (min_words is null): then only the live count, no target. */
  wordCountHTML(text, minWords) {
    const words = countWords(text);
    if (!minWords) return `<span class="mx-wordmeter-text">${words} Wörter</span>`;
    const share = Math.min(100, Math.round((words / minWords) * 100));
    const reached = words >= minWords;
    return `<span class="mx-wordmeter-track" aria-hidden="true"><span class="mx-wordmeter-fill${reached ? ' is-done' : ''}" style="width:${share}%"></span></span>
      <span class="mx-wordmeter-text">${words} Wörter ${reached ? '✓' : `· Ziel: etwa ${minWords}`}</span>`;
  },

  /* Kept for callers that want plain text (tests, screen readers). */
  wordCountText(text, minWords) {
    const words = countWords(text);
    if (!minWords) return `${words} Wörter`;
    return `${words} Wörter ${words >= minWords ? '✓' : `(Ziel: mindestens etwa ${minWords})`}`;
  },

  toggleLeitpunkt(index) {
    const section = this.sectionOf('schreiben');
    if (!section?.content || Number.isNaN(index)) return;
    const task = this.chosenTask(section);
    const ticked = new Set(this.leitpunkteDone[task.letter] || []);
    if (ticked.has(index)) ticked.delete(index);
    else ticked.add(index);
    this.leitpunkteDone[task.letter] = [...ticked];
    const button = this.root.querySelector(`[data-action="leitpunkt"][data-index="${index}"]`);
    if (button) {
      const done = ticked.has(index);
      button.classList.toggle('is-done', done);
      button.setAttribute('aria-pressed', String(done));
      button.querySelector('.mx-check').textContent = done ? '✓' : '';
    }
  },

  chooseTask(letter) {
    const section = this.sectionOf(this.current);
    if (!section || section.status === 'scored' || section.section !== 'schreiben') return;
    const answers = this.answers.schreiben || (this.answers.schreiben = {});
    answers.task = letter;
    this.renderSection();
    this.storeDraft();
    this.scheduleSave('schreiben');
  },

  writeLetter(text) {
    const section = this.sectionOf('schreiben');
    if (!section || section.status === 'scored') return;
    const answers = this.answers.schreiben || (this.answers.schreiben = {});
    answers.text = text;
    answers.task = answers.task || this.chosenTask(section)?.letter || 'A';
    const counter = this.root.querySelector('#mx-wordcount');
    if (counter) counter.innerHTML = this.wordCountHTML(text, section.content.min_words);
    this.renderTeilNav();
    this.storeDraft();
    this.scheduleSave('schreiben');
  },
};
