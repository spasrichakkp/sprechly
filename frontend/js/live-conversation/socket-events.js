/* Events from the WebSocket providers: Mira's reply, transcripts, board notes, corrections and call limits. */

export const socketEvents = {
  handleOpenRouterEvent(event) {
    if (event.type === 'conversation_started') {
      this.app.currentConversationId = event.conversation_id || this.app.currentConversationId;
      void this.app.refreshMiraHistory?.();
      return;
    }
    if (event.type === 'ready') {
      this.ready(event);
      return;
    }
    if (String(event.type).startsWith('brick_')) {
      // Like corrections never stale: it belongs to a finished spoken turn.
      this.app?.bausteine?.handleLiveEvent(event);
      return;
    }
    if (event.type === 'learner_correction') {
      // Never stale: it belongs to a finished learner sentence even if a newer turn began.
      this.app?.handleLearnerCorrection?.(event.correction, {
        row: this.rows.get(`user-${event.turn_id}`)?.element || null,
        strip: true,
      });
      return;
    }
    if (event.type === 'session_ended') {
      // The server ended the call (inactivity or maximum length): stop instead of reconnecting.
      this.stop();
      this.detail.textContent = event.message || 'Das Gespräch wurde beendet. Dein Verlauf ist gespeichert.';
      return;
    }
    if (event.type === 'session_idle_warning') {
      this.idleWarningShown = true;
      this.detail.textContent = `Bist du noch da? Ohne Sprechen endet das Gespräch in ${event.seconds_left} Sekunden.`;
      return;
    }
    if (event.type === 'pong') {
      const pingId = Number(event.ping_id);
      if (
        this.transport === 'pipecat' && Number.isInteger(pingId)
        && pingId > this.lastPongSequence && pingId <= this.pingSequence
      ) {
        this.lastPongSequence = pingId;
        this.lastPongAt = Date.now();
      }
      return;
    }
    if (event.type === 'provider_error' && this.transport === 'pipecat') {
      this.handlePipecatSocketFailure(
        this.generation,
        this.socket,
        event.message || 'Die Sprachausgabe wurde unterbrochen. Verbindung wird wiederhergestellt.'
      );
      return;
    }
    if (this.transport === 'pipecat' || this.transport === 'livekit') {
      if (['user_speech_start', 'user_text_start', 'turn_cancelled'].includes(event.type)) {
        if (event.turn_id < this.turnId) return;
        this.turnId = event.turn_id;
        clearTimeout(this.responseWatchdogTimer);
        this.responseWatchdogTimer = null;
        this.clearOutput();
        this.awaitingPipecatTurn = false;
        this.userSpeaking = event.type === 'user_speech_start';
        if (this.idleWarningShown) {
          this.idleWarningShown = false;
          this.detail.textContent = 'Sprich einfach weiter. Du kannst Mira jederzeit unterbrechen.';
        }
        if (event.type === 'user_text_start' && event.text) {
          this.updateTranscript(`user-${event.turn_id}`, 'user', event.text, true);
          const requestedMode = this.app.parseConversationModeCommand?.(event.text);
          if (requestedMode) this.app.setCorrectionMode(requestedMode);
        }
        this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Ich höre dir zu…');
        return;
      }
      if (event.type === 'user_speech_stop') {
        if (event.turn_id !== this.turnId) return;
        this.userSpeaking = false;
        if (event.response_expected === false || (!event.text?.trim() && !event.transcription_uncertain)) {
          clearTimeout(this.responseWatchdogTimer);
          this.responseWatchdogTimer = null;
          this.setStatus('listening', 'Nicht verstanden · Bitte sprich noch einmal');
          return;
        }
        this.replyStartedAt = performance.now();
        this.firstAudioMeasured = false;
        if (event.transcription_uncertain) {
          this.detail.textContent = 'Mira hat dich akustisch nicht sicher verstanden. Dieser Satz wird nicht bewertet; sie bittet dich um eine Wiederholung.';
        }
        if (event.text) {
          this.updateTranscript(`user-${event.turn_id}`, 'user', event.text, true);
          const requestedMode = this.app.parseConversationModeCommand?.(event.text);
          if (requestedMode) this.app.setCorrectionMode(requestedMode);
        }
        this.setStatus('thinking', 'Mira antwortet…');
        this.armResponseWatchdog(
          45000,
          'Mira antwortet nicht. Die Sprachverbindung wird wiederhergestellt.'
        );
        return;
      }
      if (this.awaitingPipecatTurn && event.turn_id != null) return;
    }
    if (event.turn_id != null && event.turn_id !== this.turnId) return;
    if (event.type === 'error') {
      if (this.transport === 'pipecat' || this.transport === 'livekit') { this.fail(event.message); return; }
      if (this.connecting) {
        if (this.transport === 'gemini') {
          console.warn('[MiraLive] Gemini connection error, falling back to OpenRouter:', event.message);
          this.transport = 'openrouter';
          if (this.provider) this.provider.value = 'openrouter';
          this.setStatus('connecting', 'Wechsle automatisch zu OpenRouter Audio…');
          this.connectLiveSocket('openrouter', this.app.activeTopicId(), this.generation);
          return;
        }
        this.fail(event.message);
      } else {
        this.clearOutput();
        this.detail.textContent = event.message;
        this.setStatus('listening', 'Versuche es noch einmal');
      }
    } else if (event.type === 'response_start') {
      this.outputDone = false;
      this.nextAudioTime = this.audioContext.currentTime + 0.06;
      if (this.transport === 'pipecat' || this.transport === 'livekit') {
        this.armResponseWatchdog(
          25000,
          'Mira hat keine Sprachausgabe gesendet. Die Verbindung wird wiederhergestellt.'
        );
      }
    } else if (event.type === 'audio') {
      if (this.transport === 'pipecat' || this.transport === 'livekit') {
        this.armResponseWatchdog(
          25000,
          'Miras Sprachausgabe ist stecken geblieben. Die Verbindung wird wiederhergestellt.'
        );
      }
      this.playPCM(event.data);
    } else if (event.type === 'transcript') {
      this.updateTranscript(`assistant-${event.turn_id}`, 'teacher', event.delta);
    } else if (event.type === 'board_action') {
      console.log('[MiraLive] Received synchronized teacher board action:', event.action);
      if (window.miraWhiteboard) {
        window.miraWhiteboard.handleTeacherActions([event.action]);
      }
      const btnTafel = document.getElementById('btn-toggle-live-tafel');
      if (btnTafel) {
        btnTafel.classList.add('tafel-action-pulse');
        setTimeout(() => btnTafel.classList.remove('tafel-action-pulse'), 3000);
      }
    } else if (event.type === 'response_done') {
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      this.outputDone = true;
      if (this.transport === 'livekit' && this.livekitRoom) {
        this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
      } else {
        this.finishPlaybackIfDone();
      }
      void this.app.refreshMiraHistory?.();
    } else if (event.type === 'interrupted') {
      this.clearOutput();
      this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
    }
  },

  updateTranscript(id, role, text, replace = false) {
    let row = this.rows.get(id);
    if (!row) {
      const element = document.createElement('div');
      element.className = `msg-row ${role} live-transcript`;
      const sender = document.createElement('span');
      sender.className = 'msg-sender';
      sender.textContent = role === 'teacher' ? 'Mira · Live' : 'Du · Live';
      const bubble = document.createElement('div');
      bubble.className = 'msg-bubble';
      element.append(sender, bubble);
      this.app.chatHistoryEl.append(element);
      row = { element, bubble, text: '', role };
      this.rows.set(id, row);
    }
    row.text = replace ? text : row.text + text;
    row.bubble.textContent = row.text;
    if (role === 'teacher') {
      this.app.voice.lastSpokenText = row.text;
      this.app.voice.setReplayAvailable?.(Boolean(row.text));
      this.app.voice.subtitlesText.textContent = row.text;
    }
    this.app.scrollToBottom();
  },
};
