/* Modelltest exam screen: the full-height layout while a paper runs (focus mode hides the
   app's sidebar and header), the reading text size, the "Text | Aufgaben" switch on narrow
   screens, which choices are already used (each headline / ad / word once), and the
   scroll position of every Teil. Text size and focus are device preferences (not learner
   data), so they stay out of ACCOUNT_SCOPED_KEYS. */

import { escapeHTML } from '../shared/html.js';

export const TEXT_SIZES = Object.freeze([15, 16, 17, 18, 20, 22]);
export const TEXT_SIZE_KEY = 'sprechly_mock_exam_text_size';
export const FOCUS_KEY = 'sprechly_mock_exam_focus';
const DEFAULT_SIZE = 2; // 17 px

/* Two panes side by side (one at a time on narrow screens) with their switch. */
export function splitView(key, view, material, tasks) {
  const tab = (name, label) => `
    <button type="button" class="mx-switch-btn${view === name ? ' is-active' : ''}" data-action="pane" data-pane="${name}"
      role="tab" aria-selected="${view === name}">${escapeHTML(label)}</button>`;
  return `
    <div class="mx-switch" role="tablist" aria-label="Ansicht">${tab('material', material.label)}${tab('tasks', tasks.label)}</div>
    <div class="mx-split" data-view="${view}">
      <div class="mx-pane mx-pane--material" data-scroll="${key}:material" tabindex="-1" aria-label="${escapeHTML(material.label)}">${material.html}</div>
      <div class="mx-pane mx-pane--tasks" data-scroll="${key}:tasks" tabindex="-1" aria-label="${escapeHTML(tasks.label)}">${tasks.html}</div>
    </div>`;
}

export function singleView(key, html, extraClass = '') {
  return `<div class="mx-single"><div class="mx-pane mx-pane--single ${extraClass}" data-scroll="${key}:single" tabindex="-1">${html}</div></div>`;
}

/* "→ 14" next to a headline, ad or word that an answer already uses. */
export function usageMark(letter) {
  return `<span class="mx-used" data-used="${letter}" aria-live="off"></span>`;
}

export const layout = {
  readPreference(key, fallback) {
    try {
      const value = this.win.localStorage?.getItem(key);
      return value === null || value === undefined ? fallback : value;
    } catch (_) {
      return fallback;
    }
  },

  writePreference(key, value) {
    try { this.win.localStorage?.setItem(key, String(value)); } catch (_) { /* blocked: keep it for this visit */ }
  },

  textSizeIndex() {
    const stored = Number(this.readPreference(TEXT_SIZE_KEY, DEFAULT_SIZE));
    return Number.isInteger(stored) && stored >= 0 && stored < TEXT_SIZES.length ? stored : DEFAULT_SIZE;
  },

  applyTextSize() {
    this.root.style?.setProperty?.('--mx-read', `${TEXT_SIZES[this.textSizeIndex()]}px`);
    const index = this.textSizeIndex();
    const smaller = this.root.querySelector('[data-action="text-smaller"]');
    const larger = this.root.querySelector('[data-action="text-larger"]');
    if (smaller) smaller.disabled = index === 0;
    if (larger) larger.disabled = index === TEXT_SIZES.length - 1;
  },

  changeTextSize(step) {
    const index = Math.min(TEXT_SIZES.length - 1, Math.max(0, this.textSizeIndex() + step));
    this.writePreference(TEXT_SIZE_KEY, index);
    this.applyTextSize();
    this.announce(`Textgröße ${TEXT_SIZES[index]} Pixel.`);
  },

  get focusMode() {
    return this.readPreference(FOCUS_KEY, '1') !== '0';
  },

  toggleFocus() {
    this.writePreference(FOCUS_KEY, this.focusMode ? '0' : '1');
    this.setExamChrome(true);
  },

  /* While a paper runs the tab is a full-height exam screen; focus hides the app around it. */
  setExamChrome(on) {
    const pane = this.root.closest?.('.tab-content');
    pane?.classList.toggle('mx-host-exam', on);
    const focus = on && this.focusMode;
    this.win.document?.body?.classList.toggle('mx-focus', focus);
    const button = this.root.querySelector('[data-action="focus"]');
    if (button) {
      button.setAttribute('aria-pressed', String(focus));
      button.title = focus ? 'Menü wieder einblenden' : 'Menü ausblenden und nur die Prüfung zeigen';
    }
  },

  /* Narrow screens show one pane at a time; the choice is kept per Teil. */
  showPane(name) {
    if (!this.current) return;
    this.paneView[this.current] = name;
    const split = this.root.querySelector('.mx-split');
    if (split) split.dataset.view = name;
    this.root.querySelectorAll('[data-action="pane"]').forEach(button => {
      const active = button.dataset.pane === name;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-selected', String(active));
    });
  },

  /* Item numbers per used letter, e.g. { b: [14], x: [12, 19] }. */
  usage(sectionKey) {
    const used = {};
    for (const [number, letter] of Object.entries(this.answers[sectionKey] || {})) {
      if (!/^\d+$/.test(number) || !letter) continue;
      (used[letter] = used[letter] || []).push(Number(number));
    }
    return used;
  },

  refreshUsage(sectionKey) {
    if (sectionKey !== this.current) return;
    const used = this.usage(sectionKey);
    this.root.querySelectorAll('[data-used]').forEach(mark => {
      const numbers = used[mark.dataset.used] || [];
      mark.textContent = numbers.length ? `→ ${numbers.sort((a, b) => a - b).join(', ')}` : '';
      mark.closest('.mx-ref')?.classList.toggle('is-used', numbers.length > 0);
      mark.closest('.mx-ref')?.classList.toggle('is-twice', numbers.length > 1);
    });
    this.root.querySelectorAll('[data-item]').forEach(item => {
      item.classList.toggle('is-answered', Boolean(this.answers[sectionKey]?.[item.dataset.item]));
    });
  },

  rememberScroll() {
    this.root.querySelectorAll('[data-scroll]').forEach(pane => { this.scrolls[pane.dataset.scroll] = pane.scrollTop; });
  },

  restoreScroll() {
    this.root.querySelectorAll('[data-scroll]').forEach(pane => {
      pane.scrollTop = this.scrolls[pane.dataset.scroll] || 0;
    });
  },
};
