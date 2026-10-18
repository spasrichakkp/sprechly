/* Modelltest paper: the bar with clock and Teile, the Teil on screen (every Teil is
   written before the paper starts, see preparing.js; a Teil still missing after a reload
   is written when it opens), the answers and handing in a Teil (practice) or a time block
   (full paper). */

import { escapeHTML } from '../shared/html.js';
import { MISSING_KEY_HINT } from '../shared/account.js';
import { SECTION_LABELS, answeredCount, blockOf, countWords, itemTotal } from './model.js';

export const paperView = {
  /* The Teile the learner may switch between now: the running block, or the practice Teile. */
  visibleSections() {
    if (!this.paper) return [];
    if (this.paper.mode === 'full') {
      const block = blockOf(this.paper, this.current);
      return block ? block.sections : [];
    }
    return this.paper.sections.map(section => section.section);
  },

  renderPaper() {
    this.view = 'paper';
    const block = this.paper.mode === 'full' ? blockOf(this.paper, this.current) : null;
    const heading = block ? block.title : 'Übung';
    const submitLabel = block ? `${block.title} abgeben` : 'Abgeben und auswerten';
    this.root.innerHTML = `
      <div class="mx-exam">
        <p class="mx-live" aria-live="polite"></p>
        <header class="mx-bar">
          <button type="button" class="mx-link" data-action="home">← Übersicht</button>
          <div class="mx-bar-title">
            <span class="mx-kicker">telc Deutsch ${escapeHTML(this.paper.level)} · Modelltest</span>
            <strong>${escapeHTML(heading)}</strong>
          </div>
          <div class="mx-tools">
            <span class="mx-textsize" role="group" aria-label="Textgröße">
              <button type="button" class="mx-tool" data-action="text-smaller" aria-label="Text kleiner">A−</button>
              <button type="button" class="mx-tool" data-action="text-larger" aria-label="Text größer">A+</button>
            </span>
            <span class="mx-tool-download" data-downloads="compact">${this.downloadButtons(true)}</span>
            <button type="button" class="mx-tool mx-tool--focus" data-action="focus" aria-pressed="false">Fokus</button>
          </div>
          <span class="mx-clock" data-clock role="timer" aria-live="off"${block ? '' : ' hidden'}></span>
        </header>
        <nav class="mx-teile" id="mx-teile" aria-label="Prüfungsteile"></nav>
        <div class="mx-body" id="mx-body"></div>
        <footer class="mx-actions">
          <p class="mx-notice" id="mx-notice" hidden></p>
          <div class="mx-actions-row">
            <button type="button" class="mx-btn mx-btn--ghost" data-action="prev-teil" id="mx-prev"></button>
            <span class="mx-progress" id="mx-progress"></span>
            <span class="mx-clock mx-clock--footer" data-clock aria-hidden="true"${block ? '' : ' hidden'}></span>
            <button type="button" class="mx-btn" data-action="next-teil" id="mx-next"></button>
            <button type="button" class="mx-btn mx-btn--primary" data-action="submit" id="mx-submit" aria-label="${escapeHTML(submitLabel)}"><span class="mx-submit-long">${escapeHTML(submitLabel)}</span><span class="mx-submit-short" aria-hidden="true">Abgeben</span></button>
          </div>
        </footer>
      </div>`;
    this.setExamChrome(true);
    this.applyTextSize();
    this.renderTeilNav();
    this.updateClock();
  },

  renderTeilNav() {
    const nav = this.root.querySelector('#mx-teile');
    if (!nav) return;
    nav.innerHTML = this.visibleSections().map(key => {
      const section = this.sectionOf(key);
      const done = answeredCount(section, this.answers[key]);
      const total = itemTotal(section);
      const active = key === this.current;
      const state = done && done >= total ? ' is-done' : done ? ' is-started' : '';
      return `
        <button type="button" class="mx-teil${active ? ' is-active' : ''}${state}" data-action="teil" data-section="${key}"
          ${active ? 'aria-current="step"' : ''} aria-label="${escapeHTML(SECTION_LABELS[key].short)}, ${done} von ${total} beantwortet">
          <span class="mx-teil-name">${escapeHTML(SECTION_LABELS[key].short)}</span>
          <span class="mx-teil-count">${done}/${total}</span>
          <span class="mx-teil-meter" aria-hidden="true"><span style="width:${total ? Math.round((done / total) * 100) : 0}%"></span></span>
        </button>`;
    }).join('');
    // Phones scroll the tabs sideways: keep the open Teil in view.
    nav.querySelector?.('.is-active')?.scrollIntoView?.({ block: 'nearest', inline: 'center' });
    this.renderFooterNav();
  },

  /* Footer: the previous and next Teil of the block and how much of it is answered. */
  renderFooterNav() {
    const order = this.visibleSections();
    const index = order.indexOf(this.current);
    const prev = order[index - 1];
    const next = order[index + 1];
    const prevButton = this.root.querySelector('#mx-prev');
    const nextButton = this.root.querySelector('#mx-next');
    const step = (button, key, arrowFirst) => {
      if (!button) return;
      button.hidden = !key;
      button.dataset.section = key || '';
      if (!key) return;
      const label = `<span class="mx-step-label">${escapeHTML(SECTION_LABELS[key].short)}</span>`;
      button.innerHTML = arrowFirst ? `<span aria-hidden="true">←</span>${label}` : `${label}<span aria-hidden="true">→</span>`;
      button.setAttribute('aria-label', `${arrowFirst ? 'Zurück zu' : 'Weiter zu'} ${SECTION_LABELS[key].short}`);
    };
    step(prevButton, prev, true);
    step(nextButton, next, false);
    const progress = this.root.querySelector('#mx-progress');
    if (progress && order.length === 1 && order[0] === 'schreiben') {
      progress.textContent = `${countWords(this.answers.schreiben?.text)} Wörter geschrieben`;
    } else if (progress) {
      const done = order.reduce((sum, key) => sum + answeredCount(this.sectionOf(key), this.answers[key]), 0);
      const total = order.reduce((sum, key) => sum + itemTotal(this.sectionOf(key)), 0);
      progress.textContent = `${done} von ${total} beantwortet`;
    }
  },

  async openSection(key, { retry = false } = {}) {
    if (!key || !this.paper) return;
    if (this.current !== key || this.view !== 'paper') {
      if (this.view === 'paper') this.rememberScroll();
      this.stopClip();
      this.current = key;
      this.storeDraft();
      this.renderPaper();
    }
    if (retry) delete this.errors[key];
    const body = this.root.querySelector('#mx-body');
    if (!this.sectionOf(key).content) {
      const label = SECTION_LABELS[key].short;
      if (body) body.innerHTML = `
        <div class="mx-wait">
          <span class="mx-spinner" aria-hidden="true"></span>
          <p><strong>Mira erstellt ${escapeHTML(label)} …</strong></p>
          <p class="mx-muted">Neue Texte im telc-Format, dann prüft eine zweite KI jede Lösung. Das dauert bis zu einer Minute.</p>
        </div>`;
      await this.prepare(key);
      if (this.current !== key || !this.paper) return; // the learner moved on meanwhile
    }
    this.renderSection();
    this.prefetchNext(key);
  },

  /* POST …/prepare once per Teil; parallel callers share the request. Resolves to the HTTP status. */
  prepare(key) {
    if (this.preparing.has(key)) return this.preparing.get(key);
    const paperId = this.paper.id;
    const pending = this.request(`/papers/${paperId}/sections/${key}/prepare`, { method: 'POST' }).then(result => {
      this.preparing.delete(key);
      if (this.paper?.id !== paperId) return result.status;
      if (result.ok) {
        delete this.errors[key];
        this.replaceSection(result.body);
      } else {
        this.errors[key] = result.status === 403 ? (result.error || MISSING_KEY_HINT) : result.error;
      }
      return result.status;
    });
    this.preparing.set(key, pending);
    return pending;
  },

  /* While the learner works, the next Teil of the block is written in the background. */
  prefetchNext(key) {
    const order = this.visibleSections();
    const next = order[order.indexOf(key) + 1];
    if (next && !this.sectionOf(next)?.content && !this.errors[next]) void this.prepare(next);
  },

  renderSection() {
    const body = this.root.querySelector('#mx-body');
    const section = this.sectionOf(this.current);
    if (!body || !section) return;
    if (!section.content) {
      body.innerHTML = `
        <div class="mx-wait mx-wait--error">
          <p><strong>${escapeHTML(this.errors[this.current] || 'Dieser Teil konnte nicht erstellt werden.')}</strong></p>
          <button type="button" class="mx-btn" data-action="retry">Noch einmal versuchen</button>
        </div>`;
      return;
    }
    const renderers = {
      lesen: () => this.renderLesen(section),
      sprachbausteine: () => this.renderSprachbausteine(section),
      hoeren: () => this.renderHoeren(section),
      schreiben: () => this.renderSchreiben(section),
    };
    const answers = this.answers[section.section] || {};
    body.innerHTML = `
      <section class="mx-teil-sheet mx-teil-sheet--${section.skill}" aria-labelledby="mx-teil-title">
        <header class="mx-teil-head">
          <h3 id="mx-teil-title">${escapeHTML(section.title)} <span class="mx-teil-focus">${escapeHTML(section.focus)}</span></h3>
          <p class="mx-instruction">${escapeHTML(section.instruction)}</p>
        </header>
        ${renderers[section.skill]?.(answers) || ''}
      </section>`;
    this.refreshUsage(section.section);
    this.restoreScroll();
  },

  /* Mark one answer; only the buttons of that item change (no redraw of the text). */
  chooseAnswer(sectionKey, number, value) {
    if (!sectionKey || !number || this.sectionOf(sectionKey)?.status === 'scored') return;
    const answers = this.answers[sectionKey] || (this.answers[sectionKey] = {});
    if (value) answers[number] = value;
    else delete answers[number];
    this.root.querySelectorAll(`[data-action="answer"][data-number="${number}"]`).forEach(button => {
      const chosen = button.dataset.value === value;
      button.classList.toggle('is-chosen', chosen);
      button.setAttribute('aria-pressed', String(chosen));
    });
    this.root.querySelectorAll(`select[data-number="${number}"]`).forEach(select => {
      if (select.value !== (value || '')) select.value = value || '';
      select.classList.toggle('is-set', Boolean(value));
    });
    this.refreshUsage(sectionKey);
    this.renderTeilNav();
    this.storeDraft();
    this.scheduleSave(sectionKey);
  },

  /* Footer "← Lesen 1" / "Lesen 3 →". */
  stepTeil(key) {
    if (key && this.visibleSections().includes(key)) void this.openSection(key);
  },

  async submitCurrent() {
    if (!this.paper || this.submitting) return;
    const keys = this.visibleSections();
    const open = keys.filter(key => this.sectionOf(key)?.status !== 'scored');
    const missing = open.reduce((sum, key) => sum + itemTotal(this.sectionOf(key)) - answeredCount(this.sectionOf(key), this.answers[key]), 0);
    const ask = missing
      ? `${missing} Aufgabe(n) sind noch ohne Antwort. Trotzdem abgeben? Danach kannst du nichts mehr ändern.`
      : 'Abgeben? Danach kannst du nichts mehr ändern.';
    if (!this.expiring && !this.win.confirm?.(ask)) return;
    await this.handIn(open);
  },

  async handIn(keys) {
    this.submitting = true;
    const button = this.root.querySelector('#mx-submit');
    if (button) {
      button.disabled = true;
      button.textContent = keys.includes('schreiben') ? 'Mira bewertet deinen Text …' : 'Wird ausgewertet …';
    }
    try {
      this.stopClip();
      const paper = await this.submitSections(keys);
      if (!paper) return;
      this.paper = paper;
      this.storeDraft();
      const next = paper.sections.find(section => section.status !== 'scored');
      if (paper.mode === 'practice' || !next) {
        this.stopClock();
        this.clearDraft();
        this.renderResults();
        return;
      }
      this.startBlockFor(next.section);
      await this.openSection(next.section);
    } finally {
      this.submitting = false;
      this.expiring = false;
      const again = this.root.querySelector('#mx-submit');
      if (again) again.disabled = false;
    }
  },
};
