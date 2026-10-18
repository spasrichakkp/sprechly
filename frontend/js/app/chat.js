/* Einfach Reden by typing: sending a turn, correction modes and the Tafel check of typed sentences. */

export const chat = {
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

    // Scenario select (same list as the header picker)
    document.getElementById('select-scenario')?.addEventListener('change', (e) => {
      const target = this.scenarios.find(s => s.id === e.target.value);
      if (target) void this.selectScenario(target.id, target.title, target.prompt_context);
    });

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
  },

  setCorrectionMode(mode, announceInLive = false, { persist = true } = {}) {
    const selected = mode === 'guided_practice' ? 'guided_practice' : 'conversation';
    const changed = this.correctionMode !== selected;
    this.correctionMode = selected;
    localStorage.setItem('mira_conversation_mode', selected);
    document.getElementById('mode-btn-conversation')?.classList.toggle('active', selected === 'conversation');
    document.getElementById('mode-btn-guided')?.classList.toggle('active', selected === 'guided_practice');
    const settingsSelect = document.getElementById('mira-correction-style');
    if (settingsSelect) settingsSelect.value = selected;
    // The server keeps the mode, so the next visit (and Settings) start from it.
    if (changed && persist) {
      fetch('/api/mira/character', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ correction_mode: selected })
      }).catch(error => console.warn('[MiraApp] Could not save the correction mode:', error));
    }
    if (changed && announceInLive && this.live?.active) {
      const command = selected === 'guided_practice'
        ? 'Mode 2: Lehrer.' : 'Mode 1: SprachPartner.';
      this.live.sendText(command);
    }
  },

  parseConversationModeCommand(text) {
    const value = text.trim().replace(/[.!?]+$/, '').trim();
    if (/^(?:mode\s*1\s*:?\s*(?:sprachpartner)?|sprachpartner(?:modus)?)$/i.test(value)) {
      return 'conversation';
    }
    if (/^(?:mode\s*2\s*:?\s*(?:lehrer)?|lehrer(?:modus)?)$/i.test(value)) {
      return 'guided_practice';
    }
    return null;
  },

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
    const userRow = this.appendUserMessage(userText);
    this.chatHistory.push({ role: 'user', content: userText });
    const tafelChecked = !requestedMode && this.correctionMode !== 'exam_simulation';
    if (tafelChecked) void this.checkTypedSentenceForTafel(userText, userRow);

    // 2. Set Mira to Thinking state
    this.voice.setThinking();

    try {
      // 3. Send turn to backend /api/mira/turn (with OpenRouter and active scenario)
      const openrouterModel = localStorage.getItem('mira_openrouter_model') || undefined;
      const activeExplLang = this.explanationLanguage || 'en';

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
          openrouter_model: openrouterModel,
          tafel_checked: tafelChecked,
          tafel_session_id: this.tafelSessionId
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
      const comma = this.learnerName ? `, ${this.learnerName}` : '';
      const fallbackText = `Entschuldige${comma}. Kannst du das bitte noch einmal wiederholen?`;
      this.appendTeacherMessage(fallbackText, `Excuse me${comma}. Could you please repeat that?`);
      this.speech.speakGerman(fallbackText);
      this.voice.setIdle();
    }
  },

  /* Typed messages get the same Tafel check as spoken ones, beside /turn so the
     reply is never delayed. Failures stay silent: no guessed correction is shown. */
  async checkTypedSentenceForTafel(text, row) {
    try {
      const resp = await fetch('/api/mira/tafel/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          scenario_id: this.currentScenarioId || 'free_conversation',
          tafel_session_id: this.tafelSessionId
        })
      });
      if (!resp.ok) return;
      const { corrections = [] } = await resp.json();
      corrections.forEach(correction => this.handleLearnerCorrection(correction, { row, notify: false }));
      if (corrections.length) this.showTafelToast(corrections);
    } catch (error) {
      console.warn('[MiraApp] Tafel check failed:', error);
    }
  },
};
