/* The full telc B2 oral exam: preparation with notes, the exam room (examiner, Mira as candidate B,
   the three Teile in one call) and the rating. The server runs the course (services/exam/room_gate.py);
   this file follows it, full-exam-view.js shows it. */
import { escapeHTML } from '../shared/html.js';
import { oralResultHTML } from './oral-result.js';

export const PREP_SECONDS = 20 * 60;
export const STALL_MS = 20000; // nobody has spoken for this long: the examiner helps

export const clock = seconds => `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;

const newExamId = () => `oral-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

export const examFull = {
  fullExamRunning() {
    return this.full?.phase === 'exam';
  },

  fullTasks(teil) {
    return this.teilItems(this.topicsData?.[String(teil)]);
  },

  fullTask(teil) {
    return this.fullTasks(teil).find(item => item.id === this.full.topics[teil]) || this.fullTasks(teil)[0];
  },

  // Preparation: the task sheets are handed out (Teil 2 and 3 are drawn), 20 minutes, notes.
  startFullPreparation(random = Math.random) {
    if (this.isExamRunning || !this.hasFullExam()) return;
    if (![1, 2, 3].every(teil => this.fullTasks(teil).length)) return;
    this.setView('practice');
    if (this.activeMode !== 'partner') this.setMode('partner');
    const draw = teil => this.fullTasks(teil)[Math.floor(random() * this.fullTasks(teil).length)].id;
    this.full = {
      phase: 'prep', part: 0, notes: '', sessions: {}, endsAt: Date.now() + PREP_SECONDS * 1000,
      topics: { 1: this.fullTasks(1)[0].id, 2: draw(2), 3: draw(3) },
    };
    if (this.scorecardContainer) this.scorecardContainer.style.display = 'none';
    this.renderHero();
    this.renderFullExam();
    this.fullPanel?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
    clearInterval(this.fullPrepTimer);
    this.fullPrepTimer = setInterval(() => this.tickPreparation(), 1000);
  },

  tickPreparation() {
    const element = document.getElementById('exam-full-prep-clock');
    const left = Math.max(0, Math.round((this.full?.endsAt - Date.now()) / 1000)) || 0;
    if (element) {
      element.textContent = clock(left);
      element.parentElement?.style?.setProperty('--left', String(left / PREP_SECONDS));
      element.parentElement?.classList?.toggle('over', !left);
    }
    if (!left) clearInterval(this.fullPrepTimer);
  },

  async enterExamRoom() {
    if (this.full?.phase !== 'prep') return;
    clearInterval(this.fullPrepTimer);
    this.full.phase = 'exam';
    this.activeTeil = 1;
    this.currentTopicId = this.full.topics[1];
    this.renderFullExam();
    await this.startExam();
  },

  // Called when the call starts (also again after a failed attempt): a fresh course and record.
  resetFullCourse() {
    if (!this.fullExamRunning()) return;
    Object.assign(this.full, { id: newExamId(), part: 0, sessions: {}, segmentEndsAt: 0 });
    this.startOralRecord();
    this.activeTeil = 1;
    this.currentTopicId = this.full.topics[1];
  },

  fullTopicTitles() {
    return [1, 2, 3].map(teil => this.fullTask(teil).title);
  },

  // The server says which part runs and how long its current stretch has left.
  handleFullProgress(event) {
    if (!this.fullExamRunning()) return;
    this.full.segmentEndsAt = Date.now() + Number(event.segment_seconds_left || 0) * 1000;
    const part = Number(event.part) || 0;
    if (part > this.full.part) this.beginFullPart(part);
    clearInterval(this.fullClockTimer);
    this.fullClockTimer = setInterval(() => this.updateTimerDisplay(), 1000);
  },

  // Each Teil is saved as its own practice round; the warm-up belongs to the exam's record.
  beginFullPart(part) {
    if (this.currentSession && !this.currentSession.warmup) {
      this.currentSession.status = 'ended';
      this.currentSession.endedAt = new Date().toISOString();
      this.saveTranscriptsToStorage();
    }
    this.full.part = part;
    this.activeTeil = part;
    this.currentTopicId = this.full.topics[part];
    this.full.sessions[part] = this.createPracticeSession();
    this.renderFullExam();
    this.ifRenderTranscript();
  },

  fullSecondsLeft() {
    return Math.max(0, Math.round(((this.full?.segmentEndsAt || Date.now()) - Date.now()) / 1000));
  },

  handleExaminer(event) {
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    this.clearStallTimer();
    this.appendTranscript('teacher', event.text, 'examiner');
    this.cutOff = Boolean(event.cut); // the examiner interrupts: the microphone closes until the sentence is in
    this.outputDone = !event.more;
    this.app.voice.setState('speaking');
    this.examStatusLabel.textContent = 'Der Prüfer spricht…';
    if (event.more) this.armResponseWatchdog(45000, 'Mira antwortet nicht. Die Sprachverbindung wird wiederhergestellt.');
    if (event.data) this.playPCM(event.data, { speaker: 'examiner' });
    else this.finishPlayback();
  },

  armStallTimer() {
    this.clearStallTimer();
    if (!this.fullExamRunning() || !this.isExamRunning || this.isMuted) return;
    this.stallTimer = setTimeout(() => {
      if (this.connected && this.socket?.readyState === WebSocket.OPEN) {
        this.socket.send(JSON.stringify({ type: 'stall' }));
      }
    }, STALL_MS);
  },

  clearStallTimer() {
    clearTimeout(this.stallTimer);
    this.stallTimer = null;
  },

  // The call is over (closing words, "Prüfung beenden"): rate the three parts.
  async finishFullExam() {
    this.stopExam();
    this.endOralRecord();
    const sessions = Object.values(this.full.sessions);
    sessions.forEach(session => void this.requestTafelCorrections(session));
    this.full.phase = 'result';
    this.renderFullExam();
    await this.rateFullExam();
  },

  fullResultRequest() {
    return {
      exam_id: this.full.id,
      parts: Object.entries(this.full.sessions).map(([teil, session]) => ({
        teil: Number(teil),
        topic_title: String(session.topicTitle || '').slice(0, 500),
        turns: (session.turns || []).slice(0, 200).map(turn => ({
          role: turn.role === 'user' ? 'user' : 'teacher',
          content: String(turn.content || '').slice(0, 4000),
          speaker: turn.speaker === 'examiner' ? 'examiner' : null,
        })),
      })),
    };
  },

  async rateFullExam() {
    const exam = this.full;
    const body = this.fullResultRequest();
    if (!body.parts.some(part => part.turns.some(turn => turn.role === 'user' && turn.content.trim()))) {
      this.showFullError('In den drei Teilen gibt es noch keine Äußerungen von dir.', false);
      return;
    }
    this.showEvaluationLoader('Die Prüfenden bewerten deine Prüfung …', 'Alle drei Teile werden einzeln bewertet. Das dauert etwa eine Minute.');
    try {
      const res = await fetch('/api/mira/exam/oral-result', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'Bewertung fehlgeschlagen.');
      const result = await res.json();
      if (this.full === exam) this.renderFullResult(result);
      await this.loadOralExams();
      this.renderHero();
      // The learner went to the history while the rating ran: show it there.
      if (this.isHistoryOpen) await this.loadAndRenderHistory(this.historyFilter, this.historyOpen);
    } catch (error) {
      if (this.full === exam) this.showFullError(error.message, true);
      else console.warn('[MiraB1Exam] Rating the exam failed:', error);
    }
  },

  showFullError(message, canRetry) {
    if (!this.scorecardContainer) return;
    this.scorecardContainer.style.display = 'block';
    this.scorecardContainer.innerHTML = `
      <div class="exam-eval-status is-error" role="alert">
        <div><strong>Keine Bewertung.</strong><p>${escapeHTML(message)}</p></div>
        ${canRetry ? '<button class="btn-exam-action btn-exam-secondary" type="button" data-retry-rating>Erneut bewerten</button>' : ''}
      </div>`;
    this.scorecardContainer.querySelector?.('[data-retry-rating]')?.addEventListener('click', () => this.rateFullExam());
  },

  renderFullResult(result) {
    if (!this.scorecardContainer) return;
    this.scorecardContainer.style.display = 'block';
    this.scorecardContainer.innerHTML = oralResultHTML(result);
    this.scorecardContainer.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  },

  leaveFullExam({ ask = false } = {}) {
    if (!this.full) return;
    if (ask && this.isExamRunning && !confirm('Prüfung abbrechen? Es gibt dann keine Bewertung.')) return;
    clearInterval(this.fullPrepTimer);
    this.endOralRecord();
    this.full = null;
    if (this.isExamRunning) this.stopExam();
    if (this.scorecardContainer) this.scorecardContainer.style.display = 'none';
    this.renderFullExam();
    this.resetExamStage();
    this.switchTeil(1);
    this.renderHero();
    this.examStatusLabel.textContent = 'Bereit für die Prüfung';
  },
};
