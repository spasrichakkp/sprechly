/* Modelltest paper: the bar with the clock, the tabs of every module and Teil (all open),
   the Teil on screen (a full paper is written before it starts, see preparing.js; a Teil
   still missing, e.g. one switched to in practice, is written when it opens), the answers
   and handing in the paper. */

import { escapeHTML } from '../shared/html.js';
import { MISSING_KEY_HINT } from '../shared/account.js';
import { SECTION_LABELS, SECTION_ORDER, SKILLS, answeredCount, countWords, itemTotal } from './model.js';

export const paperView = {
  /* The Teile the learner may switch between: every module, in a full paper and in practice. */
  visibleSections() {
    if (!this.paper) return [];
    if (this.paper.mode === 'full') return this.paper.sections.map(section => section.section);
    return [...SECTION_ORDER];
  },

  renderPaper() {
    this.view = 'paper';
    const full = this.paper.mode === 'full';
    const heading = full ? 'Schriftliche Prüfung' : 'Übung';
    const submitLabel = full ? 'Prüfung abgeben' : 'Abgeben und auswerten';
    this.root.innerHTML = `
      <div class="mx-exam">
        <p class="mx-live" aria-live="polite"></p>
        <header class="mx-bar">
          <button type="button" class="mx-link" data-action="home">← Übersicht</button>
          <div class="mx-bar-title">
            <span class="mx-kicker">telc Deutsch ${escapeHTML(this.paper.level)} · Schriftliche Prüfung</span>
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
          <span class="mx-clock" data-clock role="timer" aria-live="off"${full ? '' : ' hidden'}></span>
        </header>
        <nav class="mx-teile" id="mx-teile" aria-label="Prüfungsteile"></nav>
        <div class="mx-body" id="mx-body"></div>
        <footer class="mx-actions">
          <p class="mx-notice" id="mx-notice" hidden></p>
          <div class="mx-actions-row">
            <button type="button" class="mx-btn mx-btn--ghost" data-action="prev-teil" id="mx-prev"></button>
            <span class="mx-progress" id="mx-progress"></span>
            <span class="mx-clock mx-clock--footer" data-clock aria-hidden="true"${full ? '' : ' hidden'}></span>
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

  /* The tabs, grouped by module. */
  renderTeilNav() {
    const nav = this.root.querySelector('#mx-teile');
    if (!nav) return;
    const order = this.visibleSections();
    nav.innerHTML = SKILLS.map(skill => {
      const keys = order.filter(key => SECTION_LABELS[key].skill === skill.id);
      if (!keys.length) return '';
      return `
        <div class="mx-module mx-module--${skill.id}" role="group" aria-label="${escapeHTML(skill.title)}">
          <span class="mx-module-name" aria-hidden="true">${escapeHTML(skill.short)}</span>
          <div class="mx-module-tabs">${keys.map(key => this.teilTab(key)).join('')}</div>
        </div>`;
    }).join('');
    // Phones scroll the tabs sideways: keep the open Teil in view.
    nav.querySelector?.('.is-active')?.scrollIntoView?.({ block: 'nearest', inline: 'center' });
    this.renderFooterNav();
  },

  /* One tab with answered/total; a practice Teil not opened yet has no count. */
  teilTab(key) {
    const section = this.sectionOf(key);
    const done = section ? answeredCount(section, this.answers[key]) : 0;
    const total = section ? itemTotal(section) : 0;
    const active = key === this.current;
    let state = done && done >= total ? ' is-done' : done ? ' is-started' : '';
    let count = `${done}/${total}`;
    let spoken = `${done} von ${total} beantwortet`;
    if (!section) {
      [state, count, spoken] = [' is-new', 'neu', 'noch nicht geöffnet'];
    } else if (section.status === 'scored') {
      [state, count, spoken] = [' is-closed', 'abgegeben', 'schon abgegeben'];
    }
    return `
      <button type="button" class="mx-teil${active ? ' is-active' : ''}${state}" data-action="teil" data-section="${key}"
        ${active ? 'aria-current="step"' : ''} aria-label="${escapeHTML(SECTION_LABELS[key].short)}, ${spoken}">
        <span class="mx-teil-name">${escapeHTML(SECTION_LABELS[key].tab)}</span>
        <span class="mx-teil-count">${count}</span>
        <span class="mx-teil-meter" aria-hidden="true"><span style="width:${total ? Math.round((done / total) * 100) : 0}%"></span></span>
      </button>`;
  },

  /* Footer: the previous and next Teil and how much of the paper is answered. */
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
    if (progress && this.current === 'schreiben') {
      progress.textContent = `${countWords(this.answers.schreiben?.text)} Wörter geschrieben`;
    } else if (progress) {
      const sections = this.paper.sections;
      const done = sections.reduce((sum, section) => sum + answeredCount(section, this.answers[section.section]), 0);
      const total = sections.reduce((sum, section) => sum + itemTotal(section), 0);
      progress.textContent = `${done} von ${total} beantwortet`;
    }
  },

  async openSection(key, { retry = false } = {}) {
    if (!key || !this.paper || this.submitting) return;
    if (this.current !== key || this.view !== 'paper') {
      if (this.view === 'paper') this.rememberScroll();
      this.stopClip();
      this.current = key;
      this.storeDraft();
      this.renderPaper();
    }
    if (retry) delete this.errors[key];
    const body = this.root.querySelector('#mx-body');
    if (!this.sectionOf(key)?.content) {
      const label = SECTION_LABELS[key].short;
      if (body) body.innerHTML = `
        <div class="mx-wait">
          <span class="mx-spinner" aria-hidden="true"></span>
          <p><strong>Mira erstellt ${escapeHTML(label)} …</strong></p>
          <p class="mx-muted">Neue Texte im telc-Format, dann prüft eine zweite KI jede Lösung. Das dauert bis zu einer Minute.</p>
        </div>`;
      await this.prepare(key);
      if (this.current !== key || !this.paper) return; // the learner moved on meanwhile
      this.renderTeilNav();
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

  /* In a full paper the next Teil is written in the background if it is still missing
     (after a reload). Practice writes only what the learner opens: each Teil costs a call. */
  prefetchNext(key) {
    if (this.paper.mode !== 'full') return;
    const order = this.visibleSections();
    const next = order[order.indexOf(key) + 1];
    if (next && !this.sectionOf(next)?.content && !this.errors[next]) void this.prepare(next);
  },

  renderSection() {
    const body = this.root.querySelector('#mx-body');
    const section = this.sectionOf(this.current);
    if (!body) return;
    if (!section?.content) {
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
    if (section.status === 'scored') this.lockSection(body);
    this.refreshUsage(section.section);
    this.restoreScroll();
    if (section.skill === 'hoeren') void this.refreshSpeaker();
  },

  /* A Teil already handed in (a paper begun before every module was open) is read-only. */
  lockSection(body) {
    body.querySelector('.mx-teil-head')?.insertAdjacentHTML('beforeend',
      '<p class="mx-notice-inline">Schon abgegeben: nur zum Ansehen.</p>');
    body.querySelectorAll('select[data-number], [data-action="answer"], [data-action="task"], textarea')
      .forEach(control => { control.disabled = true; });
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

  /* Hand in the paper. In practice only the Teile with answers are evaluated (with none,
     the Teil on screen, to see its solutions). */
  async submitCurrent() {
    if (!this.paper || this.submitting) return;
    const practice = this.paper.mode === 'practice';
    let handing = this.paper.sections.filter(section => section.status !== 'scored');
    if (practice) {
      const worked = handing.filter(section => answeredCount(section, this.answers[section.section]) > 0);
      handing = worked.length ? worked : handing.filter(section => section.section === this.current && section.content);
    }
    if (!handing.length) {
      this.showNotice('Dieser Teil ist noch nicht fertig. Beantworte zuerst eine Aufgabe.');
      return;
    }
    const missing = handing.reduce((sum, section) => sum + itemTotal(section) - answeredCount(section, this.answers[section.section]), 0);
    const scope = practice && this.paper.sections.length > 1
      ? `Ausgewertet wird: ${handing.map(section => SECTION_LABELS[section.section].short).join(', ')}. ` : '';
    const ask = missing
      ? `${scope}${missing} Aufgabe(n) sind noch ohne Antwort. Trotzdem abgeben? Danach kannst du nichts mehr ändern.`
      : `${scope}Abgeben? Danach kannst du nichts mehr ändern.`;
    if (!this.expiring && !this.win.confirm?.(ask)) return;
    await this.handIn(handing.map(section => section.section));
  },

  async handIn(keys) {
    this.submitting = true;
    const button = this.root.querySelector('#mx-submit');
    const label = button?.innerHTML;
    if (button) {
      button.disabled = true;
      button.textContent = keys.includes('schreiben') ? 'Mira bewertet deinen Text …' : 'Wird ausgewertet …';
    }
    try {
      this.stopClip();
      const paper = await this.submitSections(keys);
      if (!paper) {
        if (button) button.innerHTML = label;
        return;
      }
      this.paper = paper;
      this.stopClock();
      this.clearDraft();
      this.renderResults();
    } finally {
      this.submitting = false;
      this.expiring = false;
      const again = this.root.querySelector('#mx-submit');
      if (again) again.disabled = false;
    }
  },
};
