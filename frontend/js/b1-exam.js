/* B1/B2 telc-oriented speaking practice (the level follows the header switch) */
import { populateMicrophoneSelect } from './mic-helper.js';
import { installMethods } from './shared/methods.js';
import { sessionStore } from './exam/session-store.js';
import { examTasks } from './exam/tasks.js';
import { examCall } from './exam/call.js';
import { examRound } from './exam/round.js';
import { examCallEvents } from './exam/call-events.js';
import { examPlayback } from './exam/playback.js';
import { examTranscript } from './exam/transcript.js';
import { examReport } from './exam/report.js';
import { examHistory } from './exam/history.js';

export class MiraB1ExamController {
  constructor(app) {
    this.app = app;
    // 'B1' or 'B2': which exam the whole app trains for (header switch).
    this.level = app?.examLevel === 'B2' ? 'B2' : 'B1';
    this.activeTeil = 1;
    this.activeMode = 'partner'; // 'partner' | 'teacher'
    this.whoStarts = 'mira'; // 'mira' | 'user'
    this.topicsData = null;
    this.currentTopicId = null;
    this.isExamRunning = false;
    this.isMuted = false;
    this.timerRemaining = 120;
    this.timerTotal = 120;
    this.timerInterval = null;
    this.timerDrainTimeout = null;
    this.timerDrainPending = false;
    this.timerClosingInput = false;

    // Load recorded transcripts from localStorage if available
    try {
      const saved = localStorage.getItem('mira_b1_exam_transcripts');
      this.transcriptTurnsByTeil = saved ? JSON.parse(saved) : { 1: [], 2: [], 3: [] };
    } catch (_) {
      this.transcriptTurnsByTeil = { 1: [], 2: [], 3: [] };
    }
    try {
      const savedStarts = localStorage.getItem('mira_b1_exam_session_starts');
      this.sessionStartsByTeil = savedStarts ? JSON.parse(savedStarts) : {};
    } catch (_) {
      this.sessionStartsByTeil = {};
    }
    try {
      const savedSessions = localStorage.getItem('mira_b1_exam_sessions');
      this.practiceSessions = savedSessions ? JSON.parse(savedSessions) : [];
      if (!Array.isArray(this.practiceSessions)) this.practiceSessions = [];
    } catch (_) {
      this.practiceSessions = [];
    }
    this.migrateLegacyTranscriptsToSessions();
    let recoveredSession = false;
    this.practiceSessions.forEach(session => {
      if (session.status === 'running') {
        session.status = 'interrupted';
        session.endedAt = session.endedAt || new Date().toISOString();
        session.revision = (session.revision || 0) + 1;
        recoveredSession = true;
      }
    });
    if (recoveredSession) this.saveTranscriptsToStorage();
    this.currentSession = null;
    this.viewingSession = null;
    // Server copy of practice rounds (localStorage is only an offline cache).
    this.sessionSyncTimers = new Map();
    this.sessionSyncInFlight = new Map();
    this.serverHistoryAvailable = null;
    window.addEventListener?.('pagehide', () => this.flushSessionSyncs({ keepalive: true }));
    this.sessionTranscriptStartIndex = Number.isInteger(this.sessionStartsByTeil[1])
      ? this.sessionStartsByTeil[1]
      : (this.transcriptTurnsByTeil[1]?.length || 0);

    this.editingTurnIndex = null;
    this.isSpickzettelOpen = false;
    this.isHistoryOpen = false;
    this.historyFilterTeil = null;
    this.currentTurnId = 1;
    this.audioSources = new Set();
    this.nextAudioTime = 0;
    this.playbackGain = null;
    this.playbackCompressor = null;
    this.pcmCarry = null;
    this.awaitingOpening = false;
    this.turnFrames = 0;
    this.silenceFrames = 0;
    this.userSpeaking = false;
    this.noiseFloor = 0.003;
    this.preroll = [];
    this.generation = 0;
    this.connected = false;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 3;
    this.pingSequence = 0;
    this.lastPongSequence = 0;
    this.lastPongAt = 0;
    this.responseWatchdogTimer = null;
    this.forceNewTranscriptTurn = false;
    this.isTargetCoaching = false;
    this.coachingTarget = null;
    this.coachingPreviousMode = null;
    this.coachingTranscriptStartIndex = 0;
    this.coachedPracticeSaved = false;
  }

  get practiceRoundCount() {
    return this.practiceSessions.filter(session => !session.legacy && this.isListedRound(session)
      && this.sessionLevel(session) === this.level).length;
  }

  get activeTranscript() {
    if (!this.transcriptTurnsByTeil[this.activeTeil]) {
      this.transcriptTurnsByTeil[this.activeTeil] = [];
    }
    return this.transcriptTurnsByTeil[this.activeTeil];
  }

  get transcriptTurns() {
    return this.activeTranscript;
  }

  async init() {
    this.bindDomElements();
    this.bindEvents();
    await this.loadExamTopics();
    await this.syncPracticeSessionsWithServer();
    this.renderTeilSheet();
    this.updateTimerDisplay();
    this.updatePracticeRoundCount();
    this.ifRenderTranscript();
  }

  bindDomElements() {
    this.modePartnerBtn = document.getElementById('exam-mode-partner');
    this.modeTeacherBtn = document.getElementById('exam-mode-teacher');
    this.starterChips = document.querySelectorAll('.starter-chip');
    this.btnClearTranscript = document.getElementById('btn-clear-transcript');
    this.teilBtns = document.querySelectorAll('.teil-card-btn');
    this.timerClock = document.getElementById('exam-timer-clock');
    this.timerFill = document.getElementById('exam-timer-fill');
    this.btnStart = document.getElementById('btn-exam-start');
    this.btnMute = document.getElementById('btn-exam-mute');
    this.btnInterrupt = document.getElementById('btn-exam-interrupt');
    this.btnNextTeil = document.getElementById('btn-exam-next-teil');
    this.btnEvaluate = document.getElementById('btn-exam-evaluate');
    this.btnHistory = document.getElementById('btn-exam-history');
    this.taskSheetContainer = document.getElementById('exam-task-content');
    this.transcriptBox = document.getElementById('exam-transcript-box');
    this.scorecardContainer = document.getElementById('exam-scorecard-section');
    this.historyContainer = document.getElementById('exam-history-section');
    this.sessionCount = document.getElementById('exam-session-count');
    this.examStatusLabel = document.getElementById('exam-status-label');
    this.stageBanner = document.getElementById('exam-stage-banner');
    this.stageLabel = document.getElementById('exam-stage-label');
    this.stageClock = document.getElementById('exam-stage-clock');
    this.micSelect = document.getElementById('exam-mic-select');
    if (this.micSelect) {
      populateMicrophoneSelect(this.micSelect);
    }
  }

  bindEvents() {
    this.modePartnerBtn?.addEventListener('click', () => this.setMode('partner'));
    this.modeTeacherBtn?.addEventListener('click', () => this.setMode('teacher'));

    this.starterChips?.forEach(chip => {
      chip.addEventListener('click', () => {
        this.setStarter(chip.dataset.starter);
      });
    });

    this.btnClearTranscript?.addEventListener('click', () => this.clearCurrentTranscript());

    this.teilBtns?.forEach(btn => {
      btn.addEventListener('click', () => {
        const teil = parseInt(btn.dataset.teil, 10);
        if (teil) this.switchTeil(teil);
      });
    });

    this.btnStart?.addEventListener('click', () => {
      if (this.isExamRunning) this.finishPracticeSession();
      else this.startExam();
    });

    this.btnMute?.addEventListener('click', () => this.toggleMute());
    this.btnInterrupt?.addEventListener('click', () => this.interrupt());
    this.btnNextTeil?.addEventListener('click', () => this.nextTeil());
    this.btnEvaluate?.addEventListener('click', () => this.evaluateExam());
    this.btnHistory?.addEventListener('click', () => this.toggleHistory());
  }

  setStarter(starter) {
    if (this.isExamRunning) return;
    this.whoStarts = starter;
    this.starterChips?.forEach(chip => {
      chip.classList.toggle('active', chip.dataset.starter === starter);
      chip.setAttribute('aria-pressed', String(chip.dataset.starter === starter));
    });
  }

  setExamControlsDisabled(disabled) {
    [this.modePartnerBtn, this.modeTeacherBtn, ...this.starterChips].forEach(control => {
      if (control) control.disabled = disabled;
    });
    if (this.micSelect) this.micSelect.disabled = disabled;
    const topicSelect = document.getElementById('exam-topic-select');
    if (topicSelect) topicSelect.disabled = disabled;
  }

  clearCurrentTranscript() {
    if (this.viewingSession || !this.currentSession || this.currentSession.teil !== this.activeTeil) return;
    if (!this.currentSession.turns?.length) return;
    if (confirm('Möchtest du nur das aktuelle Gespräch leeren? Frühere Gesprächsrunden bleiben im Verlauf.')) {
      this.currentSession.turns = [];
      this.sessionTranscriptStartIndex = this.activeTranscript.length;
      this.sessionStartsByTeil[this.activeTeil] = this.sessionTranscriptStartIndex;
      this.editingTurnIndex = null;
      this.saveTranscriptsToStorage();
      this.ifRenderTranscript();
    }
  }
}

installMethods(MiraB1ExamController, sessionStore, examTasks, examCall, examRound, examCallEvents, examPlayback, examTranscript, examReport, examHistory);
