/* The Tafel beside a conversation: learner corrections, sentence marks and notifications. */

export const liveTafel = {
  showCorrectionOnTafel(correction) {
    if (!this.whiteboard || !correction) return;
    this.pendingWhiteboardCorrection = correction;
    this.switchTab('whiteboard');
  },

  bindLiveTafelEvents() {
    const btnToggle = document.getElementById('btn-toggle-live-tafel');
    const btnClose = document.getElementById('btn-close-live-tafel');

    if (btnToggle) {
      btnToggle.addEventListener('click', () => {
        this.toggleLiveTafel();
      });
    }

    if (btnClose) {
      btnClose.addEventListener('click', () => {
        this.toggleLiveTafel(false);
      });
    }
  },

  toggleLiveTafel(forceOpen = null) {
    const col = document.getElementById('live-scratchpad-column');
    const btn = document.getElementById('btn-toggle-live-tafel');
    const mount = document.getElementById('live-tafel-mount');
    const wbContainer = document.getElementById('whiteboard-canvas-container');
    const defaultPane = document.getElementById('pane-whiteboard');

    if (!col || !mount || !wbContainer) return;

    const isCurrentlyOpen = col.style.display !== 'none';
    const shouldOpen = forceOpen !== null ? forceOpen : !isCurrentlyOpen;

    if (shouldOpen) {
      col.style.display = 'flex';
      mount.appendChild(wbContainer);
      if (btn) btn.classList.add('active');
    } else {
      col.style.display = 'none';
      if (defaultPane && wbContainer.parentElement !== defaultPane) {
        defaultPane.appendChild(wbContainer);
      }
      if (btn) btn.classList.remove('active');
    }
    this.renderLiveTafelButton();

    if (this.whiteboard) {
      setTimeout(async () => {
        this.whiteboard.resizeCanvas();
        this.whiteboard.updateTransform();
        if (shouldOpen) {
          // The Live-Tafel during a conversation always shows this session.
          await this.whiteboard.showSession(this.whiteboard.currentSessionId);
          this.drawMissingTafelCorrections({ animate: true });
          this.markTafelSeen();
        }
      }, 100);
    }
  },

  isLiveTafelOpen() {
    const col = document.getElementById('live-scratchpad-column');
    return Boolean(col && col.style.display !== 'none');
  },

  renderLiveTafelButton() {
    const btn = document.getElementById('btn-toggle-live-tafel');
    const unseen = this.unseenTafelIds.size;
    document.getElementById('tab-nav-whiteboard')?.classList.toggle('has-unseen-correction', unseen > 0);
    if (!btn) return;
    btn.textContent = this.isLiveTafelOpen() ? '📋 Tafel geöffnet' : '📋 Live-Tafel';
    if (unseen) {
      const badge = document.createElement('span');
      badge.className = 'tafel-badge';
      badge.textContent = String(unseen);
      badge.setAttribute('aria-label', `${unseen} neue Korrektur${unseen === 1 ? '' : 'en'}`);
      btn.appendChild(badge);
    }
  },

  isTafelVisible() {
    return this.isLiveTafelOpen() || Boolean(document.getElementById('pane-whiteboard')?.classList.contains('active'));
  },

  // Is this page's own session on the board right now (not an earlier one)?
  isCurrentTafelVisible() {
    return this.isTafelVisible() && Boolean(this.whiteboard?.isShowingCurrentSession());
  },

  /* A correction of the learner's own sentence (Einfach Reden live/typed, or a finished
     B1 round). It goes straight onto the Tafel, puts a small dot under the sentence and
     shows a short notification; it never interrupts the conversation. */
  handleLearnerCorrection(correction, { row = null, notify = true } = {}) {
    if (!correction?.id || !correction.fixes?.length) return;
    const isNew = !this.tafelCorrections.has(correction.id);
    this.tafelCorrections.set(correction.id, correction);
    if (row) this.addTafelMark(row, [correction]);
    if (!isNew) return;
    if (this.isCurrentTafelVisible()) {
      this.whiteboard.drawLearnerCorrection(correction);
    } else {
      this.unseenTafelIds.add(correction.id);
      this.renderLiveTafelButton();
    }
    if (notify) this.showTafelToast([correction]);
  },

  /* The smallest marker under a sentence: a red dot linking to its Tafel card. */
  addTafelMark(row, corrections) {
    if (!row || !corrections.length) return;
    let mark = row.querySelector(':scope > .tafel-mark');
    if (!mark) {
      mark = document.createElement('button');
      mark.type = 'button';
      mark.className = 'tafel-mark';
      mark.addEventListener('click', event => {
        event.stopPropagation();
        this.openTafelAt(mark.dataset.tafelId);
      });
      row.appendChild(mark);
    }
    const ids = new Set([...(mark.dataset.tafelIds || '').split(' ').filter(Boolean), ...corrections.map(c => c.id)]);
    const fixCount = [...ids].reduce((sum, id) => sum + (this.tafelCorrections.get(id)?.fixes?.length || 0), 0) || ids.size;
    mark.dataset.tafelIds = [...ids].join(' ');
    mark.dataset.tafelId = [...ids][0];
    const tip = `${fixCount === 1 ? 'Ein Fehler' : `${fixCount} Fehler`} in diesem Satz · an der Tafel ansehen`;
    mark.dataset.tip = tip;
    mark.setAttribute('aria-label', tip);
  },

  /* Open the Tafel tab on one correction and replay Mira's red-pen correction. */
  openTafelAt(correctionId) {
    this.pendingTafelFocusId = correctionId || null;
    this.hideTafelToast();
    this.switchTab('whiteboard');
  },

  drawMissingTafelCorrections({ animate = false } = {}) {
    if (!this.whiteboard?.isShowingCurrentSession()) return;
    for (const [id, correction] of this.tafelCorrections) {
      if (!this.whiteboard.items.has(id)) this.whiteboard.drawLearnerCorrection(correction, { animate });
    }
  },

  markTafelSeen() {
    this.unseenTafelIds.clear();
    this.renderLiveTafelButton();
    this.hideTafelToast();
  },

  showTafelToast(corrections, { title = null } = {}) {
    let toast = document.getElementById('tafel-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'tafel-toast';
      toast.className = 'tafel-toast';
      toast.setAttribute('role', 'status');
      toast.setAttribute('aria-live', 'polite');
      document.body.appendChild(toast);
    }
    const escape = (value) => String(value ?? '').replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
    const fixes = corrections.flatMap(correction => correction.fixes);
    const heading = title || `${fixes.length === 1 ? 'Ein Fehler' : `${fixes.length} Fehler`} an der Tafel`;
    const summary = fixes.slice(0, 2).map(fix => `<s>${escape(fix.wrong)}</s> → ${escape(fix.right)}`).join(' · ');
    toast.innerHTML = `
      <span class="tafel-toast-icon" aria-hidden="true">✏️</span>
      <p class="tafel-toast-body"><strong>${escape(heading)}</strong> <span class="tafel-toast-fix">${summary}</span></p>
      <button type="button" class="tafel-toast-open">Ansehen</button>
      <button type="button" class="tafel-toast-close" aria-label="Schließen">×</button>`;
    toast.hidden = false;
    const focusId = corrections[corrections.length - 1]?.id;
    toast.querySelector('.tafel-toast-open').addEventListener('click', () => this.openTafelAt(focusId));
    toast.querySelector('.tafel-toast-close').addEventListener('click', () => this.hideTafelToast());
    clearTimeout(this.tafelToastTimer);
    this.tafelToastTimer = setTimeout(() => this.hideTafelToast(), 6000);
  },

  hideTafelToast() {
    clearTimeout(this.tafelToastTimer);
    const toast = document.getElementById('tafel-toast');
    if (toast) toast.hidden = true;
  },

  bindWhiteboardEvents() {
    window.addEventListener('mira:ask-whiteboard', (e) => {
      const detail = e.detail || {};
      const noteContent = detail.content || '';
      console.log("[MiraApp] Received ask-whiteboard event:", detail);

      // Switch to conversation tab so the student can chat with Mira about the board item
      if (this.switchTab('conversation') === false) return;

      const userQuestion = `Mira, kannst du mir diesen Punkt von der Tafel noch einmal genauer erklären: "${noteContent}"?`;
      this.handleUserMessage(userQuestion);
    });
  },
};
