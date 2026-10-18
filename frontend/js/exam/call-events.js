/* Events from the practice call, including the B2 Teil 1 stages (1A talk, 1B questions, 1C Mira). */

export const examCallEvents = {
  handleLiveEvent(event) {
    if (event.type === 'ready') {
      clearTimeout(this.connectTimer);
      clearTimeout(this.socketReadyTimer);
      clearTimeout(this.reconnectTimer);
      clearInterval(this.pingTimer);
      const resumed = this.hasConnected;
      this.hasConnected = true;
      this.reconnecting = false;
      this.connected = true;
      this.awaitingTurn = false;
      if (resumed && this.awaitingOpening) {
        this.awaitingOpening = false;
        this.outputDone = false;
      }
      this.microphone?.getAudioTracks().forEach(track => { track.enabled = !this.isMuted; });
      if (!this.awaitingOpening && !this.isTargetCoaching) this.startTimer();
      this.examStatusLabel.textContent = this.isTargetCoaching
        ? 'Korrekturtraining verbunden · Mira fragt zuerst'
        : resumed
        ? 'Verbindung wiederhergestellt · Übung fortsetzen'
        : this.whoStarts === 'mira'
        ? 'Mira beginnt gleich · Hör kurz zu'
        : 'Du bist dran · Sprich einfach los';
      this.app.voice.setState('listening');
      this.pingTimer = setInterval(() => {
        const socket = this.socket;
        if (!this.connected || socket?.readyState !== WebSocket.OPEN) return;
        if (Date.now() - this.lastPongAt > 45000) {
          this.handlePipecatSocketFailure(this.generation, socket, 'Die Verbindung antwortet nicht mehr.');
          return;
        }
        const pingId = ++this.pingSequence;
        try { socket.send(JSON.stringify({ type: 'ping', ping_id: pingId })); }
        catch (_) { this.handlePipecatSocketFailure(this.generation, socket, 'Die Verbindung wurde kurz unterbrochen.'); }
      }, 15000);
      this.lastPongAt = Date.now();
      this.lastPongSequence = this.pingSequence;
      clearTimeout(this.reconnectResetTimer);
      this.reconnectResetTimer = setTimeout(() => {
        if (this.isExamRunning && !this.reconnecting) this.reconnectAttempts = 0;
      }, 60000);
      return;
    }
    if (event.type === 'pong') {
      const pingId = Number(event.ping_id);
      if (Number.isInteger(pingId) && pingId > this.lastPongSequence && pingId <= this.pingSequence) {
        this.lastPongSequence = pingId;
        this.lastPongAt = Date.now();
      }
      return;
    }
    if (event.type === 'session_ended') {
      // The server ended the round (inactivity or maximum length): stop instead of reconnecting.
      // The transcript is saved, so the round can still be evaluated from Verlauf.
      this.stopExam();
      this.examStatusLabel.textContent = event.message || 'Die Übung wurde beendet. Dein Verlauf ist gespeichert.';
      return;
    }
    if (event.type === 'exam_stage') {
      this.handleExamStage(event);
      return;
    }
    if (event.type === 'round_finished') {
      // The server has saved the last sentence: now the call may close and the round be evaluated.
      this.completeDrain();
      return;
    }
    if (event.type === 'session_idle_warning') {
      this.examStatusLabel.textContent = `Bist du noch da? Ohne Sprechen endet die Übung in ${event.seconds_left} Sekunden.`;
      return;
    }
    if (event.type === 'provider_error') {
      this.handlePipecatSocketFailure(
        this.generation,
        this.socket,
        event.message || 'Mira hat die Sprachausgabe unterbrochen. Verbindung wird wiederhergestellt.'
      );
      return;
    }
    if (['user_speech_start', 'user_text_start', 'turn_cancelled'].includes(event.type)) {
      if (event.turn_id < this.currentTurnId) return;
      this.currentTurnId = event.turn_id;
      this.awaitingTurn = false;
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      this.clearAudioPlayback();
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = 'Ich höre dir zu…';
      return;
    }
    if (event.turn_id != null && (event.turn_id !== this.currentTurnId || this.awaitingTurn)) return;
    if (event.type === 'user_speech_stop') {
      this.handleLearnerTurnStop(event);
    } else if (event.type === 'response_start') {
      this.outputDone = false;
      this.app.voice.lastSpokenText = '';
      this.armResponseWatchdog(
        25000,
        'Mira hat keine Sprachausgabe gesendet. Die Verbindung wird wiederhergestellt.'
      );
    } else if (event.type === 'interrupted') {
      this.clearAudioPlayback();
    } else if (event.type === 'transcript') {
      this.appendTranscript('teacher', event.delta);
      this.app.voice.lastSpokenText = (this.app.voice.lastSpokenText || '') + event.delta;
      if (this.app.voice.subtitlesText) this.app.voice.subtitlesText.textContent = this.app.voice.lastSpokenText;
    } else if (event.type === 'audio') {
      this.app.voice.setState('speaking');
      this.examStatusLabel.textContent = 'Mira spricht…';
      this.armResponseWatchdog(
        25000,
        'Miras Sprachausgabe ist stecken geblieben. Die Verbindung wird wiederhergestellt.'
      );
      this.playPCM(event.data);
    } else if (event.type === 'board_action') {
      console.log('[MiraB1Exam] Synchronized board action received:', event.action);
      if (window.miraWhiteboard) {
        window.miraWhiteboard.handleTeacherActions([event.action]);
      }
    } else if (event.type === 'response_done') {
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      this.outputDone = true;
      this.finishPlayback();
    } else if (event.type === 'error') {
      this.fail(event.message || 'Prüfungsfehler. Bitte erneut starten.');
    }
  },

  handleLearnerTurnStop(event) {
    if (this.timerDrainPending) {
      // The round is ending: the sentence goes into the evaluation; Mira does not answer it.
      if (event.text) this.appendTranscript('user', event.text);
      return;
    }
    if (event.reply_held) {
      // B2 Teil 1A: the learner's talk continues; Mira only listens.
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      if (event.text) this.appendTranscript('user', event.text);
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = 'Sprich weiter · Mira hört zu';
      return;
    }
    if (event.response_expected === false || (!event.text?.trim() && !event.transcription_uncertain)) {
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = 'Nicht verstanden · Bitte sprich noch einmal';
      return;
    }
    if (event.text) this.appendTranscript('user', event.text);
    this.examStatusLabel.textContent = event.transcription_uncertain
      ? 'Nicht sicher erkannt · Mira bittet dich um Wiederholung; dieser Satz wird nicht bewertet.'
      : 'Mira antwortet…';
    this.app.voice.setState('thinking');
    this.armResponseWatchdog(
      45000,
      'Mira antwortet nicht. Die Sprachverbindung wird wiederhergestellt.'
    );
  },

  // B2 Teil 1 stages sent by the server (1A talk → 1B questions → 1C partner → done).
  resetExamStage() {
    this.examStage = null;
    this.examStageStartedAt = 0;
    this.partnerPresenting = false;
    clearInterval(this.stageClockTimer);
    clearTimeout(this.stageDoneTimer);
    if (this.stageBanner) this.stageBanner.hidden = true;
  },

  handleExamStage(event) {
    const stage = event.stage;
    this.examStage = stage;
    this.examStageStartedAt = Date.now();
    clearInterval(this.stageClockTimer);
    if (this.stageBanner) {
      this.stageBanner.hidden = false;
      this.stageBanner.dataset.stage = stage;
    }
    if (this.stageLabel) this.stageLabel.textContent = event.label || '';
    if (this.stageClock) this.stageClock.textContent = '';
    if (stage === 'talk') {
      const endsAt = Date.now() + Number(event.seconds_left ?? 120) * 1000;
      const tick = () => {
        const left = Math.max(0, Math.round((endsAt - Date.now()) / 1000));
        if (this.stageClock) this.stageClock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
      };
      tick();
      this.stageClockTimer = setInterval(tick, 1000);
      this.examStatusLabel.textContent = 'Deine Präsentation läuft · Mira unterbricht dich nicht';
    } else if (stage === 'talk_over') {
      this.examStatusLabel.textContent = 'Die zwei Minuten sind um · Bitte beende deinen Satz';
    } else if (stage === 'questions') {
      this.examStatusLabel.textContent = 'Die Prüferin stellt dir jetzt Fragen';
    } else if (stage === 'partner') {
      // Mira's own presentation: keep the microphone closed until she has asked her question.
      this.partnerPresenting = true;
      this.examStatusLabel.textContent = event.aspect
        ? `Mira präsentiert · Achte besonders auf: ${event.aspect}`
        : 'Mira präsentiert · Mach dir Notizen';
    } else if (stage === 'done') {
      this.examStatusLabel.textContent = 'Teil 1 ist beendet · Deine Auswertung folgt gleich';
      // If the closing words never arrive, still end the round.
      clearTimeout(this.stageDoneTimer);
      this.stageDoneTimer = setTimeout(() => {
        if (this.isExamRunning && this.examStage === 'done') this.finishPracticeSession();
      }, 25000);
    }
  },
};
