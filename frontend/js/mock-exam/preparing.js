/* Modelltest: before the clock starts, every Teil of the paper is written (four at a time)
   and the Hören audio is loaded, so the learner never waits between Teile. A full paper
   starts when the learner presses "Prüfung beginnen"; a practice paper opens by itself as
   soon as one of its Teile is written (further Teile are written when switched to).
   A Teil that fails is tried once more on its own, then offered with a retry button. When
   the learner's key is refused (no key, limit reached, no credit: HTTP 403) the preparation
   stops and says so once, instead of failing every Teil. */

import { escapeHTML } from '../shared/html.js';
import { SECTION_LABELS } from './model.js';

// Browsers open about six connections per host: leave room for autosaves and audio.
export const PARALLEL_PREPARES = 4;

export const preparing = {
  /* Teile that still need the server: not written yet, or Hören audio not loaded. */
  unpreparedSections() {
    return (this.paper?.sections || [])
      .filter(section => section.status !== 'scored')
      .filter(section => !section.content || !this.audioReady(section))
      .map(section => section.section);
  },

  audioReady(section) {
    if (section.skill !== 'hoeren' || !section.content) return true;
    return section.content.clips.every(clip => this.audio.loaded.has(this.clipKey(section.section, clip.index)));
  },

  /* Write every missing Teil and load its audio; `quiet` keeps the current screen (the paper
     already started, e.g. after a reload). */
  async prepareAll({ quiet = false } = {}) {
    if (!this.paper) return;
    const paperId = this.paper.id;
    if (!quiet) {
      this.view = 'preparing';
      this.renderPreparing();
    }
    this.accountProblem = null;
    const queue = this.unpreparedSections().filter(key => !this.errors[key]);
    const worker = async () => {
      while (queue.length && this.paper?.id === paperId && !this.accountProblem) {
        await this.prepareOne(queue.shift(), paperId);
        if (this.view === 'preparing') this.renderPreparing();
      }
    };
    await Promise.all(Array.from({ length: PARALLEL_PREPARES }, worker));
    if (this.paper?.id !== paperId || this.view !== 'preparing') return;
    if (this.paper.mode === 'practice' && this.paper.sections.some(section => section.content)) this.beginPaper();
    else this.renderPreparing();
  },

  async prepareOne(key, paperId) {
    if (!this.sectionOf(key)?.content) {
      const status = await this.prepare(key);
      if (status === 403 && this.errors[key]) {
        this.accountProblem = this.errors[key]; // the same for every Teil: say it once
        delete this.errors[key];
        return;
      }
      if (this.errors[key] && this.paper?.id === paperId) {
        delete this.errors[key]; // one quiet second try (a doubtful key, a provider hiccup); never without a key
        await this.prepare(key);
      }
    }
    if (this.paper?.id === paperId && this.sectionOf(key)?.content) await this.preloadAudio(key, paperId);
  },

  /* Fetch each Hören text once now; plays use this copy (the server counts the download). */
  async preloadAudio(key, paperId) {
    const section = this.sectionOf(key);
    if (section?.skill !== 'hoeren') return;
    for (const clip of section.content.clips) {
      if (this.paper?.id !== paperId) return;
      await this.loadClip(key, clip.index, paperId);
    }
  },

  /* A full paper counts every download against the telc plays, so a second preparation run
     ("Noch einmal") waits for the download that is already running. */
  loadClip(key, index, paperId) {
    const clipKey = this.clipKey(key, index);
    const { loaded, pending } = this.audio;
    if (loaded.has(clipKey)) return Promise.resolve();
    if (!pending.has(clipKey)) {
      pending.set(clipKey, this.fetchClip(key, index, paperId).finally(() => pending.delete(clipKey)));
    }
    return pending.get(clipKey);
  },

  async fetchClip(key, index, paperId) {
    const clipKey = this.clipKey(key, index);
    try {
      const resp = await this.fetchImpl(`/api/mira/mock-exam/papers/${paperId}/sections/${key}/clips/${index}/audio`);
      if (resp.ok && this.paper?.id === paperId) this.audio.urls[clipKey] = this.win.URL.createObjectURL(await resp.blob());
    } catch (err) {
      console.warn('[Modelltest] Audio preload failed:', err);
    }
    // Loaded, or failed: then the browser's own voice reads it when played (no endless wait).
    this.audio.loaded.add(clipKey);
    if (this.view === 'preparing') this.renderPreparing();
  },

  retryPreparing(key) {
    if (key) delete this.errors[key];
    this.preparation = this.prepareAll();
  },

  /* Start the paper: the clock of a full paper runs from now. */
  beginPaper() {
    const open = this.paper.sections.filter(section => section.status !== 'scored');
    const first = (this.paper.mode === 'practice' && open.find(section => section.content)) || open[0];
    if (!first) return;
    this.view = 'paper';
    this.startClock();
    void this.openSection(first.section);
  },

  renderPreparing() {
    this.setExamChrome(false);
    const sections = this.paper.sections.filter(section => section.status !== 'scored');
    const ready = sections.filter(section => section.content && this.audioReady(section)).length;
    const waiting = this.unpreparedSections().filter(key => !this.errors[key]).length;
    const full = this.paper.mode === 'full';
    const rows = sections.map(section => {
      const key = section.section;
      const label = SECTION_LABELS[key];
      let state = '<span class="mx-prep-state"><span class="mx-spinner mx-spinner--small" aria-hidden="true"></span>wird erstellt</span>';
      if (this.accountProblem && !section.content) {
        state = '<span class="mx-prep-state">wartet</span>';
      } else if (this.errors[key]) {
        state = `<span class="mx-prep-state mx-prep-state--error">${escapeHTML(this.errors[key])}
          <button type="button" class="mx-btn" data-action="prepare-retry" data-section="${key}">Noch einmal</button></span>`;
      } else if (section.content && !this.audioReady(section)) {
        state = '<span class="mx-prep-state"><span class="mx-spinner mx-spinner--small" aria-hidden="true"></span>Hörtexte werden geladen</span>';
      } else if (section.content) {
        state = '<span class="mx-prep-state mx-prep-state--done">✓ bereit</span>';
      }
      return `<li class="mx-prep-row mx-prep-row--${label.skill}"><span class="mx-prep-name">${escapeHTML(label.short)}</span>${state}</li>`;
    }).join('');
    const allReady = ready === sections.length;
    const blocked = this.accountProblem
      ? `<div class="mx-prep-blocked" role="alert"><p><strong>${escapeHTML(this.accountProblem)}</strong></p>
           <button type="button" class="mx-btn" data-action="prepare-retry">Noch einmal versuchen</button></div>`
      : '';
    const hint = allReady
      ? (full ? 'Alles ist bereit. Ab „Prüfung beginnen“ läuft eine Uhr für alle Module; du wechselst frei zwischen ihnen.' : 'Alles ist bereit.')
      : waiting
        ? 'Mira schreibt alle Teile neu und eine zweite KI prüft jede Lösung. Das dauert meist ein bis zwei Minuten; die Zeit läuft noch nicht.'
        : 'Ein Teil konnte nicht erstellt werden. Versuche ihn noch einmal.';
    this.root.innerHTML = `
      <div class="mx-prep">
        <p class="mx-live" aria-live="polite"></p>
        <header class="mx-bar">
          <button type="button" class="mx-link" data-action="home">← Übersicht</button>
          <div class="mx-bar-title">
            <span class="mx-kicker">telc Deutsch ${escapeHTML(this.paper.level)} · Schriftliche Prüfung</span>
            <strong>${full ? 'Prüfung wird vorbereitet' : 'Übung wird vorbereitet'}</strong>
          </div>
        </header>
        <section class="mx-card mx-prep-card">
          <p class="mx-prep-count"><strong>${ready} von ${sections.length}</strong> Teilen bereit</p>
          <progress class="mx-prep-bar" max="${sections.length}" value="${ready}">${ready} / ${sections.length}</progress>
          ${blocked}
          <ul class="mx-prep-list">${rows}</ul>
          <p class="mx-muted">${escapeHTML(hint)}</p>
          ${allReady ? this.downloadsHTML() : ''}
          ${full ? `<button type="button" class="mx-btn mx-btn--primary mx-start-btn" data-action="begin"${allReady ? '' : ' disabled'}>Prüfung beginnen</button>` : ''}
        </section>
      </div>`;
  },
};
