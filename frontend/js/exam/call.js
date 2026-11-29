/* The live practice call: starting it, the Pipecat WebSocket, reconnects and microphone capture. */
import { getMicrophoneStream, populateMicrophoneSelect } from '../mic-helper.js';
import { MISSING_KEY_HINT } from '../shared/account.js';

export const examCall = {
  async startExam({ guidedTarget = null } = {}) {
    if (this.isExamRunning) return;
    if (this.app.hasOpenRouterKey && !this.app.hasOpenRouterKey()) {
      this.examStatusLabel.textContent = MISSING_KEY_HINT;
      return;
    }
    this.setView('practice');
    this.isTargetCoaching = Boolean(guidedTarget);
    this.coachingTarget = guidedTarget;
    this.coachedPracticeSaved = false;
    this.timerRemaining = this.timerTotal;
    this.timerExpired = false;
    this.timerClosingInput = false;
    this.timerDrainPending = false;
    this.updateTimerDisplay();
    this.app.live?.stop();
    this.app.speech.stopListening();
    this.app.speech.stopSpeaking();
    this.app.speech.isLiveSession = true;
    document.body.classList.add('live-call-active');
    const generation = ++this.generation;
    this.connected = false;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttempts = 0;
    this.resetFullCourse();
    this.createPracticeSession();
    this.coachingTranscriptStartIndex = this.sessionTranscriptStartIndex;
    this.resetExamStage();
    this.awaitingOpening = this.whoStarts === 'mira' || this.scriptedRound();
    // Pipecat's synthetic Mira opener is tagged turn 0; accept it before the first learner turn.
    this.currentTurnId = 0;
    this.isMuted = false;
    this.btnMute.textContent = 'Stummschalten';
    this.timerRemaining = this.timerTotal;
    this.updateTimerDisplay();
    this.examStatusLabel.textContent = 'Verbindung wird aufgebaut…';
    this.connectTimer = setTimeout(() => {
      if (generation === this.generation) this.fail('Verbindung fehlgeschlagen. Bitte erneut starten.');
    }, 30000);
    try {
      this.btnStart.textContent = this.isTargetCoaching ? 'Übung beenden' : 'Prüfung beenden';
      this.btnStart.classList.add('active-exam');
      this.btnMute.disabled = false;
      this.btnInterrupt.disabled = false;
      if (this.btnEvaluate) this.btnEvaluate.disabled = this.isTargetCoaching;
      this.isExamRunning = true;
      this.setExamControlsDisabled(true);
      this.ifRenderTranscript();
      if (this.scorecardContainer) this.scorecardContainer.style.display = 'none';

      // Setup audio context
      try {
        this.audioContext = new AudioContext({ sampleRate: 16000, latencyHint: 'interactive' });
      } catch (_) {
        this.audioContext = new AudioContext({ latencyHint: 'interactive' });
      }
      await this.audioContext.resume();
      if (generation !== this.generation) return;

      // Get mic using smart physical hardware selector
      const selectedMicId = this.micSelect?.value || null;
      const stream = await getMicrophoneStream(selectedMicId);
      void populateMicrophoneSelect(this.micSelect, null, stream.getAudioTracks?.()[0]?.getSettings?.().deviceId);

      if (generation !== this.generation) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      this.microphone = stream;
      stream.getAudioTracks().forEach(track => {
        track.onended = () => { if (generation === this.generation) this.fail('Mikrofon getrennt. Bitte neu verbinden.'); };
      });
      await this.audioContext.audioWorklet.addModule('/js/live-capture-worklet.js');
      if (generation !== this.generation) return;
      this.capture = new AudioWorkletNode(this.audioContext, 'mira-capture');
      this.micSource = this.audioContext.createMediaStreamSource(this.microphone);
      this.micSource.connect(this.capture);
      this.capture.connect(this.audioContext.destination);

      this.capture.port.onmessage = (event) => {
        if (generation === this.generation && this.connected) this.captureFrame(event.data);
      };

      this.connectWebSocket(generation);

    } catch (err) {
      if (generation === this.generation) this.fail('Prüfung konnte nicht gestartet werden: ' + err.message);
    }
  },

  connectWebSocket(generation) {
    clearTimeout(this.connectTimer);
    const socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/api/mira/live/pipecat`);
    this.socket = socket;
    clearTimeout(this.socketReadyTimer);
    this.socketReadyTimer = setTimeout(() => {
      if (generation === this.generation && socket === this.socket) {
        this.handlePipecatSocketFailure(generation, socket, 'Mira hat nicht rechtzeitig geantwortet.');
      }
    }, 12000);
    socket.onopen = () => {
      if (generation !== this.generation || socket !== this.socket) return;
      const voiceSettings = this.app.speech.calculateTtsParams();
      const start = {
        scenario: 'free_conversation',
        sample_rate: this.audioContext.sampleRate,
        tts_voice: this.app.speech.neuralVoice,
        tts_rate: voiceSettings.rateParam,
        tts_volume: voiceSettings.volumeParam,
        tts_pitch: voiceSettings.pitchParam,
        exam_mode: this.isTargetCoaching ? 'teacher' : this.activeMode,
        exam_teil: this.activeTeil,
        exam_topic: this.isTargetCoaching ? 'Gezieltes Korrekturtraining' : this.getCurrentTopicTitle(),
        exam_level: this.level,
        pace: 'patient',
        who_starts: this.isTargetCoaching ? 'mira' : this.hasConnected ? 'user' : this.scriptedRound() ? 'mira' : (this.whoStarts || 'mira'),
        resume_session: this.hasConnected,
        initial_turn_id: this.currentTurnId,
      };
      if (this.fullExamRunning()) start.exam_full_topics = this.fullTopicTitles();
      if (this.isTargetCoaching && this.coachingTarget) {
        start.guided_target = {
          id: this.coachingTarget.id,
          previous_form: this.coachingTarget.original_text,
          target_form: this.coachingTarget.corrected_text,
          focus: this.coachingTarget.category,
          reason: this.coachingTarget.reason
        };
      }
      if (this.hasConnected) start.conversation_history = this.getRecentSessionHistory();
      if (this.hasConnected && this.scriptedRound()) start.exam_step = this.examStep;
      if (this.hasConnected && this.examStage) {
        start.exam_stage = this.examStage;
        start.exam_stage_elapsed = Math.max(0, (Date.now() - this.examStageStartedAt) / 1000);
      }
      try { socket.send(JSON.stringify(start)); }
      catch (_) { this.handlePipecatSocketFailure(generation, socket, 'Die Verbindung wurde kurz unterbrochen.'); }
    };
    socket.onmessage = event => {
      if (generation !== this.generation || socket !== this.socket) return;
      try { this.handleLiveEvent(JSON.parse(event.data)); }
      catch (_) { this.fail('Ungültige Audioantwort. Bitte erneut starten.'); }
    };
    socket.onerror = () => {
      if (generation === this.generation && socket === this.socket) {
        this.handlePipecatSocketFailure(generation, socket, 'Die Audioverbindung wurde kurz unterbrochen.');
      }
    };
    socket.onclose = () => {
      if (generation === this.generation && socket === this.socket) {
        this.handlePipecatSocketFailure(generation, socket, 'Die Verbindung wurde kurz unterbrochen.');
      }
    };
  },

  getRecentSessionHistory() {
    const turns = this.currentSession?.teil === this.activeTeil
      ? this.currentSession.turns
      : this.activeTranscript.slice(this.sessionTranscriptStartIndex || 0);
    return turns.slice(-20)
      .filter(turn => (turn.role === 'user' || turn.role === 'teacher') && turn.content?.trim())
      .map(turn => ({
        role: turn.role === 'teacher' ? 'assistant' : 'user',
        content: turn.content.trim().slice(0, 800),
      }));
  },

  handlePipecatSocketFailure(generation, socket, message) {
    if (generation !== this.generation || (socket && socket !== this.socket) || !this.isExamRunning) return;
    // The round was ending anyway: end it with the transcript there is instead of reconnecting.
    if (this.timerDrainPending) {
      this.completeDrain();
      return;
    }
    if (socket) {
      this.socket = null;
      try { socket.close(); } catch (_) { /* socket is already closed */ }
    }
    this.connected = false;
    clearTimeout(this.socketReadyTimer);
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    clearInterval(this.pingTimer);
    this.clearAudioPlayback();
    if (!this.reconnecting) {
      this.reconnecting = true;
      this.microphone?.getAudioTracks().forEach(track => { track.enabled = false; });
      this.stopTimer();
    }
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      this.fail(`${message} Wiederherstellung nach ${this.maxReconnectAttempts} Versuchen fehlgeschlagen. Bitte starte die Prüfung erneut.`);
      return;
    }
    const attempt = ++this.reconnectAttempts;
    const delays = [450, 1100, 2200];
    this.examStatusLabel.textContent = `Verbindung unterbrochen · Wiederherstellung ${attempt} von ${this.maxReconnectAttempts}…`;
    clearTimeout(this.reconnectTimer);
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      if (generation !== this.generation || !this.isExamRunning) return;
      try { this.connectWebSocket(generation); }
      catch (_) { this.handlePipecatSocketFailure(generation, null, message); }
    }, delays[attempt - 1]);
  },

  fail(message) {
    this.stopExam();
    this.examStatusLabel.textContent = message;
  },

  armResponseWatchdog(timeoutMs, message) {
    if (!this.isExamRunning || !this.connected) return;
    clearTimeout(this.responseWatchdogTimer);
    const generation = this.generation;
    const socket = this.socket;
    this.responseWatchdogTimer = setTimeout(() => {
      this.responseWatchdogTimer = null;
      if (!this.isExamRunning || !this.connected || generation !== this.generation) return;
      this.handlePipecatSocketFailure(generation, socket, message);
    }, timeoutMs);
  },

  captureFrame({ pcm, rms }) {
    if (!this.connected || this.socket?.readyState !== WebSocket.OPEN) return;
    if (this.socket.bufferedAmount > 512000) {
      this.fail('Die Audioverbindung ist überlastet. Bitte neu verbinden.');
      return;
    }
    const levelFill = document.getElementById('exam-mic-level-fill');
    if (levelFill && rms != null) {
      levelFill.style.width = Math.min(100, Math.round(rms * 350)) + '%';
    }
    this.socket.send(
      (this.isMuted || this.timerClosingInput || this.awaitingOpening || this.partnerPresenting || this.announcing || this.cutOff)
        ? new ArrayBuffer(pcm.byteLength)
        : pcm
    );
  },
};
