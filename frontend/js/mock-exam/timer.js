/* Modelltest clock: each time block of a full paper (90 min Lesen + Sprachbausteine,
   Hören, 30 min Schreiben) runs from its start; at zero the block is handed in. The
   start of each block is kept in the draft, so a reload does not reset the time. */

import { blockOf, deadlineFor, formatClock } from './model.js';

const WARNINGS = [10 * 60 * 1000, 60 * 1000];

export const timer = {
  startBlockFor(sectionKey) {
    const block = blockOf(this.paper, sectionKey);
    if (!block) return;
    this.blockStarts[block.id] = this.blockStarts[block.id] || Date.now();
    this.deadline = deadlineFor(this.blockStarts[block.id], block.minutes);
    this.warned = new Set();
    this.storeDraft();
    this.win.clearInterval?.(this.clockTimer);
    this.clockTimer = this.win.setInterval?.(() => this.updateClock(), 1000);
    this.updateClock();
  },

  stopClock() {
    this.win.clearInterval?.(this.clockTimer);
    this.clockTimer = null;
    this.deadline = null;
  },

  updateClock() {
    // Two clocks: in the bar, and in the footer on phones (where the bar scrolls away).
    const clocks = [...this.root.querySelectorAll('[data-clock]')];
    if (!this.deadline) {
      clocks.forEach(clock => { clock.hidden = true; });
      return;
    }
    const left = this.deadline - Date.now();
    for (const clock of clocks) {
      clock.hidden = false;
      clock.textContent = formatClock(left);
      clock.classList.toggle('mx-clock--warn', left <= WARNINGS[0]);
      clock.classList.toggle('mx-clock--last', left <= WARNINGS[1]);
    }
    for (const mark of WARNINGS) {
      if (left <= mark && left > 0 && !this.warned?.has(mark)) {
        this.warned.add(mark);
        this.announce(mark === 60 * 1000 ? 'Noch eine Minute.' : `Noch ${Math.round(mark / 60000)} Minuten.`);
      }
    }
    if (left <= 0 && !this.expiring && !this.submitting && this.view === 'paper') {
      this.expiring = true;
      this.announce('Die Zeit ist um. Der Teil wird abgegeben.');
      void this.submitCurrent();
    }
  },
};
