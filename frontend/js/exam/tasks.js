/* The level (B1/B2), the Teile, their topics and the task sheet the learner sees. */
import { escapeHTML } from '../shared/html.js';

export const examTasks = {
  async loadExamTopics() {
    try {
      const res = await fetch(`/api/mira/exam/topics?level=${encodeURIComponent(this.level)}`);
      if (res.ok) {
        this.topicsData = await res.json();
        this.renderTeilCards();
      }
    } catch (err) {
      console.warn('[MiraB1Exam] Could not load exam topics:', err);
    }
  },

  /* Switch the whole exam module to B1 or B2: topics, Teil cards, rounds and reports.
     The caller has already asked before ending a running round. */
  async setLevel(level) {
    const next = level === 'B2' ? 'B2' : 'B1';
    if (this.isExamRunning) this.stopExam();
    this.level = next;
    this.currentTopicId = null;
    this.currentSession = null;
    this.viewingSession = null;
    this.lastReport = null;
    if (this.scorecardContainer) {
      this.scorecardContainer.innerHTML = '';
      this.scorecardContainer.style.display = 'none';
    }
    await this.loadExamTopics();
    this.switchTeil(1);
    this.updatePracticeRoundCount();
    if (this.historyContainer && this.historyContainer.style.display !== 'none') {
      void this.loadAndRenderHistory();
    }
  },

  // Teil cards above the task sheet: title, subtitle and time from the level's topics.
  renderTeilCards() {
    this.teilBtns?.forEach(card => {
      const tData = this.topicsData?.[card.dataset.teil];
      if (!tData) return;
      const title = card.querySelector('.teil-title');
      const subtitle = card.querySelector('.teil-subtitle');
      const duration = card.querySelector('.teil-duration-tag');
      if (title) title.textContent = tData.short_title || tData.title;
      if (subtitle) subtitle.textContent = tData.subtitle || '';
      if (duration) duration.textContent = `⏱ ${Math.round((tData.duration_seconds || 0) / 60)}:00 MIN`;
    });
  },

  // Selectable tasks of a Teil (B1 Teil 2/3, every B2 Teil); B1 Teil 1 has fixed prompts.
  teilItems(tData) {
    return tData?.topics || tData?.tasks || [];
  },

  setMode(mode) {
    if (this.isExamRunning) {
      if (!confirm('Moduswechsel beendet die aktuelle Prüfungssitzung. Fortfahren?')) return;
      this.stopExam();
    }
    this.activeMode = mode;
    this.modePartnerBtn?.classList.toggle('active', mode === 'partner');
    this.modeTeacherBtn?.classList.toggle('active', mode === 'teacher');
    this.modePartnerBtn?.setAttribute('aria-pressed', String(mode === 'partner'));
    this.modeTeacherBtn?.setAttribute('aria-pressed', String(mode === 'teacher'));
    this.renderTeilSheet();
  },

  switchTeil(teilNumber) {
    if (this.isExamRunning) {
      if (!confirm('Teil-Wechsel beendet die laufende Zeit. Fortfahren?')) return;
      this.stopExam();
    }
    this.activeTeil = teilNumber;
    this.currentSession = null;
    this.viewingSession = null;
    this.sessionTranscriptStartIndex = this.activeTranscript.length;
    this.editingTurnIndex = null;
    this.teilBtns.forEach(b => b.classList.toggle('active', parseInt(b.dataset.teil, 10) === teilNumber));

    // Set duration
    const tData = this.topicsData?.[String(teilNumber)] || this.topicsData?.[teilNumber];
    this.timerTotal = tData ? tData.duration_seconds : (teilNumber === 1 ? 120 : (teilNumber === 2 ? 300 : 360));
    this.timerRemaining = this.timerTotal;

    this.renderTeilSheet();
    this.updateTimerDisplay();
    this.ifRenderTranscript();
  },

  nextTeil() {
    const next = this.activeTeil < 3 ? this.activeTeil + 1 : 1;
    this.switchTeil(next);
  },

  getCurrentTopicTitle() {
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    const items = this.teilItems(tData);
    if (items.length) {
      const item = items.find(t => t.id === this.currentTopicId) || items[0];
      return item.title;
    }
    if (this.activeTeil === 1) return 'Kontaktaufnahme & Sich kennenlernen';
    return `${this.level} Prüfungssituation`;
  },

  renderTeilSheet() {
    if (!this.taskSheetContainer) return;
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    const modeLabel = this.activeMode === 'partner' ? '👥 Prüfungspartnerin' : '👩‍🏫 Prüfungstraining';

    let html = `
      <div class="task-sheet-header">
        <div>
          <span class="task-badge">telc-orientiert ${this.level} · Teil ${this.activeTeil}</span>
          <h3 style="font-size:1.15rem; margin-top:0.35rem; color:#f8fafc;">
            ${tData?.title || `Teil ${this.activeTeil}`}
          </h3>
          <p style="font-size:0.8rem; color:#94a3b8;">${tData?.format || ''}</p>
        </div>
        <div style="font-size:0.8rem; color:#38bdf8; font-weight:600;">
          Modus: ${modeLabel}
        </div>
      </div>
      <div class="exam-mode-guidance">
        ${this.activeMode === 'partner'
          ? 'Übe wie in der Prüfung: antworte in ganzen Sätzen und stelle auch selbst Rückfragen. Mira bleibt in der Rolle deiner Partnerin.'
          : `Mira übt mit dir, stellt eine unerwartete ${this.level}-Rückfrage und gibt immer nur einen Impuls. Wenn die Zeit endet, stoppt sie das Gespräch und hilft dir danach, Sätze, Wortschatz und Verben gezielt zu verbessern.`}
      </div>
    `;

    const items = this.teilItems(tData);
    if (!items.length) {
      const prompts = tData?.prompts || [];
      html += `
        <div class="task-prompts-grid">
          ${prompts.map(p => `
            <div class="prompt-item">
              <div class="prompt-item-label"><span>📌</span> ${p.label}</div>
              <div class="prompt-item-detail">${p.detail}</div>
            </div>
          `).join('')}
        </div>
      `;
    } else {
      if (!this.currentTopicId || !items.some(t => t.id === this.currentTopicId)) {
        this.currentTopicId = items[0]?.id;
      }
      const activeItem = items.find(t => t.id === this.currentTopicId) || items[0];
      html += `
        <div style="margin-bottom:1rem; display:flex; align-items:center; gap:0.75rem; flex-wrap:wrap;">
          <label for="exam-topic-select" style="font-size:0.85rem; color:#cbd5e1; font-weight:600;">${tData?.select_label || 'Thema auswählen:'}</label>
          <select id="exam-topic-select" class="task-topic-select" ${this.isExamRunning ? 'disabled' : ''}>
            ${items.map(t => `<option value="${t.id}" ${t.id === activeItem?.id ? 'selected' : ''}>${t.title}</option>`).join('')}
          </select>
        </div>
        ${activeItem?.situation ? `<p class="task-situation">${escapeHTML(activeItem.situation)}</p>` : ''}
        ${activeItem?.partner_input ? `<p class="task-situation"><strong>Miras Input:</strong> ${escapeHTML(activeItem.partner_input)}</p>` : ''}
        <div class="task-prompts-grid">
          ${activeItem?.subpoints?.map(sp => `
            <div class="prompt-item">
              <div class="prompt-item-label"><span>${tData?.point_icon || '💬'}</span> ${tData?.point_label || 'Punkt'}</div>
              <div class="prompt-item-detail">${sp}</div>
            </div>
          `).join('') || ''}
        </div>
      `;
    }

    // In-Exam Redemittel Spickzettel (Categorized Scaffold)
    const redemittelCats = tData?.redemittel_categories || [];
    if (redemittelCats.length) {
      html += `
        <div class="spickzettel-card">
          <button class="spickzettel-toggle" id="btn-toggle-spickzettel" type="button" aria-controls="spickzettel-body" aria-expanded="${this.isSpickzettelOpen}">
            <span>💡 ${this.level} Redemittel-Spickzettel (${redemittelCats.length} Kategorien)</span>
            <span id="spickzettel-arrow">${this.isSpickzettelOpen ? '▲' : '▼'}</span>
          </button>
          <div class="spickzettel-body" id="spickzettel-body" style="display: ${this.isSpickzettelOpen ? 'flex' : 'none'};">
            ${redemittelCats.map(cat => `
              <div>
                <div class="spickzettel-category-title">
                  <span>✨</span> ${cat.category}
                </div>
                <div class="spickzettel-phrases-shelf">
                  ${cat.phrases.map(phrase => `
                    <button class="spickzettel-phrase-pill" type="button" data-phrase="${phrase.replace(/"/g, '&quot;')}" title="Klicken zum Anhören oder Übernehmen">
                      ${phrase}
                    </button>
                  `).join('')}
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    }

    this.taskSheetContainer.innerHTML = html;

    const topicSelect = document.getElementById('exam-topic-select');
    topicSelect?.addEventListener('change', (e) => {
      this.currentTopicId = e.target.value;
      this.renderTeilSheet();
    });

    const toggleSpickzettel = document.getElementById('btn-toggle-spickzettel');
    toggleSpickzettel?.addEventListener('click', () => {
      this.isSpickzettelOpen = !this.isSpickzettelOpen;
      const body = document.getElementById('spickzettel-body');
      const arrow = document.getElementById('spickzettel-arrow');
      toggleSpickzettel.setAttribute('aria-expanded', String(this.isSpickzettelOpen));
      if (body) body.style.display = this.isSpickzettelOpen ? 'flex' : 'none';
      if (arrow) arrow.textContent = this.isSpickzettelOpen ? '▲' : '▼';
    });

    this.taskSheetContainer.querySelectorAll('.spickzettel-phrase-pill').forEach(pill => {
      pill.addEventListener('click', () => {
        const phrase = pill.dataset.phrase;
        if (!phrase) return;
        navigator.clipboard?.writeText(phrase).catch(() => {});
        if (this.app.speech && typeof this.app.speech.speakGerman === 'function' && !this.isExamRunning) {
          void this.app.speech.speakGerman(phrase);
        }
        pill.style.borderColor = '#4ade80';
        setTimeout(() => { pill.style.borderColor = ''; }, 600);
      });
    });
  },

  updateTimerDisplay() {
    if (!this.timerClock) return;
    const mins = Math.floor(this.timerRemaining / 60);
    const secs = this.timerRemaining % 60;
    this.timerClock.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;

    const pct = Math.max(0, (this.timerRemaining / this.timerTotal) * 100);
    if (this.timerFill) this.timerFill.style.width = `${pct}%`;

    this.timerClock.classList.toggle('warning', this.timerRemaining <= 30 && this.timerRemaining > 0);
    this.timerClock.classList.toggle('expired', this.timerRemaining === 0);
  },
};
