/* The level (B1/B2), the Teile, their topics and the task sheet the learner sees. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';
import { briefingHTML, partName, sectionBadge } from './sections.js';

// B2 has two oral formats (the topics carry a `variant`): the Eurasia Institut one and standard telc.
export const EXAM_FORMATS = [
  { id: 'telc', label: 'telc allgemein' },
  { id: 'eurasia', label: 'Eurasia (PDF)' },
];
const FORMAT_KEY = 'sprechly_b2_format'; // a device preference, not learner data

export function storedExamFormat() {
  try {
    const value = localStorage.getItem(FORMAT_KEY);
    return EXAM_FORMATS.some(f => f.id === value) ? value : 'telc';
  } catch { return 'telc'; }
}

/* The Teile as the learner sees them in one format: the Teil's own fields with the format's overrides
   and only the items of that format. Teile without `formats` (all of B1) pass through unchanged. */
export function topicsForFormat(raw, format) {
  if (!raw) return raw;
  const view = {};
  for (const [teil, part] of Object.entries(raw)) {
    if (!part.formats) { view[teil] = part; continue; }
    const key = part.topics ? 'topics' : 'tasks';
    view[teil] = {
      ...part,
      ...(part.formats[format] || {}),
      [key]: part[key].filter(item => (item.variant || 'eurasia') === format),
    };
  }
  return view;
}

export const examTasks = {
  async loadExamTopics() {
    try {
      const res = await fetch(`/api/mira/exam/topics?level=${encodeURIComponent(this.level)}`);
      if (res.ok) {
        this.topicsRaw = await res.json();
        this.topicsData = topicsForFormat(this.topicsRaw, this.examFormat);
        this.renderTeilCards();
        this.renderHero();
      }
    } catch (err) {
      console.warn('[MiraB1Exam] Could not load exam topics:', err);
    }
  },

  // True when the loaded level offers more than one oral format (B2).
  hasExamFormats() {
    return Boolean(this.topicsRaw && Object.values(this.topicsRaw).some(part => part.formats));
  },

  /* Switch the B2 oral format (Eurasia / telc allgemein): topics, Teil cards, timer and task sheet. */
  setExamFormat(format) {
    const next = EXAM_FORMATS.some(f => f.id === format) ? format : 'telc';
    if (next === this.examFormat) return;
    if (this.isExamRunning) {
      if (!confirm('Formatwechsel beendet die laufende Prüfungssitzung. Fortfahren?')) return;
      this.stopExam();
    }
    this.examFormat = next;
    try { localStorage.setItem(FORMAT_KEY, next); } catch { /* private mode: the choice lasts for this visit */ }
    this.topicsData = topicsForFormat(this.topicsRaw, next);
    this.currentTopicId = null;
    this.renderHero();
    this.switchTeil(this.activeTeil);
  },

  // The Teil's name in the format its task belongs to (the history shows rounds of both B2 formats).
  teilName(teil, topicId) {
    const part = this.topicsRaw?.[String(teil)];
    if (!part) return '';
    const item = this.teilItems(part).find(task => task.id === topicId);
    const view = { ...part, ...(part.formats?.[item?.variant || this.examFormat] || {}) };
    return partName(view.short_title || view.title);
  },

  /* Switch the whole exam module to B1 or B2: topics, Teil cards, rounds and reports.
     The caller has already asked before ending a running round. */
  async setLevel(level) {
    const next = level === 'B2' ? 'B2' : 'B1';
    this.leaveFullExam();
    if (this.isExamRunning) this.stopExam();
    this.level = next;
    this.topicsRaw = null;
    this.currentTopicId = null;
    this.currentSession = null;
    this.lastReport = null;
    this.historyFilter = 'all';
    if (this.scorecardContainer) {
      this.scorecardContainer.innerHTML = '';
      this.scorecardContainer.style.display = 'none';
    }
    await this.loadExamTopics();
    this.switchTeil(1);
    this.updatePracticeRoundCount();
    if (this.isHistoryOpen) void this.loadAndRenderHistory();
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
    this.sessionTranscriptStartIndex = this.activeTranscript.length;
    this.editingTurnIndex = null;
    this.teilBtns.forEach(b => b.classList.toggle('active', parseInt(b.dataset.teil, 10) === teilNumber));
    this.renderTeilCards();

    // Set duration
    const tData = this.topicsData?.[String(teilNumber)] || this.topicsData?.[teilNumber];
    this.timerTotal = tData ? tData.duration_seconds : (teilNumber === 1 ? 180 : 360);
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
    const partner = this.activeMode === 'partner';

    let html = `
      <div class="task-sheet-header">
        ${sectionBadge(this.activeTeil)}
        <div>
          <span class="task-badge">telc-orientiert ${this.level} · Teil ${this.activeTeil}</span>
          <h3>${escapeHTML(partName(tData?.title) || `Teil ${this.activeTeil}`)}</h3>
        </div>
        <span class="task-mode">${icon(partner ? 'people' : 'story')}${partner ? 'Prüfungspartnerin' : 'Prüfungstraining'}</span>
      </div>
      <h4 class="task-section-title">So läuft’s</h4>
      ${partner ? briefingHTML(tData?.briefing) : `<p class="exam-mode-guidance">Mira übt mit dir, stellt eine unerwartete ${this.level}-Rückfrage und gibt immer nur einen Impuls. Wenn die Zeit endet, stoppt sie das Gespräch und hilft dir danach, Sätze, Wortschatz und Verben gezielt zu verbessern.</p>`}
      ${tData?.format ? `<details class="task-format"><summary>Genaue Beschreibung</summary><p>${escapeHTML(tData.format)}</p></details>` : ''}
      <h4 class="task-section-title">Deine Aufgabe</h4>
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
      const locked = this.isExamRunning ? 'disabled' : '';
      html += `
        <div class="task-topic-row">
          <label for="exam-topic-select">${tData?.select_label || 'Thema auswählen:'}</label>
          <select id="exam-topic-select" class="task-topic-select" ${locked}>
            ${this.topicOptions(items, activeItem)}
          </select>
          ${items.length > 1 ? `<button type="button" id="btn-random-topic" class="task-random-btn" ${locked} title="Ein zufälliges Thema wie in der Prüfung">🎲 Zufällig</button>` : ''}
          <span class="task-topic-count">${items.length} ${this.activeTeil === 3 ? 'Aufgaben' : 'Themen'}</span>
        </div>
        ${activeItem?.situation ? `<p class="task-situation">${escapeHTML(activeItem.situation)}</p>` : ''}
        ${activeItem?.partner_input ? `<p class="task-situation"><strong>Miras Input:</strong> ${escapeHTML(activeItem.partner_input)}</p>` : ''}
        ${this.renderTopicCards(activeItem)}
        <div class="task-prompts-grid">
          ${activeItem?.subpoints?.map(sp => `
            <div class="prompt-item">
              <div class="prompt-item-label"><span>${tData?.point_icon || '💬'}</span> ${tData?.point_label || 'Punkt'}</div>
              <div class="prompt-item-detail">${escapeHTML(sp)}</div>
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
    // A telc course always starts with Mira, who says what to do: no "who starts" choice.
    if (this.starterToggle) this.starterToggle.hidden = this.scriptedRound();

    const topicSelect = document.getElementById('exam-topic-select');
    topicSelect?.addEventListener('change', (e) => {
      this.currentTopicId = e.target.value;
      this.renderTeilSheet();
    });
    document.getElementById('btn-random-topic')?.addEventListener('click', () => this.pickRandomTopic());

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

  // Picker options, grouped by area (Wohnen, Medien …) when the items have one.
  topicOptions(items, activeItem) {
    const option = t => `<option value="${escapeHTML(t.id)}" ${t.id === activeItem?.id ? 'selected' : ''}>${escapeHTML(t.title)}</option>`;
    if (!items.some(t => t.area)) return items.map(option).join('');
    const groups = new Map();
    items.forEach(t => {
      const area = t.area || 'Weitere';
      if (!groups.has(area)) groups.set(area, []);
      groups.get(area).push(t);
    });
    return [...groups].map(([area, group]) =>
      `<optgroup label="${escapeHTML(`${area} (${group.length})`)}">${group.map(option).join('')}</optgroup>`).join('');
  },

  // Teil 2 text cards (telc B1): the learner's card, Mira's card folded away as in the exam.
  renderTopicCards(item) {
    if (!item?.learner_card) return '';
    const card = c => `
      <div class="exam-person-name">${escapeHTML(c.person)}</div>
      <p class="exam-person-text">„${escapeHTML(c.text)}“</p>`;
    return `
      <div class="exam-person-cards">
        <div class="exam-person-card">
          <div class="exam-person-label">Deine Karte</div>
          ${card(item.learner_card)}
        </div>
        ${item.partner_card ? `
          <details class="exam-person-card exam-person-card--partner">
            <summary class="exam-person-label">Miras Karte <span>(in der Prüfung kennst du sie nicht)</span></summary>
            ${card(item.partner_card)}
          </details>` : ''}
      </div>`;
  },

  pickRandomTopic() {
    if (this.isExamRunning) return;
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    const others = this.teilItems(tData).filter(t => t.id !== this.currentTopicId);
    if (!others.length) return;
    this.currentTopicId = others[Math.floor(Math.random() * others.length)].id;
    this.renderTeilSheet();
  },

  // A partner round follows the telc course (B1 every Teil, B2 Teil 2 and 3, B2 telc allgemein every Teil), not a clock.
  scriptedRound() {
    const scripted = this.level === 'B1' || this.activeTeil >= 2 || (this.level === 'B2' && this.examFormat === 'telc');
    return this.activeMode === 'partner' && !this.isTargetCoaching && scripted;
  },

  updateTimerDisplay() {
    if (!this.timerClock) return;
    if (this.fullExamRunning() && this.isExamRunning) {
      const left = this.fullSecondsLeft();
      const mins = String(Math.floor(left / 60)).padStart(2, '0');
      this.timerClock.textContent = `${mins}:${String(left % 60).padStart(2, '0')}`;
      this.timerClock.classList.toggle('warning', left <= 30);
      this.timerClock.classList.remove('expired');
      const total = this.examScript?.length || 0;
      if (this.timerFill) this.timerFill.style.width = total ? `${(this.examStep / total) * 100}%` : '0%';
      return;
    }
    if (this.scriptedRound()) {
      const total = this.examScript?.length || 0;
      this.timerClock.textContent = total ? `${Math.min(this.examStep + 1, total)}/${total}` : `Teil ${this.activeTeil}`;
      this.timerClock.classList.remove('warning', 'expired');
      if (this.timerFill) this.timerFill.style.width = total ? `${(this.examScriptDone ? 100 : (this.examStep / total) * 100)}%` : '0%';
      return;
    }
    const mins = Math.floor(this.timerRemaining / 60);
    const secs = this.timerRemaining % 60;
    this.timerClock.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;

    const pct = Math.max(0, (this.timerRemaining / this.timerTotal) * 100);
    if (this.timerFill) this.timerFill.style.width = `${pct}%`;

    this.timerClock.classList.toggle('warning', this.timerRemaining <= 30 && this.timerRemaining > 0);
    this.timerClock.classList.toggle('expired', this.timerRemaining === 0);
  },
};
