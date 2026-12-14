/* Tabs and the B1/B2 training level (header switch) with the texts that follow it. */

export const navigation = {
  bindNavigation() {
    const navButtons = document.querySelectorAll('.nav-tab');
    navButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        this.switchTab(tab);
      });
    });
  },

  switchTab(tabName) {
    // Leaving the exam tab ends a running round; ask first instead of ending it silently.
    if (tabName !== 'b1-exam' && this.exam?.isExamRunning
      && !confirm(`Deine ${this.examLevel}-Runde läuft noch. Wenn du wechselst, wird sie beendet (das Gespräch bleibt gespeichert). Trotzdem wechseln?`)) {
      return false;
    }
    document.querySelectorAll('.nav-tab').forEach(b => {
      b.classList.toggle('active', b.dataset.tab === tabName);
      if (b.dataset.tab === tabName) b.setAttribute('aria-current', 'page');
      else b.removeAttribute('aria-current');
    });
    const pageTitle = document.querySelector(`.nav-tab[data-tab="${tabName}"]`)?.dataset.pageTitle;
    const title = document.getElementById('page-title');
    if (title && pageTitle) title.textContent = pageTitle;
    document.querySelectorAll('.tab-content').forEach(p => {
      p.classList.toggle('active', p.id === `pane-${tabName}`);
    });

    if (tabName === 'b1-exam') {
      if (this.live?.active || this.live?.connecting) this.live.stop();
    } else if (this.exam?.isExamRunning) {
      this.exam.stopExam();
    }

    if (tabName === 'today') {
      void this.loadToday();
    } else if (tabName === 'conversation') {
      // The history was filled while this tab was hidden, where it cannot scroll.
      this.scrollToBottom();
    } else if (tabName === 'settings') {
      void this.live?.refreshMicrophones();
    } else if (tabName === 'srs') {
      this.loadSRSData();
    } else if (tabName === 'mock-exam') {
      void this.mockExam?.open();
    } else if (tabName === 'bausteine') {
      void this.bausteine?.open();
    } else if (tabName === 'grammatik') {
      this.grammatik?.open();
    } else if (tabName === 'whiteboard' && this.whiteboard) {
      const defaultPane = document.getElementById('pane-whiteboard');
      const wbContainer = document.getElementById('whiteboard-canvas-container');
      if (defaultPane && wbContainer && wbContainer.parentElement !== defaultPane) {
        defaultPane.appendChild(wbContainer);
      }
      const correctionToShow = this.pendingWhiteboardCorrection || null;
      this.pendingWhiteboardCorrection = null;
      const focusId = this.pendingTafelFocusId || [...this.unseenTafelIds].pop() || null;
      this.pendingTafelFocusId = null;
      setTimeout(async () => {
        this.whiteboard.resizeCanvas();
        // Open the session that holds the correction to show: this page's corrections
        // are in this session; a dot under an older B1 round opens that round's session.
        let sessionId = this.whiteboard.viewSessionId;
        if (focusId && this.tafelCorrections.has(focusId)) {
          sessionId = this.whiteboard.currentSessionId;
        } else if (focusId) {
          if (!this.whiteboard.sessionContaining(focusId)) await this.whiteboard.loadSessions();
          sessionId = this.whiteboard.sessionContaining(focusId) || sessionId;
        }
        this.whiteboard.viewSessionId = sessionId;
        this.whiteboard.renderSessionPicker();
        await this.whiteboard.loadBoardItems();
        // Corrections from this page that the server has not saved yet still belong here.
        this.drawMissingTafelCorrections();
        this.markTafelSeen();
        if (correctionToShow) this.whiteboard.showCorrection(correctionToShow);
        else if (focusId) this.whiteboard.focusLearnerCorrection(focusId);
      }, 50);
    }
  },

  bindExamLevelEvents() {
    document.querySelectorAll('.exam-level-btn').forEach(button => {
      button.addEventListener('click', () => void this.setExamLevel(button.dataset.examLevel));
    });
  },

  async loadExamLevel() {
    try {
      const resp = await fetch('/api/mira/character');
      if (resp.ok) {
        const char = await resp.json();
        this.examLevel = char.exam_level === 'B2' ? 'B2' : 'B1';
        this.cefrLevel = char.cefr_level || this.cefrLevel;
      }
    } catch (err) {
      console.warn('[MiraApp] Could not load the training level:', err);
    }
    this.applyExamLevelTexts();
  },

  // Every label that names the level or the learner ({level}, {name}), the nav titles
  // and the header switch.
  applyExamLevelTexts() {
    const level = this.examLevel;
    const name = this.learnerName;
    document.querySelectorAll('[data-level-text]').forEach(el => {
      const text = el.dataset.levelText.replaceAll('{level}', level);
      el.textContent = name ? text.replaceAll('{name}', name)
        : text.replace(/[ ,·]*\{name\}/g, '').trim();
    });
    const mark = document.getElementById('sidebar-user-mark');
    if (mark) {
      mark.textContent = name ? name.split(/\s+/).map(part => part[0]).join('').slice(0, 2).toUpperCase() : '';
      mark.title = name;
    }
    document.querySelectorAll('[data-level-title]').forEach(el => {
      el.title = el.dataset.levelTitle.replaceAll('{level}', level);
    });
    document.querySelectorAll('[data-level-page-title]').forEach(el => {
      const title = el.dataset.levelPageTitle.replaceAll('{level}', level);
      el.dataset.pageTitle = title;
      el.setAttribute('aria-label', title);
      el.title = title;
      if (el.classList.contains('active')) {
        const heading = document.getElementById('page-title');
        if (heading) heading.textContent = title;
      }
    });
    document.querySelectorAll('.exam-level-btn').forEach(button => {
      const active = button.dataset.examLevel === level;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    });
    document.documentElement.dataset.examLevel = level;
    this.renderLearnerLevel();
    this.renderTalkHelp();
  },

  renderLearnerLevel() {
    const tag = document.getElementById('header-learner-level');
    if (!tag) return;
    const current = this.cefrLevel || 'A2';
    tag.textContent = current === this.examLevel ? current : `${current} → ${this.examLevel}`;
    tag.title = `Aktuelles Niveau ${current} · Training für ${this.examLevel}`;
  },

  /* Switch the whole app between B1 and B2 training. Nothing else to choose: the exam
     module and Einfach Reden (Mira's level and the exam scenarios) follow. */
  async setExamLevel(level) {
    const next = level === 'B2' ? 'B2' : 'B1';
    if (next === this.examLevel || this.examLevelSwitching) return;
    if (this.exam?.isExamRunning
      && !confirm(`Deine ${this.examLevel}-Runde läuft noch. Beim Wechsel zu ${next} wird sie beendet (das Gespräch bleibt gespeichert). Trotzdem wechseln?`)) {
      return;
    }
    this.examLevelSwitching = true;
    try {
      const resp = await fetch('/api/mira/character', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ exam_level: next })
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      // A running conversation was set up for the old level; the next one uses the new one.
      if (this.live?.active || this.live?.connecting) this.live.stop();
      this.examLevel = next;
      this.applyExamLevelTexts();
      await Promise.allSettled([
        this.exam?.setLevel(next),
        this.mockExam?.setLevel(next),
        this.bausteine?.setLevel(next),
        this.loadActiveScenario(),
      ]);
      this.showLevelToast(next);
    } catch (err) {
      console.error('[MiraApp] Could not switch the training level:', err);
      alert('Das Trainingsniveau konnte nicht gewechselt werden. Bitte versuche es noch einmal.');
    } finally {
      this.examLevelSwitching = false;
    }
  },

  showLevelToast(level) {
    let toast = document.getElementById('level-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'level-toast';
      toast.className = 'level-toast';
      toast.setAttribute('role', 'status');
      toast.setAttribute('aria-live', 'polite');
      document.body.appendChild(toast);
    }
    toast.textContent = level === 'B2'
      ? 'B2-Training aktiv: Mündliche und Schriftliche Prüfung und Einfach Reden sind jetzt auf B2.'
      : 'B1-Training aktiv: Mündliche und Schriftliche Prüfung und Einfach Reden sind jetzt auf B1.';
    toast.hidden = false;
    clearTimeout(this.levelToastTimer);
    this.levelToastTimer = setTimeout(() => { toast.hidden = true; }, 4000);
  },
};
