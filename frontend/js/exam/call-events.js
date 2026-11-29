/* Events from the practice call, including the B2 Teil 1 stages (1A talk, 1B questions, 1C Mira). */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';

// The heading of the instruction card while someone else is speaking.
const NOW_CARD = {
  examiner: { icon: 'examiner', title: 'Der Prüfer spricht – gleich bist du dran' },
  mira: { icon: 'chat', title: 'Mira spricht – hör gut zu' },
  announcement: { icon: 'bell', title: 'Ansage – gleich geht es weiter' },
};
const MY_TURN = { icon: 'mic', title: 'Jetzt bist du dran' };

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
        : this.fullExamRunning()
        ? 'Der Prüfer begrüßt euch gleich · Hör kurz zu'
        : this.whoStarts === 'mira' || this.scriptedRound()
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
    if (event.type === 'examiner') {
      this.handleExaminer(event);
      return;
    }
    if (event.type === 'exam_section') {
      this.handleSection(event);
      return;
    }
    if (event.type === 'exam_script') {
      this.handleExamScript(event);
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
      this.clearStallTimer();
      this.markRoomSpeaker('du');
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = 'Ich höre dir zu…';
      return;
    }
    if (event.turn_id != null && (event.turn_id !== this.currentTurnId || this.awaitingTurn)) return;
    if (event.type === 'user_speech_stop') {
      this.handleLearnerTurnStop(event);
    } else if (event.type === 'response_start') {
      this.clearStallTimer();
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
    const interrupted = this.cutOff;
    this.cutOff = false;
    if (event.reply_held) {
      // The learner's talk continues and Mira only listens, or the examiner has interrupted it.
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      if (event.text) this.appendTranscript('user', event.text);
      if (interrupted) return;
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = this.examTalk
        ? 'Sprich weiter · Mira hört zu. Fertig? Sag „Ich bin fertig“.'
        : 'Sprich weiter · Mira hört zu';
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
    this.examScript = [];
    this.examStep = 0;
    this.examScriptDone = false;
    this.examHint = '';
    this.examTalk = null;
    this.speaker = '';
    this.announcing = false;
    this.cutOff = false;
    this.hideAnnouncement();
    this.renderScriptPanel();
    clearInterval(this.stageClockTimer);
    clearTimeout(this.stageDoneTimer);
    if (this.stageBanner) this.stageBanner.hidden = true;
  },

  // The telc course of a partner round: the server sends the steps and the current one.
  handleExamScript(event) {
    this.examScript = Array.isArray(event.steps) ? event.steps : [];
    this.examStep = Number(event.index) || 0;
    this.examScriptDone = Boolean(event.finished);
    this.examHint = typeof event.hint === 'string' ? event.hint : '';
    this.examTalk = !this.examScriptDone && event.talk ? event.talk : null;
    this.handleFullProgress(event);
    this.renderScriptPanel();
    this.updateTimerDisplay();
  },

  renderScriptPanel() {
    const panel = this.scriptPanel;
    if (!panel) return;
    const steps = this.examScript || [];
    panel.hidden = !steps.length;
    if (!steps.length) { panel.innerHTML = ''; return; }
    const items = steps.map((label, i) => {
      const state = this.examScriptDone || i < this.examStep ? 'done' : i === this.examStep ? 'current' : 'todo';
      return `<li class="exam-script-step" data-state="${state}"${state === 'current' ? ' aria-current="step"' : ''}>${escapeHTML(label)}</li>`;
    }).join('');
    const done = this.examScriptDone ? steps.length : this.examStep;
    panel.innerHTML = `${this.renderStepNow()}<h4>Ablauf wie in der Prüfung <span>${done} von ${steps.length} geschafft</span></h4><ol>${items}</ol>`;
    panel.querySelector?.('[data-step-done]')?.addEventListener('click', () => this.finishTalk());
  },

  // What the learner does now; during a talk also how much they have said and the button that ends it.
  renderStepNow() {
    if (this.examScriptDone || !this.examHint) return '';
    const talk = this.speaker ? null : this.examTalk; // nothing to finish while someone else speaks
    const progress = talk ? `
      <div class="exam-now-talk">
        <progress max="${Number(talk.target)}" value="${Math.min(Number(talk.words), Number(talk.target))}" aria-label="Wie viel du schon gesagt hast"></progress>
        <span>${Number(talk.words)} von ca. ${Number(talk.target)} Wörtern</span>
        <button type="button" class="exam-now-done" data-step-done>✓ Ich bin fertig</button>
      </div>` : '';
    const card = NOW_CARD[this.speaker] || MY_TURN;
    return `<div class="exam-now" data-speaker="${this.speaker || 'du'}" role="status" aria-live="polite">
      <span class="exam-now-icon">${icon(card.icon)}</span>
      <div class="exam-now-body"><strong>${card.title}</strong><p>${escapeHTML(this.examHint)}</p>${progress}</div></div>`;
  },

  finishTalk() {
    if (!this.connected || this.socket?.readyState !== WebSocket.OPEN) return;
    try { this.socket.send(JSON.stringify({ type: 'step_done' })); } catch (_) { /* the call reconnects */ }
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
      this.examStatusLabel.textContent = this.fullExamRunning()
        ? 'Die Prüfung ist beendet · Deine Bewertung folgt gleich'
        : 'Teil 1 ist beendet · Deine Auswertung folgt gleich';
      // If the closing words never arrive, still end the round.
      clearTimeout(this.stageDoneTimer);
      this.stageDoneTimer = setTimeout(() => {
        if (this.isExamRunning && this.examStage === 'done') this.finishPracticeSession();
      }, 25000);
    }
  },
};
