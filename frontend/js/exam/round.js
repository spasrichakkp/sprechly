/* A round's timer and its end: stopping the call, Tafel corrections and coached practice. */
import { tafelSummary } from '../shared/tafel-corrections.js';

// The server finishes the learner's last turn, saves it and answers round_finished (it gives up
// itself after about 9 s); this only ends the round if that answer never arrives.
export const ROUND_FINISH_WAIT_MS = 12000;

export const examRound = {
  stopExamIfRunning() {
    if (this.isExamRunning) this.stopExam();
  },

  startTimer() {
    this.stopTimer();
    // A telc partner round follows its course, not a clock: it ends when the course is complete.
    if (this.scriptedRound()) return;
    this.timerInterval = setInterval(() => {
      if (this.timerRemaining > 0) {
        this.timerRemaining -= 1;
        this.updateTimerDisplay();
        if (this.timerRemaining === 30) {
          this.examStatusLabel.textContent = '⏳ Noch 30 Sekunden!';
        }
        if (this.timerRemaining === 0) this.handleTimeExpired();
      }
    }, 1000);
  },

  // Clear the handle too: the next round's opening only starts the timer when none is set.
  stopTimer() {
    clearInterval(this.timerInterval);
    this.timerInterval = null;
  },

  // "Prüfung beenden": the last sentence goes into the evaluation before the call closes.
  finishPracticeSession() {
    if (!this.isExamRunning || this.timerDrainPending) return;
    const done = () => this.endRoundAndEvaluate();
    if (!this.requestRoundEnd('Prüfung wird beendet · Mira sichert deinen letzten Satz …', done)) done();
  },

  endRoundAndEvaluate() {
    if (this.fullExamRunning()) {
      void this.finishFullExam();
      return;
    }
    const currentTurns = (
      (this.currentSession?.turns?.length ? this.currentSession.turns : null) ||
      this.activeTranscript.slice(this.sessionTranscriptStartIndex || 0)
    );
    const hasLearnerTurns = currentTurns.some(t => t.role === 'user' && !t.coached && !t.edited && t.content?.trim());
    this.stopExam();
    if (hasLearnerTurns) {
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Prüfung beendet · Deine Auswertung wird erstellt…';
      void this.evaluateExam({ automatic: true });
    } else {
      this.hideEvaluationLoader();
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Prüfung beendet · Noch keine Schülersätze im Transkript.';
    }
  },

  handleTimeExpired() {
    if (this.timerExpired) return;
    this.timerExpired = true;
    this.stopTimer();
    const done = () => this.finishTimedTraining();
    if (!this.requestRoundEnd('Zeit abgelaufen · Mira sichert deinen letzten Satz …', done)) done();
  },

  // Ask the server to finish the learner's last turn: it ends the turn without waiting for the
  // pause, saves and sends it (user_speech_stop), then round_finished. Until then the microphone
  // streams silence and the socket stays open. False when there is no open call to ask.
  requestRoundEnd(message, done) {
    if (!this.connected || this.socket?.readyState !== WebSocket.OPEN) return false;
    try {
      this.socket.send(JSON.stringify({ type: 'finish' }));
    } catch (_) {
      return false;
    }
    this.timerClosingInput = true;
    this.timerDrainPending = true;
    this.drainDone = done;
    if (this.btnStart) {
      this.btnStart.disabled = true;
      this.btnStart.textContent = 'Wird beendet…';
    }
    this.examStatusLabel.textContent = message;
    this.showEvaluationLoader('Dein letzter Satz wird gesichert …', 'Gleich danach erstellt Mira deine Auswertung.');
    clearTimeout(this.timerDrainTimeout);
    this.timerDrainTimeout = setTimeout(() => this.completeDrain(), ROUND_FINISH_WAIT_MS);
    return true;
  },

  completeDrain() {
    if (!this.timerDrainPending) return;
    clearTimeout(this.timerDrainTimeout);
    this.timerDrainTimeout = null;
    this.timerDrainPending = false;
    const done = this.drainDone;
    this.drainDone = null;
    done?.();
  },

  finishTimedTraining() {
    this.timerDrainPending = false;
    this.timerDrainTimeout = null;
    this.stopExam();
    this.examStatusLabel.textContent = 'Zeit abgelaufen · Mira wertet dein Deutsch jetzt aus.';
    void this.evaluateExam({ automatic: true });
  },

  stopExam() {
    const coachedTarget = this.isTargetCoaching ? this.coachingTarget : null;
    const coachedTurns = coachedTarget
      ? this.activeTranscript.slice(this.coachingTranscriptStartIndex).filter(
        turn => turn.role === 'user' && turn.coached && turn.content?.trim()
      ).map(turn => turn.content.trim())
      : [];
    const saveCoachedPractice = Boolean(
      coachedTarget?.id && coachedTurns.length && !this.coachedPracticeSaved
    );
    this.coachedPracticeSaved = this.coachedPracticeSaved || saveCoachedPractice;
    if (coachedTarget) {
      this.sessionStartsByTeil[this.activeTeil] = this.activeTranscript.length;
    }
    if (this.currentSession?.status === 'running') {
      this.currentSession.status = 'ended';
      this.currentSession.endedAt = new Date().toISOString();
    }
    this.saveTranscriptsToStorage();
    clearTimeout(this.timerDrainTimeout);
    this.timerDrainTimeout = null;
    this.timerDrainPending = false;
    this.drainDone = null;
    this.generation += 1;
    this.connected = false;
    this.awaitingOpening = false;
    this.isExamRunning = false;
    clearTimeout(this.connectTimer);
    clearTimeout(this.socketReadyTimer);
    clearTimeout(this.reconnectTimer);
    clearTimeout(this.reconnectResetTimer);
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    clearInterval(this.pingTimer);
    this.app.speech.isLiveSession = false;
    document.body.classList.remove('live-call-active');
    this.stopTimer();
    clearInterval(this.fullClockTimer);
    this.clearStallTimer();
    this.clearAudioPlayback();
    this.resetExamStage();
    this.updateTimerDisplay();
    this.disconnectPlaybackBus();

    this.microphone?.getTracks().forEach(t => t.stop());
    this.capture?.disconnect();
    this.micSource?.disconnect();
    this.audioContext?.close().catch(() => {});
    this.socket?.close();

    this.microphone = null;
    this.socket = null;
    this.audioContext = null;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttempts = 0;
    this.isTargetCoaching = false;
    this.coachingTarget = null;

    this.btnStart.textContent = 'Prüfung starten';
    this.btnStart.disabled = false;
    this.btnStart.classList.remove('active-exam');
    this.btnMute.disabled = true;
    this.btnInterrupt.disabled = true;
    if (this.btnEvaluate) this.btnEvaluate.disabled = false;
    this.setExamControlsDisabled(false);
    if (coachedTarget && this.coachingPreviousMode) {
      const previousMode = this.coachingPreviousMode;
      this.coachingPreviousMode = null;
      this.setMode(previousMode);
    }
    this.examStatusLabel.textContent = coachedTarget ? 'Korrekturtraining beendet' : 'Prüfung beendet';
    if (saveCoachedPractice) void this.saveCoachedPractice(coachedTarget, coachedTurns);
    const levelFill = document.getElementById('exam-mic-level-fill');
    if (levelFill) levelFill.style.width = '0%';
    this.app.voice.setState('idle');
    this.updatePracticeRoundCount();
    this.ifRenderTranscript();
    if (this.isHistoryOpen) void this.loadAndRenderHistory();
    // Exam practice holds feedback until the round is over; now its mistakes go to the Tafel.
    if (!coachedTarget) void this.requestTafelCorrections(this.currentSession);
  },

  /* Check the finished round's learner turns and put corrections and better sentences on the Tafel.
     Edited turns are included (the edit fixes speech recognition, the German is still
     the learner's); coached drill turns are not. Runs once per round. */
  async requestTafelCorrections(session) {
    if (!session?.id || session.tafelRequested || session.guided || session.legacy || session.warmup) return;
    const turns = (session.turns || [])
      .filter(turn => turn.role === 'user' && !turn.coached && turn.content?.trim())
      .slice(0, 80)
      .map(turn => ({ turn_index: turn.turn_index, content: turn.content.trim().slice(0, 4000) }));
    if (!turns.length) return;
    session.tafelRequested = true;
    try {
      const response = await fetch(`/api/mira/exam/sessions/${encodeURIComponent(session.id)}/tafel-corrections`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ teil: session.teil, turns, tafel_session_id: this.app.tafelSessionId || undefined })
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const { corrections = [] } = await response.json();
      session.tafelMarks = {};
      corrections.forEach(correction => {
        (session.tafelMarks[correction.turn_index] ||= []).push(correction.id);
        this.app.handleLearnerCorrection?.(correction, { notify: false });
      });
      this.writeLocalSessionCache();
      this.ifRenderTranscript();
      if (corrections.length) {
        this.app.showTafelToast?.(corrections, {
          title: `Runde beendet · ${tafelSummary(corrections)} an der Tafel`
        });
      }
    } catch (error) {
      session.tafelRequested = false;
      console.warn('[MiraB1Exam] Tafel corrections failed:', error);
    }
  },

  async saveCoachedPractice(target, learnerTurns) {
    try {
      const response = await fetch(`/api/mira/exam/learning-targets/${target.id}/coached-practice`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          teil: this.activeTeil,
          topic_title: `Korrekturtraining: ${target.category}`,
          learner_turns: learnerTurns
        })
      });
      if (!response.ok) throw new Error('Die Wiederholung konnte nicht gespeichert werden.');
      const updatedTarget = await response.json();
      if (this.currentReport?.learning_targets) {
        const targets = await fetch('/api/mira/exam/learning-targets');
        if (targets.ok) {
          this.renderScorecard({ ...this.currentReport, learning_targets: await targets.json() });
        }
      }
      this.examStatusLabel.textContent = `Korrekturtraining gespeichert · ${updatedTarget.coached_sessions} begleitete Sitzung(en); unabhängiger Transfer steht noch aus.`;
    } catch (error) {
      console.error('[MiraB1Exam] Coached practice save failed:', error);
      this.examStatusLabel.textContent = error.message;
    }
  },
};
