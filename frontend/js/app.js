/**
 * Mira AI German Teacher - Application Controller
 * Orchestrates:
 * - Voice-only Mira presence and German speech
 * - Push-to-Talk Speech Recognition & TTS
 * - Conversation & Roleplay with 3 Correction Modes
 * - Structured B1 Berlin Housing Lesson with 3-Step Hint Ladder
 * - SM-2 Spaced Repetition Mistake Notebook
 * - DSGVO Profile Export & Reset
 */

import { MiraVoicePresence } from './voice-presence.js';
import { MiraSpeechService } from './speech.js';
import { MiraLiveConversation } from './live-conversation.js';
import { MiraB1ExamController } from './b1-exam.js';

class MiraApp {
  constructor() {
    this.voice = new MiraVoicePresence();
    this.speech = new MiraSpeechService(this.voice);

    // State
    this.correctionMode = localStorage.getItem('mira_conversation_mode') === 'guided_practice'
      ? 'guided_practice' : 'conversation';
    this.scenario = 'flat_hunting';
    this.currentScenarioId = 'flat_hunting';
    this.explanationLanguage = localStorage.getItem('mira_expl_lang') || 'en';
    this.scenarios = [];
    this.currentScenarioCategory = 'all';
    this.whiteboard = null;
    this.chatHistory = [];
    this.currentConversationId = null;
    this.savedConversations = [];
    this.currentLesson = null;
    this.currentExerciseIndex = 0;
    this.currentHintStep = 0; // 0, 1, 2, 3
    this.dueCards = [];
    this.currentCardIndex = 0;
    this.selectedExerciseOption = null;

    // Elements
    this.chatHistoryEl = document.getElementById('chat-history');
    this.chatInput = document.getElementById('chat-input');
    this.btnSend = document.getElementById('btn-send');
    this.btnStop = document.getElementById('btn-stop-speech');
    this.btnReplay = document.getElementById('btn-replay-speech');

    // Hint Ladder Elements
    this.btnRequestHint = document.getElementById('btn-request-hint');
    this.hintLadderBox = document.getElementById('hint-ladder-box');
    this.hintLevelSpan = document.getElementById('hint-current-level');
    this.hintStep1 = document.getElementById('hint-step-1');
    this.hintStep1Text = document.getElementById('hint-step-1-text');
    this.hintStep2 = document.getElementById('hint-step-2');
    this.hintStep2Text = document.getElementById('hint-step-2-text');
    this.hintStep3 = document.getElementById('hint-step-3');
    this.hintStep3Text = document.getElementById('hint-step-3-text');

    // Flashcard Elements
    this.flashcardStage = document.getElementById('flashcard-stage');
    this.cardCategory = document.getElementById('card-category');
    this.cardFrontPrompt = document.getElementById('card-front-prompt');
    this.cardBackAnswer = document.getElementById('card-back-answer');
    this.cardBackExplanation = document.getElementById('card-back-explanation');
    this.srsDueCount = document.getElementById('srs-due-count');
  }

  async init() {
    console.log("[MiraApp] Initializing Mira AI Teacher application...");
    this.bindNavigation();
    this.bindChatEvents();
    this.bindLessonEvents();
    this.bindSRSEvents();
    this.bindSettingsEvents();
    this.live = new MiraLiveConversation(this);
    this.exam = new MiraB1ExamController(this);
    await this.exam.init();

    // Initialize Miro-style interactive whiteboard
    if (window.MiraWhiteboard) {
      try {
        this.whiteboard = new window.MiraWhiteboard('whiteboard-canvas-container');
        window.miraWhiteboard = this.whiteboard;
      } catch (err) {
        console.warn("[MiraApp] Whiteboard initialization failed:", err);
      }
    }

    this.bindScenarioEvents();
    this.bindWhiteboardEvents();
    this.pendingLiveCorrections = [];
    this.bindLiveTafelEvents();

    // Wire speech recognition confirmed text to chat send
    this.speech.onTranscriptConfirmed = (text) => {
      this.handleUserMessage(text);
    };

    // Resume one lightweight output context on the first user gesture. Later
    // teacher feedback can then speak even when it starts after a timed session.
    document.addEventListener('pointerdown', () => {
      void this.voice.resumeAudio().catch(error => console.warn('[MiraVoice] Audio setup failed:', error));
    }, { once: true, capture: true });
    await this.voice.init();

    // Load active scenario, initial lesson, SRS data, and profile
    await this.loadActiveScenario();
    await Promise.allSettled([
      this.loadLesson(),
      this.loadSRSData(),
      this.loadProfileData(),
      this.initializeMiraHistory(),
    ]);
  }

  /* ────────────────────────────────────────────────────────
     1. Navigation & Tab Switching
     ──────────────────────────────────────────────────────── */
  bindNavigation() {
    const navButtons = document.querySelectorAll('.nav-tab');
    navButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        this.switchTab(tab);
      });
    });
  }

  switchTab(tabName) {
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

    if (tabName === 'srs') {
      this.loadSRSData();
    } else if (tabName === 'whiteboard' && this.whiteboard) {
      const defaultPane = document.getElementById('pane-whiteboard');
      const wbContainer = document.getElementById('whiteboard-canvas-container');
      if (defaultPane && wbContainer && wbContainer.parentElement !== defaultPane) {
        defaultPane.appendChild(wbContainer);
      }
      const correctionToShow = this.pendingWhiteboardCorrection || null;
      this.pendingWhiteboardCorrection = null;
      setTimeout(async () => {
        this.whiteboard.resizeCanvas();
        await this.whiteboard.loadBoardItems(this.currentScenarioId);
        if (correctionToShow) this.whiteboard.showCorrection(correctionToShow);
      }, 50);
    }
  }

  showCorrectionOnTafel(correction) {
    if (!this.whiteboard || !correction) return;
    this.pendingWhiteboardCorrection = correction;
    this.switchTab('whiteboard');
  }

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
  }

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
      setTimeout(() => {
        this.whiteboard.resizeCanvas();
        this.whiteboard.updateTransform();
        if (shouldOpen) this.drawPendingLiveCorrections();
      }, 100);
    }
  }

  isLiveTafelOpen() {
    const col = document.getElementById('live-scratchpad-column');
    return Boolean(col && col.style.display !== 'none');
  }

  renderLiveTafelButton() {
    const btn = document.getElementById('btn-toggle-live-tafel');
    if (!btn) return;
    const pending = this.pendingLiveCorrections.length;
    btn.textContent = this.isLiveTafelOpen() ? '📋 Tafel geöffnet' : '📋 Live-Tafel';
    if (pending) {
      const badge = document.createElement('span');
      badge.className = 'tafel-badge';
      badge.textContent = String(pending);
      badge.setAttribute('aria-label', `${pending} neue Korrektur${pending === 1 ? '' : 'en'}`);
      btn.appendChild(badge);
    }
  }

  /* A correction of the learner's own sentence. Never opens the Tafel by itself:
     the conversation keeps going and the learner opens it when they want. */
  queueLiveCorrection(correction) {
    if (!correction?.fixes?.length) return;
    if (this.isLiveTafelOpen() && this.whiteboard) {
      this.whiteboard.drawLearnerCorrection(correction);
      return;
    }
    this.pendingLiveCorrections.push(correction);
    this.renderLiveTafelButton();
    this.showTafelToast(correction);
  }

  drawPendingLiveCorrections() {
    const queue = this.pendingLiveCorrections.splice(0);
    this.renderLiveTafelButton();
    this.hideTafelToast();
    let delay = 0;
    queue.forEach(correction => {
      setTimeout(() => this.whiteboard?.drawLearnerCorrection(correction), delay);
      delay += (correction.fixes.length * 1.1 + 2.4) * 1000;
    });
  }

  showTafelToast(correction) {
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
    const fixes = correction.fixes;
    const summary = fixes.slice(0, 3)
      .map(fix => `<s>${escape(fix.wrong)}</s> → ${escape(fix.right)}`).join(' · ')
      + (fixes.length > 3 ? ` · +${fixes.length - 3} weitere` : '');
    const rules = [...new Set(fixes.map(fix => fix.rule_name).filter(Boolean))].slice(0, 3);
    const pending = this.pendingLiveCorrections.length;
    toast.innerHTML = `
      <span class="tafel-toast-icon" aria-hidden="true">✏️</span>
      <div class="tafel-toast-body">
        <p class="tafel-toast-title">${fixes.length} Fehler an der Tafel markiert${pending > 1 ? ` · ${pending} Sätze` : ''}</p>
        <p class="tafel-toast-fix">${summary}</p>
        ${rules.length ? `<p class="tafel-toast-rules">📘 ${rules.map(escape).join(' · ')}</p>` : ''}
        <div class="tafel-toast-actions">
          <button type="button" class="tafel-toast-open">An der Tafel ansehen</button>
          <button type="button" class="tafel-toast-later">Später</button>
        </div>
      </div>`;
    toast.hidden = false;
    toast.querySelector('.tafel-toast-open').addEventListener('click', () => this.toggleLiveTafel(true));
    toast.querySelector('.tafel-toast-later').addEventListener('click', () => this.hideTafelToast());
    clearTimeout(this.tafelToastTimer);
    this.tafelToastTimer = setTimeout(() => this.hideTafelToast(), 9000);
  }

  hideTafelToast() {
    clearTimeout(this.tafelToastTimer);
    const toast = document.getElementById('tafel-toast');
    if (toast) toast.hidden = true;
  }

  /* ────────────────────────────────────────────────────────
     Scenario Hub & Studio Split Mode
     ──────────────────────────────────────────────────────── */
  bindScenarioEvents() {
    const modal = document.getElementById('scenario-modal');
    const btnOpen = document.getElementById('btn-open-scenarios');
    const btnClose = document.getElementById('btn-close-scenarios');
    const btnToggleCreator = document.getElementById('btn-toggle-creator');
    const formCustom = document.getElementById('form-custom-scenario');
    const creatorArrow = document.getElementById('creator-arrow');

    // Open/Close Modal
    if (btnOpen && modal) {
      btnOpen.addEventListener('click', () => {
        modal.classList.add('open');
        this.loadActiveScenario();
      });
    }

    if (btnClose && modal) {
      btnClose.addEventListener('click', () => {
        modal.classList.remove('open');
      });
    }

    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) {
          modal.classList.remove('open');
        }
      });
    }

    // Category Filter Chips
    const filterChips = document.querySelectorAll('.scenario-filter-chip');
    filterChips.forEach(chip => {
      chip.addEventListener('click', () => {
        filterChips.forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        this.currentScenarioCategory = chip.dataset.cat || 'all';
        this.renderScenariosList();
      });
    });

    // Custom Scenario Creator Accordion
    if (btnToggleCreator && formCustom) {
      btnToggleCreator.addEventListener('click', () => {
        const isHidden = formCustom.style.display === 'none' || formCustom.style.display === '';
        formCustom.style.display = isHidden ? 'block' : 'none';
        if (creatorArrow) creatorArrow.textContent = isHidden ? '▲' : '▼';
      });
    }

    // Custom Scenario Form Submit
    if (formCustom) {
      formCustom.addEventListener('submit', async (e) => {
        e.preventDefault();
        const title = document.getElementById('cust-title')?.value.trim();
        const category = document.getElementById('cust-category')?.value || 'custom';
        const level = document.getElementById('cust-level')?.value || 'B1';
        const role = document.getElementById('cust-role')?.value.trim();
        const goal = document.getElementById('cust-goal')?.value.trim();
        const vocabRaw = document.getElementById('cust-vocab')?.value || '';
        const vocab = vocabRaw.split(',').map(v => v.trim()).filter(Boolean);

        if (!title || !role) {
          alert('Bitte Titel und Rolle/Instruktion für Mira angeben!');
          return;
        }

        try {
          const resp = await fetch('/api/mira/scenarios', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title: title,
              category: category,
              target_level: level,
              instructions: role,
              communicative_goal: goal,
              key_vocabulary: vocab
            })
          });

          if (!resp.ok) {
            throw new Error(`Fehler beim Speichern (HTTP ${resp.status})`);
          }

          const createdSc = await resp.json();
          formCustom.reset();
          formCustom.style.display = 'none';
          if (creatorArrow) creatorArrow.textContent = '▼';

          // Select this new scenario
          await this.selectScenario(createdSc.id, createdSc.title, createdSc.prompt_context);
          if (modal) modal.classList.remove('open');

        } catch (err) {
          alert('Fehler: ' + err.message);
        }
      });
    }

  }

  /* ────────────────────────────────────────────────────────
     Whiteboard Event Listeners
     ──────────────────────────────────────────────────────── */
  bindWhiteboardEvents() {
    window.addEventListener('mira:ask-whiteboard', (e) => {
      const detail = e.detail || {};
      const noteContent = detail.content || '';
      console.log("[MiraApp] Received ask-whiteboard event:", detail);

      // Switch to conversation tab so the student can chat with Mira about the board item
      this.switchTab('conversation');

      const userQuestion = `Mira, kannst du mir diesen Punkt von der Tafel noch einmal genauer erklären: "${noteContent}"?`;
      this.handleUserMessage(userQuestion);
    });
  }

  async loadActiveScenario() {
    try {
      const resp = await fetch('/api/mira/scenarios');
      if (!resp.ok) return;
      this.scenarios = await resp.json();

      const active = this.scenarios.find(s => s.is_active) || this.scenarios[0];
      if (active) {
        this.currentScenarioId = active.id;
        this.scenario = active.id;
        const titleEl = document.getElementById('current-scenario-title');
        if (titleEl) titleEl.textContent = active.title;
        if (this.whiteboard) {
          this.whiteboard.currentScenarioId = active.id;
        }
      }

      this.renderScenariosList();
    } catch (err) {
      console.warn("[MiraApp] Could not load scenarios:", err);
    }
  }

  renderScenariosList() {
    const grid = document.getElementById('scenarios-grid');
    if (!grid) return;

    const filtered = this.scenarios.filter(s => {
      if (this.currentScenarioCategory === 'all') return true;
      return s.category === this.currentScenarioCategory;
    });

    if (filtered.length === 0) {
      grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:2rem; color:var(--text-muted);">Keine Situationen in dieser Kategorie gefunden.</div>`;
      return;
    }

    grid.innerHTML = filtered.map(s => {
      const isActive = s.id === this.currentScenarioId;
      const isCustom = s.is_custom || s.category === 'custom';
      return `
        <div class="scenario-card ${isActive ? 'active' : ''}" data-id="${this.escapeHtml(s.id)}">
          <div>
            <div class="sc-badge-row">
              <span class="sc-level-tag">${this.escapeHtml(s.target_level || 'B1')}</span>
              <span style="font-size:0.75rem; color:var(--text-muted);">${this.formatCategoryName(s.category)}</span>
            </div>
            <div class="sc-title">${this.escapeHtml(s.title)}</div>
            <div class="sc-desc">${this.escapeHtml(s.instructions || s.prompt_context || '')}</div>
            ${s.communicative_goal ? `<div style="font-size:0.75rem; color:#67e8f9; margin-bottom:0.5rem;">🎯 <em>${this.escapeHtml(s.communicative_goal)}</em></div>` : ''}
          </div>
          <div class="sc-footer">
            <button class="btn-send btn-select-scenario" data-id="${this.escapeHtml(s.id)}" style="font-size:0.75rem; padding:0.35rem 0.65rem;">
              ${isActive ? '✓ Aktiv' : 'Auswählen'}
            </button>
            ${isCustom ? `<button class="sc-delete-btn" data-id="${this.escapeHtml(s.id)}" title="Löschen" style="background:none; border:none; color:#f87171; cursor:pointer; font-size:0.85rem; padding:0.2rem 0.4rem;">🗑️</button>` : ''}
          </div>
        </div>
      `;
    }).join('');

    // Wire clicks on cards & select buttons
    grid.querySelectorAll('.scenario-card').forEach(card => {
      card.addEventListener('click', async (e) => {
        if (e.target.closest('.sc-delete-btn')) {
          const deleteBtn = e.target.closest('.sc-delete-btn');
          const scId = deleteBtn.dataset.id;
          if (confirm("Möchtest du diese eigene Situation wirklich löschen?")) {
            await this.deleteScenario(scId);
          }
          return;
        }

        const scId = card.dataset.id;
        const targetSc = this.scenarios.find(s => s.id === scId);
        if (targetSc) {
          await this.selectScenario(targetSc.id, targetSc.title, targetSc.prompt_context);
          const modal = document.getElementById('scenario-modal');
          if (modal) modal.classList.remove('open');
        }
      });
    });
  }

  formatCategoryName(cat) {
    const map = {
      exam: 'Prüfung',
      daily_life: 'Alltag',
      tech_work: 'Tech & Beruf',
      custom: 'Individuell'
    };
    return map[cat] || cat;
  }

  async selectScenario(scenarioId, title, promptContext = null) {
    try {
      if (this.live?.active || this.live?.connecting) this.live.stop();
      this.currentScenarioId = scenarioId;
      this.scenario = scenarioId;

      const titleEl = document.getElementById('current-scenario-title');
      if (titleEl) titleEl.textContent = title;

      await fetch(`/api/mira/scenarios/select/${encodeURIComponent(scenarioId)}`, {
        method: 'POST'
      });

      // Update whiteboard context
      if (this.whiteboard) {
        this.whiteboard.currentScenarioId = scenarioId;
        this.whiteboard.loadBoardItems(scenarioId);
      }

      // Re-render scenario list with active status
      this.scenarios.forEach(s => s.is_active = (s.id === scenarioId));
      this.renderScenariosList();

      // Switch to conversation tab
      this.switchTab('conversation');

      // Announce new scenario
      const intro = `Sehr gut! Wir starten das Szenario: "${title}".`;
      this.appendTeacherMessage(intro, `Scenario active: ${title}`);
      this.speech.speakGerman(intro);

    } catch (err) {
      console.warn("[MiraApp] Error selecting scenario:", err);
    }
  }

  async deleteScenario(scenarioId) {
    try {
      const resp = await fetch(`/api/mira/scenarios/${encodeURIComponent(scenarioId)}`, {
        method: 'DELETE'
      });
      if (resp.ok) {
        this.scenarios = this.scenarios.filter(s => s.id !== scenarioId);
        if (this.currentScenarioId === scenarioId && this.scenarios.length > 0) {
          await this.selectScenario(this.scenarios[0].id, this.scenarios[0].title);
        } else {
          this.renderScenariosList();
        }
      }
    } catch (err) {
      console.warn("[MiraApp] Error deleting scenario:", err);
    }
  }

  /* ────────────────────────────────────────────────────────
     2. Conversation & Roleplay Logic
     ──────────────────────────────────────────────────────── */
  bindChatEvents() {
    // Send button & Enter key
    this.btnSend.addEventListener('click', () => {
      const text = this.chatInput.value.trim();
      if (text) {
        this.chatInput.value = '';
        this.handleUserMessage(text);
      }
    });

    this.chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        this.btnSend.click();
      }
    });

    // Correction mode buttons
    const modeBtnConv = document.getElementById('mode-btn-conversation');
    const modeBtnGuided = document.getElementById('mode-btn-guided');
    if (modeBtnConv) modeBtnConv.addEventListener('click', () => this.setCorrectionMode('conversation', true));
    if (modeBtnGuided) modeBtnGuided.addEventListener('click', () => this.setCorrectionMode('guided_practice', true));
    this.setCorrectionMode(this.correctionMode);

    document.getElementById('btn-mira-history')?.addEventListener('click', () => this.openMiraHistory());
    document.querySelector('[data-close-history]')?.addEventListener('click', () => {
      document.getElementById('mira-history-dialog')?.close();
    });
    document.getElementById('mira-history-dialog')?.addEventListener('click', (event) => {
      if (event.target === event.currentTarget) event.currentTarget.close();
    });
    document.getElementById('btn-mira-new-conversation')?.addEventListener('click', () => {
      this.startNewMiraConversation();
    });
    document.getElementById('mira-history-list')?.addEventListener('click', (event) => {
      const item = event.target.closest('[data-conversation-id]');
      if (item) void this.loadMiraConversation(Number(item.dataset.conversationId));
    });

    // Scenario select
    const scenarioSelect = document.getElementById('select-scenario');
    if (scenarioSelect) {
      scenarioSelect.addEventListener('change', (e) => {
        const val = e.target.value;
        if (val === 'berlin_housing') this.scenario = 'flat_hunting';
        else if (val === 'tech_interview') this.scenario = 'tech_interview';
        else this.scenario = 'free_conversation';

        const scenarioAnnouncements = {
          flat_hunting: "Alles klar! Wir simulieren eine Wohnungsbesichtigung in Berlin-Prenzlauer Berg.",
          free_conversation: "Gerne! Wir unterhalten uns frei über deinen Alltag in Berlin.",
          tech_interview: "Sehr gut! Wir üben ein deutsches Vorstellungsgespräch als Software-Entwickler."
        };
        const text = scenarioAnnouncements[this.scenario] || "Szenario gewechselt.";
        this.appendTeacherMessage(text, "Scenario switched.");
        this.speech.speakGerman(text);
      });
    }

    // Voice playback controls
    this.btnStop.addEventListener('click', () => {
      if (this.live?.active) this.live.interrupt();
      else this.speech.stopSpeaking();
    });

    this.btnReplay.addEventListener('click', () => {
      if (this.live?.active || this.live?.connecting) return;
      if (this.voice.lastSpokenText) {
        this.speech.speakGerman(this.voice.lastSpokenText);
      }
    });

    // Voice Selector
    const voiceSelect = document.getElementById('select-tts-voice');
    if (voiceSelect) {
      try {
        const saved = localStorage.getItem('mira_tts_voice');
        if (saved && [...voiceSelect.options].some((o) => o.value === saved)) voiceSelect.value = saved;
      } catch { /* storage unavailable */ }
      const applyVoice = (val) => {
        this.speech.useNeural = val !== 'browser';
        if (val !== 'browser') this.speech.neuralVoice = val;
      };
      applyVoice(voiceSelect.value);
      voiceSelect.addEventListener('change', (e) => {
        const val = e.target.value;
        try { localStorage.setItem('mira_tts_voice', val); } catch { /* storage unavailable */ }
        applyVoice(val);
        console.log(`[MiraApp] Voice changed to: ${val}, neural=${this.speech.useNeural}`);
      });
    }

    // Delivery Style Selector
    const deliverySelect = document.getElementById('select-delivery-style');
    if (deliverySelect) {
      deliverySelect.addEventListener('change', (e) => {
        this.speech.deliveryStyle = e.target.value;
        console.log(`[MiraApp] Delivery style changed to: ${e.target.value}`);
      });
    }

    // Interactive In-Message Audio Buttons (Normal & Slow)
    if (this.chatHistoryEl) {
      this.chatHistoryEl.addEventListener('click', (e) => {
        const audioBtn = e.target.closest('.btn-msg-audio');
        if (!audioBtn) return;
        const text = audioBtn.dataset.text;
        if (!text) return;
        if (audioBtn.classList.contains('btn-listen-slow')) {
          this.speech.speakTextDirect(text, 0.75);
        } else {
          this.speech.speakTextDirect(text, null);
        }
      });
    }

    // Vocabulary Audio Pronunciation Delegator
    document.getElementById('lesson-vocab-grid')?.addEventListener('click', (e) => {
      const audioBtn = e.target.closest('.btn-vocab-audio');
      if (audioBtn) {
        e.stopPropagation();
        const word = audioBtn.dataset.word;
        if (word) this.speech.speakTextDirect(word, 0.85);
      }
    });
  }

  setCorrectionMode(mode, announceInLive = false) {
    const selected = mode === 'guided_practice' ? 'guided_practice' : 'conversation';
    const changed = this.correctionMode !== selected;
    this.correctionMode = selected;
    localStorage.setItem('mira_conversation_mode', selected);
    document.getElementById('mode-btn-conversation')?.classList.toggle('active', selected === 'conversation');
    document.getElementById('mode-btn-guided')?.classList.toggle('active', selected === 'guided_practice');
    if (changed && announceInLive && this.live?.active) {
      const command = selected === 'guided_practice'
        ? 'Mode 2: Lehrer.' : 'Mode 1: SprachPartner.';
      this.live.sendText(command);
    }
  }

  parseConversationModeCommand(text) {
    const value = text.trim().replace(/[.!?]+$/, '').trim();
    if (/^(?:mode\s*1\s*:?\s*(?:sprachpartner)?|sprachpartner(?:modus)?)$/i.test(value)) {
      return 'conversation';
    }
    if (/^(?:mode\s*2\s*:?\s*(?:lehrer)?|lehrer(?:modus)?)$/i.test(value)) {
      return 'guided_practice';
    }
    return null;
  }

  async initializeMiraHistory() {
    await this.refreshMiraHistory();
    if (this.savedConversations.length) {
      await this.loadMiraConversation(this.savedConversations[0].id, { closeDialog: false });
    }
  }

  async refreshMiraHistory() {
    try {
      const response = await fetch('/api/mira/conversations');
      if (!response.ok) throw new Error(`Conversation history returned HTTP ${response.status}`);
      this.savedConversations = await response.json();
      this.renderMiraHistoryList();
      return this.savedConversations;
    } catch (error) {
      console.warn('[MiraApp] Could not load conversation history:', error);
      this.savedConversations = [];
      this.renderMiraHistoryList('Gesprächsverlauf konnte nicht geladen werden.');
      return [];
    }
  }

  async openMiraHistory() {
    const dialog = document.getElementById('mira-history-dialog');
    if (dialog && !dialog.open) dialog.showModal();
    const [contextResponse] = await Promise.allSettled([
      fetch('/api/mira/learning-context'),
      this.refreshMiraHistory(),
    ]);
    if (contextResponse.status !== 'fulfilled' || !contextResponse.value.ok) {
      const level = document.getElementById('mira-context-level');
      if (level) level.textContent = 'Noch nicht verfügbar';
      return;
    }
    try {
      const context = await contextResponse.value.json();
      const level = document.getElementById('mira-context-level');
      const note = document.getElementById('mira-context-note');
      const focus = document.getElementById('mira-context-focus');
      const next = document.getElementById('mira-context-next');
      if (level) level.textContent = context.level || 'A2';
      if (note) note.textContent = context.level_note || '';
      const focusLabels = {
        case: 'Kasus', gender: 'Genus', word_order: 'Satzstellung',
        vocabulary: 'Wortschatz', preposition: 'Präpositionen', fluency: 'Sprechfluss',
      };
      if (focus) focus.textContent = context.focus_areas?.length
        ? `Wiederkehrende Lernziele: ${context.focus_areas.map(area => focusLabels[area] || area).join(', ')}.`
        : 'Mira sammelt weiter Beispiele, um wiederkehrende Lernziele zu erkennen.';
      if (next) next.textContent = context.next_step || '';
    } catch (error) {
      console.warn('[MiraApp] Could not render learner context:', error);
    }
  }

  renderMiraHistoryList(errorMessage = '') {
    const list = document.getElementById('mira-history-list');
    if (!list) return;
    list.replaceChildren();
    if (errorMessage || !this.savedConversations.length) {
      const empty = document.createElement('p');
      empty.className = 'mira-history-empty';
      empty.textContent = errorMessage || 'Noch keine gespeicherten Gespräche. Starte ein neues Gespräch mit Mira.';
      list.appendChild(empty);
      return;
    }
    for (const conversation of this.savedConversations) {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'mira-history-item';
      item.dataset.conversationId = String(conversation.id);
      const title = document.createElement('strong');
      title.textContent = conversation.title || 'Gespräch mit Mira';
      const meta = document.createElement('span');
      const date = conversation.updated_at ? new Date(conversation.updated_at).toLocaleString() : '';
      const channel = conversation.source === 'mira_voice' ? 'Live-Gespräch' : 'Textgespräch';
      meta.textContent = `${channel} · ${conversation.message_count} Beiträge${date ? ` · ${date}` : ''}`;
      const preview = document.createElement('small');
      preview.textContent = conversation.last_message || 'Noch keine Beiträge';
      item.append(title, meta, preview);
      list.appendChild(item);
    }
  }

  async loadMiraConversation(conversationId, { closeDialog = true } = {}) {
    if (this.live?.active || this.live?.connecting) this.live.stop();
    try {
      const response = await fetch(`/api/mira/conversations/${conversationId}`);
      if (!response.ok) throw new Error(`Conversation returned HTTP ${response.status}`);
      const conversation = await response.json();
      this.currentConversationId = conversation.id;
      this.chatHistory = (conversation.messages || []).map(message => ({
        role: message.role === 'user' ? 'user' : 'assistant',
        content: message.content || '',
      }));
      this.chatHistoryEl?.replaceChildren();
      for (const message of this.chatHistory) this.appendSavedChatMessage(message.role, message.content);
      if (!this.chatHistory.length) this.appendWelcomeMessage();
      if (closeDialog) document.getElementById('mira-history-dialog')?.close();
    } catch (error) {
      console.error('[MiraApp] Could not open saved conversation:', error);
      const list = document.getElementById('mira-history-list');
      if (list) this.renderMiraHistoryList('Dieses Gespräch konnte nicht geöffnet werden.');
    }
  }

  appendSavedChatMessage(role, content) {
    const row = document.createElement('div');
    row.className = `msg-row ${role === 'user' ? 'user' : 'teacher'}`;
    const sender = document.createElement('span');
    sender.className = 'msg-sender';
    sender.textContent = role === 'user' ? 'Sahil' : 'Mira';
    const bubble = document.createElement('div');
    bubble.className = 'msg-bubble';
    bubble.textContent = content;
    row.append(sender, bubble);
    this.chatHistoryEl?.appendChild(row);
    this.scrollToBottom();
  }

  appendWelcomeMessage() {
    this.appendSavedChatMessage(
      'assistant',
      'Hallo Sahil! Ich bin da. Starte unser Gespräch und erzähl mir, wie dein Tag war.'
    );
  }

  startNewMiraConversation() {
    if (this.live?.active || this.live?.connecting) this.live.stop();
    this.currentConversationId = null;
    this.chatHistory = [];
    this.chatHistoryEl?.replaceChildren();
    this.appendWelcomeMessage();
    document.getElementById('mira-history-dialog')?.close();
    this.chatInput?.focus();
  }

  async handleUserMessage(userText) {
    if (!userText) return;
    const requestedMode = this.parseConversationModeCommand(userText);
    if (requestedMode) this.setCorrectionMode(requestedMode);
    if (this.live?.active) {
      this.live.sendText(userText);
      return;
    }
    if (this.live?.connecting) return;

    // 1. Render user message in chat
    this.appendUserMessage(userText);
    this.chatHistory.push({ role: 'user', content: userText });

    // 2. Set Mira to Thinking state
    this.voice.setThinking();

    try {
      // 3. Send turn to backend /api/mira/turn (with OpenRouter and active scenario)
      const openrouterKey = localStorage.getItem('mira_openrouter_key') || undefined;
      const openrouterModel = localStorage.getItem('mira_openrouter_model') || undefined;
      const activeExplLang = localStorage.getItem('mira_expl_lang') || this.explanationLanguage || 'en';

      const resp = await fetch('/api/mira/turn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_text: userText,
          mode: this.correctionMode,
          conversation_id: this.currentConversationId,
          scenario: this.currentScenarioId,
          scenario_id: this.currentScenarioId,
          history: this.chatHistory.slice(-8),
          explanation_language: activeExplLang,
          openrouter_api_key: openrouterKey,
          openrouter_model: openrouterModel
        })
      });

      if (!resp.ok) {
        throw new Error(`Turn API returned HTTP ${resp.status}`);
      }

      const data = await resp.json();
      console.log("[MiraApp] Turn response received:", data);
      if (data.conversation_id) this.currentConversationId = data.conversation_id;

      const germanText = data.german_text || data.teacher_text_de || "";
      const translation = data.english_translation || data.explanation_en || "";
      const corrections = data.corrections || [];
      const explanationText = data.explanation_text || null;
      const explanationLang = data.explanation_language || activeExplLang;
      const boardActions = data.board_actions || [];

      // 4. Render teacher response with optional corrections, multilingual breakdown, and board indicator
      this.appendTeacherMessage(
        germanText,
        translation,
        corrections,
        data.follow_up_question,
        explanationText,
        explanationLang,
        boardActions
      );
      this.chatHistory.push({ role: 'assistant', content: germanText });
      void this.refreshMiraHistory();

      // 5. Update mood if needed
      if (corrections.length > 0) {
        this.voice.setMood('serious');
      } else {
        this.voice.setMood('happy');
      }

      // 6. Handle Whiteboard actions and gesture
      if (boardActions && boardActions.length > 0) {
        if (this.whiteboard) {
          this.whiteboard.handleTeacherActions(boardActions);
        }
      }

      // 7. Speak the teacher turn aloud
      this.speech.speakGerman(germanText);

    } catch (err) {
      console.error("[MiraApp] Error calling /api/mira/turn:", err);
      const fallbackText = "Entschuldige, Sahil. Kannst du das bitte noch einmal wiederholen?";
      this.appendTeacherMessage(fallbackText, "Excuse me, Sahil. Could you please repeat that?");
      this.speech.speakGerman(fallbackText);
      this.voice.setIdle();
    }
  }

  appendUserMessage(text) {
    const row = document.createElement('div');
    row.className = 'msg-row user';
    row.innerHTML = `
      <span class="msg-sender">Sahil</span>
      <div class="msg-bubble">${this.escapeHtml(text)}</div>
    `;
    this.chatHistoryEl.appendChild(row);
    this.scrollToBottom();
  }

  appendTeacherMessage(textDe, textEn, corrections = null, retryPrompt = null, explanationText = null, explanationLang = null, boardActions = null) {
    const row = document.createElement('div');
    row.className = 'msg-row teacher';

    let correctionsHtml = '';
    if (corrections && corrections.length > 0) {
      correctionsHtml = `
        <div class="correction-card">
          <div class="correction-header">
            <span>🔍 Mira's Sprachanalyse:</span>
            <span style="font-size:0.75rem; color:var(--text-muted);">${this.correctionMode.toUpperCase()}</span>
          </div>
          ${corrections.map((c, index) => `
            <div class="diff-line">
              <span class="diff-del">${this.escapeHtml(c.original)}</span> → 
              <span class="diff-ins">${this.escapeHtml(c.corrected)}</span>
            </div>
            <div style="font-size:0.78rem; color:var(--text-secondary); margin-top:2px;">
              ${this.escapeHtml(c.reason || c.explanation || '')}
            </div>
            ${c.retry_question ? `<div class="retry-badge">💡 Bitte versuchen: "${this.escapeHtml(c.retry_question)}"</div>` : ''}
            <button class="btn-exam-action btn-exam-secondary" type="button" data-tafel-correction="${index}" style="margin-top:0.55rem;">📋 Satz an der Tafel ansehen</button>
          `).join('')}
        </div>
      `;
    }

    let explanationHtml = '';
    if (explanationText) {
      let langLabel = "Grammatik-Brücke";
      if (explanationLang === 'pa') {
        langLabel = "ਪੰਜਾਬੀ ਵਿਆਕਰਣ ਤੋੜ (Punjabi Bridge)";
      } else if (explanationLang === 'de') {
        langLabel = "Grammatik-Vertiefung (Deutsch)";
      } else {
        langLabel = "Grammar Explanation (English)";
      }

      explanationHtml = `
        <div class="multilingual-card">
          <div class="ml-header">
            <span>💡 ${langLabel}</span>
          </div>
          <div class="ml-content">${this.formatMarkdown(explanationText)}</div>
        </div>
      `;
    }

    let boardActionHtml = '';
    if (boardActions && boardActions.length > 0) {
      boardActionHtml = `
        <div>
          <button class="board-action-indicator" onclick="window.miraApp.switchTab('whiteboard')" title="Zur Tafel wechseln">
            <span>📋 Mira hat ${boardActions.length} Notiz(en) auf die Tafel geschrieben →</span>
          </button>
        </div>
      `;
    }

    row.innerHTML = `
      <span class="msg-sender">Mira • Lehrerin</span>
      <div class="msg-bubble">
        ${this.escapeHtml(textDe)}
        ${textEn ? `<div class="msg-translation">${this.escapeHtml(textEn)}</div>` : ''}
        ${correctionsHtml}
        ${explanationHtml}
        ${boardActionHtml}
        <div class="msg-audio-actions">
          <button class="btn-msg-audio btn-listen-normal" data-text="${this.escapeHtml(textDe)}" title="Satz mit Mira anhören">
            <span>🔊</span> Anhören
          </button>
          <button class="btn-msg-audio btn-listen-slow" data-text="${this.escapeHtml(textDe)}" title="Satz langsam (0.75x) anhören für Aussprache-Training">
            <span>🐢</span> Langsam (0.75x)
          </button>
        </div>
      </div>
    `;
    this.chatHistoryEl.appendChild(row);
    row.querySelectorAll('[data-tafel-correction]').forEach(button => {
      button.addEventListener('click', () => {
        const correction = corrections?.[Number(button.dataset.tafelCorrection)];
        if (!correction) return;
        this.showCorrectionOnTafel({
          original_text: correction.original,
          corrected_text: correction.corrected,
          explanation: correction.reason || correction.explanation || '',
          category: correction.category || 'Korrektur',
          source: 'Gespräch'
        });
      });
    });
    this.scrollToBottom();
  }

  scrollToBottom() {
    this.chatHistoryEl.scrollTop = this.chatHistoryEl.scrollHeight;
  }

  /* ────────────────────────────────────────────────────────
     3. Structured B1 Lesson & Progressive Hint Ladder
     ──────────────────────────────────────────────────────── */
  async loadLesson() {
    try {
      const resp = await fetch('/api/mira/lesson');
      if (!resp.ok) return;
      const data = await resp.json();
      this.currentLesson = data;

      // Populate Title & Description
      document.getElementById('lesson-title').textContent = data.title;
      document.getElementById('lesson-description').textContent = data.topic || data.topic_description || "Wohnungssuche in Berlin";

      // Populate Vocabulary Grid
      const vocabGrid = document.getElementById('lesson-vocab-grid');
      vocabGrid.innerHTML = '';
      if (data.vocabulary) {
        data.vocabulary.forEach(v => {
          const pill = document.createElement('div');
          pill.className = 'vocab-pill';
          pill.innerHTML = `
            <div class="vocab-word">
              ${this.escapeHtml(v.word)}
              <button class="btn-vocab-audio" data-word="${this.escapeHtml(v.word)}" title="Aussprache anhören">🔊</button>
            </div>
            <div style="font-size:0.8rem; color:var(--text-secondary);">${this.escapeHtml(v.translation)}</div>
            <div style="font-size:0.75rem; color:var(--text-muted); font-style:italic; margin-top:2px;">"${this.escapeHtml(v.example)}"</div>
          `;
          vocabGrid.appendChild(pill);
        });
      }

      this.currentExerciseIndex = 0;
      this.displayCurrentExercise();

    } catch (e) {
      console.warn("[MiraApp] Failed to load lesson data:", e);
    }
  }

  displayCurrentExercise() {
    if (!this.currentLesson || !this.currentLesson.exercises) return;
    const ex = this.currentLesson.exercises[this.currentExerciseIndex];
    if (!ex) return;

    // Reset Hint Ladder for new exercise
    this.currentHintStep = 0;
    this.hintLadderBox.style.display = 'none';
    this.hintStep1.style.display = 'none';
    this.hintStep2.style.display = 'none';
    this.hintStep3.style.display = 'none';
    this.hintLevelSpan.textContent = "1";
    this.btnRequestHint.style.display = 'inline-flex';
    document.getElementById('exercise-feedback-card').style.display = 'none';

    document.getElementById('exercise-counter').textContent = `Aufgabe ${this.currentExerciseIndex + 1} von ${this.currentLesson.exercises.length}`;
    document.getElementById('exercise-target').textContent = `Ziel: ${ex.target_skill || ex.grammar_target}`;
    document.getElementById('exercise-prompt').textContent = ex.question || ex.prompt;
    document.getElementById('exercise-context').textContent = ex.instruction || `Kontext: ${ex.context || 'Berliner Wohnungssuche'}`;

    const optsContainer = document.getElementById('exercise-options-container');
    optsContainer.innerHTML = '';
    this.selectedExerciseOption = null;

    if (ex.options && ex.options.length > 0) {
      ex.options.forEach((opt) => {
        const btn = document.createElement('button');
        btn.className = 'opt-btn';
        btn.textContent = opt;
        btn.addEventListener('click', () => {
          document.querySelectorAll('.opt-btn').forEach(b => b.classList.remove('selected'));
          btn.classList.add('selected');
          this.selectedExerciseOption = opt;
        });
        optsContainer.appendChild(btn);
      });
    }
  }

  bindLessonEvents() {
    // Hint Ladder Button: Progressively unlocks 1 -> 2 -> 3
    this.btnRequestHint.addEventListener('click', () => {
      if (!this.currentLesson || !this.currentLesson.exercises) return;
      const ex = this.currentLesson.exercises[this.currentExerciseIndex];
      if (!ex || !ex.hints) return;

      this.hintLadderBox.style.display = 'block';
      this.currentHintStep = Math.min(3, this.currentHintStep + 1);

      const h1 = ex.hints.find(h => h.step === 1 || h.type === 'grammar_clue');
      const h2 = ex.hints.find(h => h.step === 2 || h.type === 'structural_frame');
      const h3 = ex.hints.find(h => h.step === 3 || h.type === 'worked_example');

      if (this.currentHintStep >= 1 && h1) {
        this.hintStep1.style.display = 'block';
        this.hintStep1Text.textContent = h1.text;
        this.hintLevelSpan.textContent = "2";
      }
      if (this.currentHintStep >= 2 && h2) {
        this.hintStep2.style.display = 'block';
        this.hintStep2Text.textContent = h2.text;
        this.hintLevelSpan.textContent = "3";
      }
      if (this.currentHintStep >= 3 && h3) {
        this.hintStep3.style.display = 'block';
        this.hintStep3Text.textContent = h3.text;
        this.btnRequestHint.style.display = 'none'; // Max ladder reached
      }
    });

    // Submit Exercise Answer
    const btnSubmitEx = document.getElementById('btn-submit-exercise');
    btnSubmitEx.addEventListener('click', async () => {
      if (!this.currentLesson) return;
      const ex = this.currentLesson.exercises[this.currentExerciseIndex];
      const answer = this.selectedExerciseOption || "";

      if (!answer) {
        alert("Bitte wähle eine Antwort aus!");
        return;
      }

      try {
        this.voice.setThinking();
        const resp = await fetch('/api/mira/exercise', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            exercise_id: ex.id,
            student_answer: answer
          })
        });

        const result = await resp.json();
        console.log("[MiraApp] Exercise evaluation result:", result);

        const fbCard = document.getElementById('exercise-feedback-card');
        fbCard.style.display = 'block';

        if (result.correct) {
          this.voice.setMood('happy');
          fbCard.innerHTML = `
            <div style="background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.35); border-radius:var(--radius-sm); padding:1rem;">
              <div style="color:#34d399; font-weight:700; font-size:0.95rem;">🎉 Ausgezeichnet, Sahil! Vollkommen richtig.</div>
              <p style="font-size:0.85rem; margin-top:0.4rem; color:var(--text-primary);">${this.escapeHtml(result.feedback)}</p>
              <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.4rem;">${this.escapeHtml(result.explanation)}</div>
              ${this.currentExerciseIndex < this.currentLesson.exercises.length - 1 ? 
                `<button class="btn-send" id="btn-next-exercise" style="margin-top:0.75rem;">Nächste Aufgabe ➔</button>` :
                `<div style="margin-top:0.5rem; color:#67e8f9; font-size:0.85rem;">🏆 Lektion erfolgreich abgeschlossen!</div>`
              }
            </div>
          `;
          if (document.getElementById('btn-next-exercise')) {
            document.getElementById('btn-next-exercise').addEventListener('click', () => {
              this.currentExerciseIndex++;
              this.displayCurrentExercise();
            });
          }
        } else {
          this.voice.setMood('serious');
          fbCard.innerHTML = `
            <div style="background:rgba(244,63,94,0.12); border:1px solid rgba(244,63,94,0.35); border-radius:var(--radius-sm); padding:1rem;">
              <div style="color:#fb7185; font-weight:700; font-size:0.95rem;">❌ Noch nicht ganz richtig:</div>
              <p style="font-size:0.85rem; margin-top:0.4rem; color:var(--text-primary);">${this.escapeHtml(result.feedback)}</p>
              <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.4rem;">${this.escapeHtml(result.explanation)}</div>
            </div>
          `;
        }

        // Mira explains feedback verbally
        this.speech.speakGerman(result.feedback);

      } catch (err) {
        console.error("[MiraApp] Exercise submission error:", err);
      }
    });
  }

  /* ────────────────────────────────────────────────────────
     4. SRS Spaced Repetition (SM-2) Flashcard Logic
     ──────────────────────────────────────────────────────── */
  async loadSRSData() {
    try {
      const resp = await fetch('/api/mira/srs/due');
      if (!resp.ok) return;
      const data = await resp.json();
      this.dueCards = data.cards || [];
      this.srsDueCount.textContent = `${this.dueCards.length} Karten fällig`;
      this.currentCardIndex = 0;
      this.displayCurrentCard();
      this.loadMistakesHistory(data.mistakes || []);
    } catch (e) {
      console.warn("[MiraApp] Failed to load SRS due cards:", e);
    }
  }

  displayCurrentCard() {
    this.flashcardStage.classList.remove('flipped');

    if (this.dueCards.length === 0 || this.currentCardIndex >= this.dueCards.length) {
      this.cardCategory.textContent = "Fertig für heute! 🎉";
      this.cardFrontPrompt.textContent = "Keine fälligen Karten mehr. Großartige Arbeit!";
      this.cardBackAnswer.textContent = "Alle Wiederholungen für heute erledigt.";
      this.cardBackExplanation.textContent = "Komm morgen wieder oder erstelle neue Karten im Gespräch.";
      return;
    }

    const card = this.dueCards[this.currentCardIndex];
    this.cardCategory.textContent = `Karte ${this.currentCardIndex + 1} von ${this.dueCards.length} • Wortschatz`;
    this.cardFrontPrompt.innerHTML = `${this.escapeHtml(card.word)} <button class="btn-vocab-audio" data-word="${this.escapeHtml(card.word)}" title="Aussprache anhören">🔊</button>`;
    this.cardBackAnswer.textContent = card.definition;
    this.cardBackExplanation.textContent = card.example || "Kein Beispielsatz.";
  }

  bindSRSEvents() {
    // Flip card on click or handle audio click
    this.flashcardStage.addEventListener('click', (e) => {
      const audioBtn = e.target.closest('.btn-vocab-audio');
      if (audioBtn) {
        e.stopPropagation();
        const word = audioBtn.dataset.word;
        if (word) this.speech.speakTextDirect(word, 0.85);
        return;
      }
      this.flashcardStage.classList.toggle('flipped');
    });

    // Rating buttons: 1, 3, 4, 5
    const rateButtons = document.querySelectorAll('.btn-rate');
    rateButtons.forEach(btn => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        if (this.dueCards.length === 0 || this.currentCardIndex >= this.dueCards.length) return;

        const grade = parseInt(btn.dataset.grade, 10);
        const card = this.dueCards[this.currentCardIndex];

        try {
          const resp = await fetch('/api/mira/srs/review', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              card_id: card.id,
              quality: grade
            })
          });
          const res = await resp.json();
          console.log("[MiraApp] SRS review response:", res);

          // Advance to next card
          this.currentCardIndex++;
          this.srsDueCount.textContent = `${Math.max(0, this.dueCards.length - this.currentCardIndex)} Karten fällig`;
          this.displayCurrentCard();

        } catch (err) {
          console.error("[MiraApp] SRS review submit error:", err);
        }
      });
    });
  }

  loadMistakesHistory(mistakes = []) {
    const container = document.getElementById('mistakes-table-container');
    if (!container) return;

    if (mistakes && mistakes.length > 0) {
      container.innerHTML = `
        <table style="width:100%; border-collapse:collapse; font-size:0.85rem; text-align:left;">
          <thead>
            <tr style="border-bottom:1px solid var(--border-subtle); background:rgba(255,255,255,0.02);">
              <th style="padding:0.75rem 1rem;">Kategorie</th>
              <th style="padding:0.75rem 1rem;">Dein Satz</th>
              <th style="padding:0.75rem 1rem;">Miras Korrektur</th>
              <th style="padding:0.75rem 1rem;">Erklärung</th>
            </tr>
          </thead>
          <tbody>
            ${mistakes.map(m => `
              <tr style="border-bottom:1px solid var(--border-subtle);">
                <td style="padding:0.6rem 1rem; color:var(--accent-cyan);">${this.escapeHtml(m.category)}</td>
                <td style="padding:0.6rem 1rem; color:#fca5a5; text-decoration:line-through;">${this.escapeHtml(m.original)}</td>
                <td style="padding:0.6rem 1rem; color:#86efac; font-weight:600;">${this.escapeHtml(m.corrected)}</td>
                <td style="padding:0.6rem 1rem; color:var(--text-secondary);">${this.escapeHtml(m.reason)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;
    }
  }

  /* ────────────────────────────────────────────────────────
     5. Profile & Character Settings Logic
     ──────────────────────────────────────────────────────── */
  async loadProfileData() {
    try {
      const [profResp, charResp] = await Promise.all([
        fetch('/api/mira/profile'),
        fetch('/api/mira/character')
      ]);

      if (profResp.ok) {
        const prof = await profResp.json();
        document.getElementById('header-learner-name').textContent = prof.display_name || "Sahil";
        document.getElementById('header-learner-level').textContent = `${prof.current_level} → B1`;
        document.getElementById('prof-level-select').value = prof.current_level || "B1";
        document.getElementById('prof-goals').value = (prof.learning_goals || []).join(', ');
      }

      if (charResp.ok) {
        const char = await charResp.json();
        if (char.correction_mode) this.correctionMode = char.correction_mode;
      }

      // Load OpenRouter settings from localStorage
      const savedKey = localStorage.getItem('mira_openrouter_key') || '';
      const savedModel = localStorage.getItem('mira_openrouter_model') || 'meta-llama/llama-3.3-70b-instruct';
      const keyInput = document.getElementById('openrouter-api-key');
      const modelInput = document.getElementById('openrouter-model');
      if (keyInput) keyInput.value = savedKey;
      if (modelInput) modelInput.value = savedModel;

      // Load explanation language setting
      const savedExplLang = localStorage.getItem('mira_expl_lang') || 'en';
      this.explanationLanguage = savedExplLang;
      const explSelect = document.getElementById('prof-expl-lang');
      if (explSelect) {
        explSelect.value = savedExplLang;
      }

    } catch (e) {
      console.warn("[MiraApp] Could not load profile/character:", e);
    }
  }

  bindSettingsEvents() {
    // Explanation language live switch
    const explSelect = document.getElementById('prof-expl-lang');
    if (explSelect) {
      explSelect.addEventListener('change', (e) => {
        this.explanationLanguage = e.target.value;
        localStorage.setItem('mira_expl_lang', e.target.value);
        console.log(`[MiraApp] Explanation language updated to: ${e.target.value}`);
      });
    }

    // Save Settings
    const btnSave = document.getElementById('btn-save-settings');
    if (btnSave) {
      btnSave.addEventListener('click', async () => {
        const targetLevel = document.getElementById('prof-level-select').value;
        const goalsInput = document.getElementById('prof-goals').value;
        const goals = goalsInput.split(',').map(g => g.trim()).filter(Boolean);

        const explLang = document.getElementById('prof-expl-lang')?.value || 'en';
        this.explanationLanguage = explLang;
        localStorage.setItem('mira_expl_lang', explLang);

        const openrouterKey = document.getElementById('openrouter-api-key')?.value.trim();
        const openrouterModel = document.getElementById('openrouter-model')?.value.trim();
        if (openrouterKey) {
          localStorage.setItem('mira_openrouter_key', openrouterKey);
        }
        if (openrouterModel) {
          localStorage.setItem('mira_openrouter_model', openrouterModel);
        }

        try {
          await Promise.all([
            fetch('/api/mira/profile', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ current_level: targetLevel, learning_goals: goals })
            }),
            fetch('/api/mira/character', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                correction_mode: this.correctionMode
              })
            })
          ]);
          alert("Einstellungen & OpenRouter-Konfiguration erfolgreich gespeichert!");
          this.loadProfileData();
        } catch (e) {
          alert("Fehler beim Speichern der Einstellungen: " + e.message);
        }
      });
    }


    // Export Data
    const btnExport = document.getElementById('btn-export-data');
    if (btnExport) {
      btnExport.addEventListener('click', async () => {
        try {
          const resp = await fetch('/api/mira/export');
          const data = await resp.json();
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `mira_learner_data_sahil_${new Date().toISOString().slice(0,10)}.json`;
          a.click();
          URL.revokeObjectURL(url);
        } catch (e) {
          alert("Export fehlgeschlagen: " + e.message);
        }
      });
    }

    // Reset Progress
    const btnReset = document.getElementById('btn-reset-data');
    if (btnReset) {
      btnReset.addEventListener('click', async () => {
        if (confirm("Möchtest du wirklich deinen gesamten Lernstand und alle Fehlerprotokolle zurücksetzen?")) {
          try {
            await fetch('/api/mira/reset', { method: 'POST' });
            alert("Lernstand wurde erfolgreich zurückgesetzt.");
            location.reload();
          } catch (e) {
            alert("Reset fehlgeschlagen: " + e.message);
          }
        }
      });
    }
  }

  escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  formatMarkdown(text) {
    if (!text) return '';
    let escaped = this.escapeHtml(text);
    // Bold
    escaped = escaped.replace(/\*\*(.*?)\*\*/g, '<strong style="color:#ffffff; font-weight:700;">$1</strong>');
    // Italic
    escaped = escaped.replace(/\*([^\*]+)\*/g, '<em style="color:#cbd5e1;">$1</em>');
    // Inline code
    escaped = escaped.replace(/`([^`]+)`/g, '<code style="background:rgba(255,255,255,0.1); padding:2px 5px; border-radius:4px; color:#67e8f9; font-family:monospace;">$1</code>');
    // Headers ## and ###
    escaped = escaped.replace(/^### (.*$)/gim, '<div style="font-weight:700; color:#67e8f9; margin-top:0.8rem; margin-bottom:0.3rem; font-size:0.95rem; border-bottom:1px solid rgba(103,232,249,0.2); padding-bottom:2px;">$1</div>');
    escaped = escaped.replace(/^## (.*$)/gim, '<div style="font-weight:700; color:#38bdf8; margin-top:0.9rem; margin-bottom:0.4rem; font-size:1.02rem; border-bottom:1px solid rgba(56,189,248,0.25); padding-bottom:3px;">$1</div>');
    return escaped;
  }
}

// Instantiate on DOM load
document.addEventListener('DOMContentLoaded', () => {
  window.miraApp = new MiraApp();
  window.miraApp.init();
});
