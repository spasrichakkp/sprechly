/* B1 Telc & Eurasia Institute Exam Simulation Controller */
import { getMicrophoneStream, populateMicrophoneSelect } from './mic-helper.js';

function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

export class MiraB1ExamController {
  constructor(app) {
    this.app = app;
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

  saveTranscriptsToStorage() {
    if (this.currentSession) this.currentSession.revision = (this.currentSession.revision || 0) + 1;
    this.writeLocalSessionCache();
    if (this.currentSession) this.queueSessionSync(this.currentSession);
  }

  isSessionSynced(session) {
    return Boolean(session.syncedRevision) && session.syncedRevision >= (session.revision || 0);
  }

  /* Offline cache only. Older rounds already on the server keep their summary
     but not their turns, so the browser quota can never silently stop saving. */
  writeLocalSessionCache({ minimal = false } = {}) {
    const recent = new Set(this.practiceSessions.slice()
      .sort((a, b) => String(b.startedAt || '').localeCompare(String(a.startedAt || '')))
      .slice(0, minimal ? 0 : 20)
      .map(session => session.id));
    const cached = this.practiceSessions.map(session => {
      const { report, ...rest } = session;
      const keepTurns = session === this.currentSession || !this.isSessionSynced(session) || recent.has(session.id);
      return keepTurns ? rest : { ...rest, turns: null, turnCount: this.sessionTurnCount(session) };
    });
    try {
      localStorage.setItem('mira_b1_exam_transcripts', JSON.stringify(this.transcriptTurnsByTeil));
      localStorage.setItem('mira_b1_exam_session_starts', JSON.stringify(this.sessionStartsByTeil));
      localStorage.setItem('mira_b1_exam_sessions', JSON.stringify(cached));
    } catch (error) {
      if (!minimal && error?.name === 'QuotaExceededError') this.writeLocalSessionCache({ minimal: true });
    }
  }

  sessionTurnCount(session) {
    return Array.isArray(session.turns) ? session.turns.length : (session.turnCount || 0);
  }

  serializeSessionForServer(session) {
    const turns = Array.isArray(session.turns) ? session.turns : [];
    return {
      teil: session.teil,
      mode: session.mode === 'teacher' ? 'teacher' : 'partner',
      guided: Boolean(session.guided),
      legacy: Boolean(session.legacy),
      topic_id: session.topicId || null,
      topic_title: String(session.topicTitle || '').slice(0, 255),
      status: session.legacy ? 'archived' : (session.status || 'running'),
      report_id: session.reportId || null,
      revision: session.revision || 1,
      started_at: session.startedAt || null,
      ended_at: session.endedAt || null,
      turns: turns.slice(0, 600).map((turn, index) => ({
        role: turn.role === 'user' ? 'user' : 'teacher',
        content: String(turn.content || '').slice(0, 4000),
        timestamp: turn.timestamp || null,
        timeFormatted: turn.timeFormatted || null,
        turn_index: Number(turn.turn_index) || index + 1,
        edited: Boolean(turn.edited),
        coached: Boolean(turn.coached)
      }))
    };
  }

  queueSessionSync(session, delayMs = null) {
    if (!session?.id || !Array.isArray(session.turns)) return;
    const delay = delayMs ?? (session.status === 'running' ? 800 : 0);
    clearTimeout(this.sessionSyncTimers.get(session.id));
    this.sessionSyncTimers.set(session.id, setTimeout(() => {
      this.sessionSyncTimers.delete(session.id);
      void this.syncSession(session);
    }, delay));
  }

  async syncSession(session, { keepalive = false, attempt = 0 } = {}) {
    if (!session?.id || !Array.isArray(session.turns) || this.isSessionSynced(session)) return true;
    if (this.sessionSyncInFlight.has(session.id)) {
      this.sessionSyncInFlight.set(session.id, 'again');
      return false;
    }
    this.sessionSyncInFlight.set(session.id, 'sending');
    const revision = session.revision || 1;
    session.revision = revision;
    let ok = false;
    try {
      const response = await fetch(`/api/mira/exam/sessions/${encodeURIComponent(session.id)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.serializeSessionForServer(session)),
        keepalive
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const saved = await response.json();
      session.syncedRevision = Math.max(revision, Number(saved.revision) || 0);
      if (saved.round_number) session.roundNumber = saved.round_number;
      session.syncError = false;
      this.serverHistoryAvailable = true;
      ok = true;
    } catch (error) {
      session.syncError = true;
      if (!keepalive && attempt < 5) {
        clearTimeout(this.sessionSyncTimers.get(session.id));
        this.sessionSyncTimers.set(session.id, setTimeout(() => {
          this.sessionSyncTimers.delete(session.id);
          void this.syncSession(session, { attempt: attempt + 1 });
        }, Math.min(30000, 2000 * 2 ** attempt)));
      }
    } finally {
      const again = this.sessionSyncInFlight.get(session.id) === 'again';
      this.sessionSyncInFlight.delete(session.id);
      if (again) void this.syncSession(session);
    }
    if (ok) {
      this.writeLocalSessionCache();
      this.updatePracticeRoundCount();
    }
    return ok;
  }

  flushSessionSyncs({ keepalive = false } = {}) {
    this.practiceSessions.forEach(session => {
      if (this.isSessionSynced(session) || !Array.isArray(session.turns)) return;
      clearTimeout(this.sessionSyncTimers.get(session.id));
      this.sessionSyncTimers.delete(session.id);
      void this.syncSession(session, { keepalive });
    });
  }

  normalizeServerSession(summary) {
    return {
      id: summary.id,
      roundNumber: summary.round_number,
      teil: summary.teil,
      mode: summary.mode,
      guided: Boolean(summary.guided),
      legacy: Boolean(summary.legacy),
      topicId: summary.topic_id || null,
      topicTitle: summary.topic_title || '',
      startedAt: summary.started_at ? `${String(summary.started_at).replace(/Z$/, '')}Z` : null,
      endedAt: summary.ended_at ? `${String(summary.ended_at).replace(/Z$/, '')}Z` : null,
      status: summary.legacy ? 'archived' : summary.status,
      reportId: summary.report_id || null,
      revision: summary.revision,
      syncedRevision: summary.revision,
      turnCount: summary.turn_count || 0,
      turns: null
    };
  }

  /* Merge the server history with this browser's rounds. Rounds that only exist
     here (older versions kept them in localStorage) are uploaded once, oldest first. */
  async syncPracticeSessionsWithServer() {
    let remote;
    try {
      const response = await fetch('/api/mira/exam/sessions');
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      remote = await response.json();
      if (!Array.isArray(remote)) throw new Error('Unexpected history response');
    } catch (error) {
      this.serverHistoryAvailable = false;
      return;
    }
    this.serverHistoryAvailable = true;
    const local = new Map(this.practiceSessions.map(session => [session.id, session]));
    for (const summary of remote) {
      const known = local.get(summary.id);
      if (!known) {
        this.practiceSessions.push(this.normalizeServerSession(summary));
      } else if ((summary.revision || 0) >= (known.revision || 0)) {
        Object.assign(known, this.normalizeServerSession(summary), {
          turns: (summary.revision || 0) === (known.revision || 0) && Array.isArray(known.turns) ? known.turns : null
        });
      } else {
        known.roundNumber = summary.round_number || known.roundNumber;
      }
    }
    const remoteIds = new Set(remote.map(summary => summary.id));
    const pending = this.practiceSessions
      .filter(session => !remoteIds.has(session.id) || !this.isSessionSynced(session))
      .filter(session => Array.isArray(session.turns))
      .sort((a, b) => String(a.startedAt || '').localeCompare(String(b.startedAt || '')));
    for (const session of pending) {
      session.revision = Math.max(1, session.revision || 0);
      await this.syncSession(session);
    }
    this.writeLocalSessionCache();
    this.updatePracticeRoundCount();
  }

  async loadPracticeSessionTurns(session) {
    const response = await fetch(`/api/mira/exam/sessions/${encodeURIComponent(session.id)}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const detail = await response.json();
    session.turns = (detail.turns || []).map(turn => ({ ...turn }));
    session.turnCount = session.turns.length;
    return session;
  }

  migrateLegacyTranscriptsToSessions() {
    if (this.practiceSessions.length) return;
    [1, 2, 3].forEach(teil => {
      const turns = this.transcriptTurnsByTeil[teil];
      if (!Array.isArray(turns) || !turns.length) return;
      this.practiceSessions.push({
        id: `legacy-teil-${teil}`,
        teil,
        mode: 'partner',
        topicTitle: `Gesammelter älterer Verlauf · Teil ${teil}`,
        startedAt: turns[0]?.timestamp || null,
        endedAt: turns[turns.length - 1]?.timestamp || null,
        status: 'archived',
        legacy: true,
        turns: turns.map(turn => ({ ...turn }))
      });
    });
    if (this.practiceSessions.length) this.saveTranscriptsToStorage();
  }

  get practiceRoundCount() {
    return this.practiceSessions.filter(session => !session.legacy).length;
  }

  updatePracticeRoundCount() {
    const count = document.getElementById('exam-session-count');
    if (count) count.textContent = `${this.practiceRoundCount} ${this.practiceRoundCount === 1 ? 'Gesprächsrunde' : 'Gesprächsrunden'}`;
  }

  createPracticeSession() {
    const session = {
      id: `b1-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      roundNumber: this.practiceRoundCount + 1,
      teil: this.activeTeil,
      mode: this.activeMode,
      guided: this.isTargetCoaching,
      topicId: this.currentTopicId,
      topicTitle: this.isTargetCoaching ? 'Gezieltes Korrekturtraining' : this.getCurrentTopicTitle(),
      startedAt: new Date().toISOString(),
      endedAt: null,
      status: 'running',
      legacy: false,
      revision: 0,
      turns: []
    };
    this.practiceSessions.push(session);
    this.currentSession = session;
    this.viewingSession = null;
    // Earlier rounds are kept in their own session; the working transcript starts empty.
    this.transcriptTurnsByTeil[this.activeTeil] = [];
    this.sessionTranscriptStartIndex = 0;
    this.sessionStartsByTeil[this.activeTeil] = this.sessionTranscriptStartIndex;
    this.forceNewTranscriptTurn = true;
    this.saveTranscriptsToStorage();
    this.updatePracticeRoundCount();
    return session;
  }

  getVisibleTranscript() {
    if (this.viewingSession) return this.viewingSession.turns || [];
    if (this.currentSession?.teil === this.activeTeil) return this.currentSession.turns || [];
    return [];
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

  async loadExamTopics() {
    try {
      const res = await fetch('/api/mira/exam/topics');
      if (res.ok) {
        this.topicsData = await res.json();
      }
    } catch (err) {
      console.warn('[MiraB1Exam] Could not load exam topics:', err);
    }
  }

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
  }

  switchTeil(teilNumber) {
    if (this.isExamRunning) {
      if (!confirm('Teil-Wechsel beendet die laufende Zeit. Fortfahren?')) return;
      this.stopExam();
    }
    this.activeTeil = teilNumber;
    this.currentSession = null;
    this.viewingSession = null;
    this.sessionTranscriptStartIndex = this.activeTranscript.length;
    this.editingTurnIndex = null;
    this.teilBtns.forEach(b => b.classList.toggle('active', parseInt(b.dataset.teil, 10) === teilNumber));

    // Set duration
    const tData = this.topicsData?.[String(teilNumber)] || this.topicsData?.[teilNumber];
    this.timerTotal = tData ? tData.duration_seconds : (teilNumber === 1 ? 120 : (teilNumber === 2 ? 300 : 360));
    this.timerRemaining = this.timerTotal;

    this.renderTeilSheet();
    this.updateTimerDisplay();
    this.ifRenderTranscript();
  }

  nextTeil() {
    const next = this.activeTeil < 3 ? this.activeTeil + 1 : 1;
    this.switchTeil(next);
  }

  getCurrentTopicTitle() {
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    if (this.activeTeil === 1) return 'Kontaktaufnahme & Sich kennenlernen';
    if (this.activeTeil === 2) {
      const topic = tData?.topics?.find(t => t.id === this.currentTopicId) || tData?.topics?.[0];
      return topic?.title || 'Wohnen in der Großstadt oder auf dem Land?';
    }
    if (this.activeTeil === 3) {
      const task = tData?.tasks?.find(t => t.id === this.currentTopicId) || tData?.tasks?.[0];
      return task?.title || 'Abschiedsfeier für einen Kollegen organisieren';
    }
    return 'B1 Prüfungssituation';
  }

  renderTeilSheet() {
    if (!this.taskSheetContainer) return;
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    const modeLabel = this.activeMode === 'partner' ? '👥 Prüfungspartnerin' : '👩‍🏫 Prüfungstraining';

    let html = `
      <div class="task-sheet-header">
        <div>
          <span class="task-badge">Telc Deutsch B1 · Teil ${this.activeTeil}</span>
          <h3 style="font-size:1.15rem; margin-top:0.35rem; color:#f8fafc;">
            ${tData?.title || `Teil ${this.activeTeil}`}
          </h3>
          <p style="font-size:0.8rem; color:#94a3b8;">${tData?.format || ''}</p>
        </div>
        <div style="font-size:0.8rem; color:#38bdf8; font-weight:600;">
          Modus: ${modeLabel}
        </div>
      </div>
      <div class="exam-mode-guidance">
        ${this.activeMode === 'partner'
          ? 'Übe wie in der Prüfung: antworte in ganzen Sätzen und stelle auch selbst Rückfragen. Mira bleibt in der Rolle deiner Partnerin.'
          : 'Mira übt mit dir, stellt eine unerwartete B1-Rückfrage und gibt immer nur einen Impuls. Wenn die Zeit endet, stoppt sie das Gespräch und hilft dir danach, Sätze, Wortschatz und Verben gezielt zu verbessern.'}
      </div>
    `;

    if (this.activeTeil === 1) {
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
    } else if (this.activeTeil === 2) {
      const topics = tData?.topics || [];
      if (!this.currentTopicId || !topics.some(t => t.id === this.currentTopicId)) {
        this.currentTopicId = topics[0]?.id;
      }
      const activeTopic = topics.find(t => t.id === this.currentTopicId) || topics[0];

      html += `
        <div style="margin-bottom:1rem; display:flex; align-items:center; gap:0.75rem; flex-wrap:wrap;">
          <label style="font-size:0.85rem; color:#cbd5e1; font-weight:600;">Prüfungsthema auswählen:</label>
          <select id="exam-topic-select" class="task-topic-select" ${this.isExamRunning ? 'disabled' : ''}>
            ${topics.map(t => `<option value="${t.id}" ${t.id === activeTopic?.id ? 'selected' : ''}>${t.title}</option>`).join('')}
          </select>
        </div>
        <div class="task-prompts-grid">
          ${activeTopic?.subpoints?.map(sp => `
            <div class="prompt-item">
              <div class="prompt-item-label"><span>💬</span> Diskussionspunkt</div>
              <div class="prompt-item-detail">${sp}</div>
            </div>
          `).join('') || ''}
        </div>
      `;
    } else if (this.activeTeil === 3) {
      const tasks = tData?.tasks || [];
      if (!this.currentTopicId || !tasks.some(t => t.id === this.currentTopicId)) {
        this.currentTopicId = tasks[0]?.id;
      }
      const activeTask = tasks.find(t => t.id === this.currentTopicId) || tasks[0];

      html += `
        <div style="margin-bottom:1rem; display:flex; align-items:center; gap:0.75rem; flex-wrap:wrap;">
          <label style="font-size:0.85rem; color:#cbd5e1; font-weight:600;">Planungsaufgabe auswählen:</label>
          <select id="exam-topic-select" class="task-topic-select" ${this.isExamRunning ? 'disabled' : ''}>
            ${tasks.map(t => `<option value="${t.id}" ${t.id === activeTask?.id ? 'selected' : ''}>${t.title}</option>`).join('')}
          </select>
        </div>
        <div class="task-prompts-grid">
          ${activeTask?.subpoints?.map(sp => `
            <div class="prompt-item">
              <div class="prompt-item-label"><span>📋</span> Planungspunkt</div>
              <div class="prompt-item-detail">${sp}</div>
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
            <span>💡 B1 Redemittel-Spickzettel (${redemittelCats.length} Kategorien)</span>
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

    const topicSelect = document.getElementById('exam-topic-select');
    topicSelect?.addEventListener('change', (e) => {
      this.currentTopicId = e.target.value;
      this.renderTeilSheet();
    });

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
  }

  updateTimerDisplay() {
    if (!this.timerClock) return;
    const mins = Math.floor(this.timerRemaining / 60);
    const secs = this.timerRemaining % 60;
    this.timerClock.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;

    const pct = Math.max(0, (this.timerRemaining / this.timerTotal) * 100);
    if (this.timerFill) this.timerFill.style.width = `${pct}%`;

    this.timerClock.classList.toggle('warning', this.timerRemaining <= 30 && this.timerRemaining > 0);
    this.timerClock.classList.toggle('expired', this.timerRemaining === 0);
  }

  async startExam({ guidedTarget = null } = {}) {
    if (this.isExamRunning) return;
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
    this.createPracticeSession();
    this.coachingTranscriptStartIndex = this.sessionTranscriptStartIndex;
    this.awaitingOpening = this.whoStarts === 'mira';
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
  }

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
        pace: 'patient',
        who_starts: this.isTargetCoaching ? 'mira' : this.hasConnected ? 'user' : (this.whoStarts || 'mira'),
        resume_session: this.hasConnected,
        initial_turn_id: this.currentTurnId,
      };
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
  }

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
  }

  handlePipecatSocketFailure(generation, socket, message) {
    if (generation !== this.generation || (socket && socket !== this.socket) || !this.isExamRunning) return;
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
      if (this.timerInterval) {
        clearInterval(this.timerInterval);
        this.timerInterval = null;
      }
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
  }

  fail(message) {
    this.stopExam();
    this.examStatusLabel.textContent = message;
  }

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
  }

  stopExamIfRunning() {
    if (this.isExamRunning) this.stopExam();
  }

  startTimer() {
    clearInterval(this.timerInterval);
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
  }

  finishPracticeSession() {
    if (!this.isExamRunning) return;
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
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Prüfung beendet · Noch keine Schülersätze im Transkript.';
    }
  }

  handleTimeExpired() {
    if (this.timerExpired) return;
    this.timerExpired = true;
    clearInterval(this.timerInterval);
    this.timerClosingInput = true;
    this.timerDrainPending = true;
    this.examStatusLabel.textContent = 'Zeit abgelaufen · Mira sichert deinen letzten Satz …';
    this.timerDrainTimeout = setTimeout(() => this.finishTimedTraining(), 1400);
  }

  finishTimedTraining() {
    this.timerDrainPending = false;
    this.timerDrainTimeout = null;
    this.stopExam();
    this.examStatusLabel.textContent = 'Zeit abgelaufen · Mira wertet dein Deutsch jetzt aus.';
    void this.evaluateExam({ automatic: true });
  }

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
    clearInterval(this.timerInterval);
    this.clearAudioPlayback();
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
    if (this.isHistoryOpen) void this.loadAndRenderHistory(this.historyFilterTeil);
  }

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
  }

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
      (this.isMuted || this.timerClosingInput || this.awaitingOpening)
        ? new ArrayBuffer(pcm.byteLength)
        : pcm
    );
  }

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
  }

  finishPlayback() {
    if (this.outputDone && !this.audioSources.size) {
      const openingFinished = this.awaitingOpening;
      this.awaitingOpening = false;
      if (openingFinished && this.isExamRunning && !this.isTargetCoaching && !this.timerInterval) this.startTimer();
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = this.isTargetCoaching
        ? 'Du bist dran · Sprich einen ganzen Satz'
        : this.isMuted ? 'Mikrofon stummgeschaltet' : 'Du bist dran';
    }
  }

  playPCM(base64) {
    if (!this.audioContext) return;
    if (this.audioContext.state === 'suspended') {
      this.audioContext.resume().catch(error => console.warn('[MiraB1Exam] AudioContext resume failed:', error));
    }
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    const joined = new Uint8Array(bytes.length + (this.pcmCarry == null ? 0 : 1));
    if (this.pcmCarry != null) joined[0] = this.pcmCarry;
    joined.set(bytes, this.pcmCarry == null ? 0 : 1);
    this.pcmCarry = joined.length % 2 ? joined[joined.length - 1] : null;
    const count = Math.floor(joined.length / 2);
    if (!count) return;

    const buffer = this.audioContext.createBuffer(1, count, 24000);
    const samples = buffer.getChannelData(0);
    const view = new DataView(joined.buffer);
    for (let i = 0; i < count; i++) samples[i] = view.getInt16(i * 2, true) / 32768;

    const source = this.audioContext.createBufferSource();
    source.buffer = buffer;
    source.connect(this.ensurePlaybackBus() || this.audioContext.destination);

    const now = this.audioContext.currentTime;
    const startBuffer = 0.15;
    const safetyLead = 0.015;
    // Buffer the first chunk against network jitter, then resume promptly if
    // the queue underruns instead of adding another full buffer of silence.
    const at = this.nextAudioTime > now + safetyLead
      ? this.nextAudioTime
      : now + (this.nextAudioTime ? safetyLead : startBuffer);
    this.nextAudioTime = at + buffer.duration;
    this.audioSources.add(source);
    source.onended = () => {
      this.audioSources.delete(source);
      source.disconnect();
      this.finishPlayback();
    };
    source.start(at);
  }

  ensurePlaybackBus() {
    if (!this.audioContext?.createGain) return null;
    if (this.playbackGain) return this.playbackGain;

    const gain = this.audioContext.createGain();
    // Keep final output gain identical to the Wiederholen playback path.
    gain.gain.value = 1.35;
    gain.connect(this.audioContext.destination);
    this.playbackGain = gain;
    this.playbackCompressor = null;
    return gain;
  }

  disconnectPlaybackBus() {
    for (const node of [this.playbackGain, this.playbackCompressor]) {
      try { node?.disconnect(); } catch (_) {}
    }
    this.playbackGain = null;
    this.playbackCompressor = null;
  }

  clearAudioPlayback() {
    this.outputDone = false;
    for (const s of this.audioSources) {
      s.onended = null;
      try { s.stop(); s.disconnect(); } catch (_) {}
    }
    this.audioSources.clear();
    this.nextAudioTime = 0;
    this.pcmCarry = null;
  }

  interrupt() {
    this.clearAudioPlayback();
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type: 'cancel', turn_id: this.currentTurnId }));
    }
    this.awaitingTurn = true;
    this.app.voice.setState('listening');
    this.examStatusLabel.textContent = 'Mira unterbrochen';
  }

  toggleMute() {
    this.isMuted = !this.isMuted;
    if (this.isMuted) this.interrupt();
    this.microphone?.getAudioTracks().forEach(t => { t.enabled = !this.isMuted; });
    this.btnMute.textContent = this.isMuted ? 'Mikrofon an' : 'Stummschalten';
    this.examStatusLabel.textContent = this.isMuted ? 'Mikrofon stummgeschaltet' : 'Mikrofon aktiv';
  }

  appendTranscript(role, delta) {
    const list = this.activeTranscript;
    const now = new Date();
    if (this.forceNewTranscriptTurn || !list.length || list[list.length - 1].role !== role) {
      list.push({
        role,
        content: delta,
        timestamp: now.toISOString(),
        timeFormatted: now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
        turn_index: list.length + 1,
        edited: false,
        coached: this.isTargetCoaching
      });
      this.forceNewTranscriptTurn = false;
    } else {
      list[list.length - 1].content += delta;
    }
    if (this.currentSession?.teil === this.activeTeil && !this.viewingSession) {
      this.currentSession.turns = list.slice(this.sessionTranscriptStartIndex);
      this.currentSession.turns.forEach((turn, index) => { turn.turn_index = index + 1; });
    }
    this.saveTranscriptsToStorage();
    this.ifRenderTranscript();
  }

  ifRenderTranscript() {
    if (!this.transcriptBox) return;
    const list = this.getVisibleTranscript();
    const shownSession = this.viewingSession || (this.currentSession?.teil === this.activeTeil ? this.currentSession : null);
    const partTag = document.getElementById('exam-transcript-part-tag');
    if (partTag) {
      const sessionLabel = shownSession
        ? (shownSession.legacy ? 'älterer Verlauf' : `Runde ${shownSession.roundNumber || ''}`)
        : 'neues Gespräch';
      partTag.textContent = `Teil ${this.activeTeil} · ${sessionLabel} (${list.length} Beiträge)`;
    }
    if (this.btnClearTranscript) {
      this.btnClearTranscript.disabled = !shownSession || shownSession.legacy || this.isExamRunning || Boolean(this.viewingSession);
      this.btnClearTranscript.title = 'Nur das aktuelle Gespräch leeren; frühere Gesprächsrunden bleiben gespeichert';
    }
    if (this.btnEvaluate && this.viewingSession) this.btnEvaluate.disabled = true;
    else if (this.btnEvaluate && !this.isExamRunning && !this.isTargetCoaching) this.btnEvaluate.disabled = false;

    if (!list.length) {
      this.transcriptBox.innerHTML = `
        <div class="exam-turn-bubble teacher">
          <span class="exam-turn-author">${this.activeMode === 'partner' ? 'Mira (Prüfungspartnerin)' : 'Mira (Prüfungstrainerin)'}</span>
          <div>${this.viewingSession
            ? 'Für diese gespeicherte Gesprächsrunde gibt es noch keine Transkriptbeiträge.'
            : this.currentSession?.teil === this.activeTeil
              ? 'Neue Gesprächsrunde bereit. Mira beginnt, sobald die Verbindung steht.'
              : `Bereit für Teil ${this.activeTeil}. Starte eine neue Gesprächsrunde, wenn du soweit bist.`}</div>
        </div>
      `;
      return;
    }

    this.transcriptBox.innerHTML = list.map((t, idx) => {
      const isEditing = this.editingTurnIndex === idx;
      const isUser = t.role === 'user';
      const author = isUser
        ? 'Sahil (Kandidat)'
        : (t.coached || shownSession?.guided
          ? 'Mira (Korrekturtraining)'
          : (shownSession?.mode || this.activeMode) === 'partner' ? 'Mira (Partnerin)' : 'Mira (Prüfungstrainerin)');
      const timeStr = t.timeFormatted || (t.timestamp ? new Date(t.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '');

      return `
        <div class="exam-turn-bubble ${t.role}" data-turn-idx="${idx}">
          <div class="turn-header-row">
            <span class="exam-turn-author">
              ${author}
              ${timeStr ? `<span class="turn-timestamp">⏱ ${timeStr}</span>` : ''}
              ${t.edited ? '<span class="badge-edited">✏️ angepasst</span>' : ''}
              ${t.coached ? '<span class="badge-edited">🎯 begleitet</span>' : ''}
            </span>
            ${isUser && !isEditing && !this.viewingSession && !shownSession?.legacy ? `
              <button class="btn-edit-turn" data-edit-idx="${idx}" title="Text anpassen (z. B. wenn Spracherkennung ein Wort falsch verstanden hat)">
                ✎ Anpassen
              </button>
            ` : ''}
          </div>
          ${isEditing ? `
            <div class="turn-edit-container">
              <textarea class="turn-edit-textarea" id="turn-edit-input-${idx}">${escapeHTML(t.content)}</textarea>
              <div class="turn-edit-actions">
                <button class="btn-turn-save" data-save-idx="${idx}">Speichern</button>
                <button class="btn-turn-cancel" data-cancel-idx="${idx}">Abbrechen</button>
              </div>
            </div>
          ` : `
            <div>${escapeHTML(t.content)}</div>
          `}
        </div>
      `;
    }).join('');

    // Bind edit events
    this.transcriptBox.querySelectorAll('.btn-edit-turn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.editingTurnIndex = parseInt(btn.dataset.editIdx, 10);
        this.ifRenderTranscript();
      });
    });

    this.transcriptBox.querySelectorAll('.btn-turn-save').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const idx = parseInt(btn.dataset.saveIdx, 10);
        const input = document.getElementById(`turn-edit-input-${idx}`);
        if (input && list[idx]) {
          list[idx].content = input.value.trim();
          list[idx].edited = true;
          this.saveTranscriptsToStorage();
        }
        this.editingTurnIndex = null;
        this.ifRenderTranscript();
      });
    });

    this.transcriptBox.querySelectorAll('.btn-turn-cancel').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.editingTurnIndex = null;
        this.ifRenderTranscript();
      });
    });

    this.transcriptBox.scrollTop = this.transcriptBox.scrollHeight;
  }

  async evaluateExam({ automatic = false, sourceReport = null } = {}) {
    if (this.viewingSession && !sourceReport) {
      if (!automatic) alert('Gespeicherte Gesprächsrunden sind hier schreibgeschützt. Starte eine neue Runde für eine aktuelle Auswertung.');
      return;
    }
    if (this.isExamRunning) this.stopExam();
    const turns = sourceReport?.transcript?.length ? sourceReport.transcript
      : this.currentSession?.teil === this.activeTeil && this.currentSession.turns?.length ? this.currentSession.turns
      : this.activeTranscript.slice(this.sessionTranscriptStartIndex || 0);
    if (!turns.length || !turns.some(t => t.role === 'user' && !t.coached && !t.edited)) {
      if (automatic) {
        if (this.examStatusLabel) this.examStatusLabel.textContent = 'Zeit abgelaufen · Im Transkript war noch keine auswertbare Antwort.';
      } else {
        alert(`Es liegt noch kein Schüler-Transkript für Teil ${this.activeTeil} vor. Starte das Gespräch und sprich mindestens 1–2 Sätze.`);
      }
      return;
    }

    if (this.btnEvaluate) {
      this.btnEvaluate.disabled = true;
      this.btnEvaluate.textContent = '⏳ Wird ausgewertet…';
    }
    if (this.examStatusLabel) this.examStatusLabel.textContent = 'Dein Übungsfeedback wird erstellt…';

    try {
      const res = await fetch('/api/mira/exam/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          teil: sourceReport?.teil || this.activeTeil,
          topic_title: sourceReport?.topic_title || this.getCurrentTopicTitle(),
          transcript: turns.map((t, idx) => ({
            role: t.role,
            content: t.content,
            timestamp: t.timestamp || new Date().toISOString(),
            turn_index: t.turn_index || (idx + 1),
            edited: !!t.edited,
            coached: !!t.coached
          })),
          learner_level: 'B1',
          exam_mode: this.activeMode
        })
      });

      if (!res.ok) throw new Error('Auswertung fehlgeschlagen.');
      const report = await res.json();
      if (!sourceReport && this.currentSession?.teil === this.activeTeil) {
        this.currentSession.status = 'evaluated';
        this.currentSession.evaluatedAt = new Date().toISOString();
        this.currentSession.reportId = report.attempt_id || null;
        this.currentSession.report = report;
      }
      if (!sourceReport) {
        this.sessionStartsByTeil[this.activeTeil] = this.activeTranscript.length;
        this.sessionTranscriptStartIndex = this.activeTranscript.length;
      }
      this.saveTranscriptsToStorage();
      this.updatePracticeRoundCount();
      this.renderScorecard(report);
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Auswertung fertig · Siehe dein Feedback unten';

      // Refresh history if drawer is open
      if (this.isHistoryOpen) {
        this.loadAndRenderHistory(this.historyFilterTeil);
      }

      // Verbal summary through neural speech synthesis and voice presence
      if (report.spoken_summary_de) {
        if (this.app.speech && typeof this.app.speech.speakGerman === 'function') {
          void this.app.speech.speakGerman(report.spoken_summary_de).catch(error => {
            console.error('[MiraB1Exam] Spoken feedback failed:', error);
            this.app.voice?.setState('idle');
            if (this.examStatusLabel) this.examStatusLabel.textContent = 'Auswertung fertig · Sprachausgabe fehlgeschlagen.';
          });
        } else if (this.examStatusLabel) {
          this.examStatusLabel.textContent = 'Auswertung fertig · Sprachausgabe ist nicht verfügbar.';
        }
      }
    } catch (err) {
      console.error('[MiraB1Exam] Evaluation error:', err);
      alert('Fehler bei der Prüfungsauswertung: ' + err.message);
    } finally {
      if (this.btnEvaluate) {
        this.btnEvaluate.disabled = false;
        this.btnEvaluate.textContent = '🎓 Prüfung auswerten';
      }
    }
  }

  renderScorecard(report) {
    if (!this.scorecardContainer) return;
    this.currentReport = report;
    this.scorecardContainer.style.display = 'block';
    const limited = report.assessment_source === 'limited' || (report.criteria_scores || []).some(c => /Offline-Fallback|Grobe Textschätzung/.test(c.feedback));
    const lines = report.line_by_line || [];
    const targets = report.learning_targets || [];
    const corrections = report.corrections || [];
    const nextSteps = report.next_session_plan || [];
    const comp = report.comparison_with_previous;
    const label = { correct: 'Das passt schon', acceptable_variation: 'Gültige Variante', needs_correction: 'Hier kannst du besser werden', unassessed: 'Erkannten Text prüfen' };
    const sentenceCards = lines.map((line, index) => {
      const verdict = limited && !line.improved_example ? 'unassessed' : line.verdict;
      const correction = corrections.find(c => c.original_text === line.spoken_text);
      const improved = line.improved_example || correction?.corrected_example;
      return `<article class="review-sentence" aria-labelledby="review-sentence-${index}">
        <header><h4 id="review-sentence-${index}">Beitrag ${Number(line.turn_index)}</h4><span class="review-tag ${escapeHTML(verdict)}">${label[verdict] || label.unassessed}</span></header>
        <div class="review-sentence-pair">
          <div><span class="review-label">So wurde es erkannt</span><p>${escapeHTML(line.spoken_text)}</p></div>
          <div class="review-improved"><span class="review-label">${verdict === 'needs_correction' ? 'So klingt dein Satz richtig' : 'Miras B1-Formulierung'}</span>
            <p>${improved ? escapeHTML(improved) : 'Noch kein verlässlicher Vorschlag.'}</p>
            ${verdict === 'correct' || verdict === 'acceptable_variation' ? '<span class="review-muted">Deine Formulierung ist gültig. Die Alternative ist freiwillig.</span>' : ''}
          </div>
        </div>
        <div class="review-reason"><strong>${limited ? 'Hinweis' : 'Darauf kommt es an'}</strong><p>${escapeHTML(line.rubric_note)}</p></div>
        <div class="review-actions">
          ${improved ? `<button class="btn-exam-action btn-exam-secondary" type="button" data-listen-line="${index}">▶ Formulierung anhören</button><button class="btn-exam-action btn-exam-secondary" type="button" data-board-line="${index}">An der Tafel verstehen</button>` : ''}
          <button class="btn-exam-action btn-exam-secondary" type="button" data-review-transcript="${Number(line.turn_index)}">Das habe ich anders gesagt</button>
        </div>
      </article>`;
    }).join('');
    this.scorecardContainer.innerHTML = `
      <div class="exam-scorecard-card exam-review">
        <header class="review-header">
          <div><p class="review-eyebrow">DEIN SPRECHTRAINING · TEIL ${Number(report.teil)}</p><h2>Dein Feedback. Dein nächster Schritt.</h2><p class="review-muted">${escapeHTML(report.topic_title)}</p></div>
          <button class="btn-exam-action btn-exam-secondary" id="btn-close-scorecard" type="button">Schließen</button>
        </header>
        <div class="review-summary ${limited ? 'is-limited' : ''}">
          <div class="review-score">${limited ? '<strong>Auswertung offen</strong><span>Deine Beiträge sind gespeichert.</span>' : `<strong>${Number(report.total_score)}<small> / ${Number(report.max_score || 75)}</small></strong><span>${escapeHTML(report.grade_label)} · ${Number(report.percentage)}%</span>`}</div>
          <div><h3>${limited ? 'Die ausführliche Analyse war nicht verfügbar.' : 'Ein Übungsstand, kein Prüfungsergebnis'}</h3>
            <p>${limited ? 'Diese Rückmeldung enthält keine verlässliche Punktzahl. Prüfe den erkannten Text und lass deine Runde erneut auswerten, um konkrete Satzverbesserungen zu erhalten.' : 'Die Bewertung bezieht sich auf den erkannten Text. Aussprache, Lautstärke und Sprechpausen werden nicht bewertet. 70% ist dein persönliches Übungsziel.'}</p>
            ${!limited && comp?.has_previous ? `<p class="review-muted">${escapeHTML(comp.summary_text || '')}</p>` : ''}
            ${limited ? '<button class="btn-exam-action btn-exam-secondary" id="btn-review-retry" type="button">Diese Runde erneut auswerten</button>' : ''}
          </div>
        </div>
        <div class="review-layout">
          <main class="review-main">
            <section class="review-section" aria-labelledby="review-sentences-title">
              <div class="review-section-heading"><div><p class="review-eyebrow">01 · VERSTEHEN & VERBESSERN</p><h3 id="review-sentences-title">Deine Sätze, Schritt für Schritt</h3></div><span class="review-muted">${lines.length} Beiträge</span></div>
              <p class="review-muted">Vergleiche deinen erkannten Satz mit Miras Vorschlag. Ist der Text falsch erkannt, passe zuerst das Transkript an.</p>
              <div class="review-sentences">${sentenceCards || '<p>Noch keine einzelnen Sätze ausgewertet.</p>'}</div>
            </section>
            ${corrections.length ? `<details class="review-section review-details" ${lines.length ? '' : 'open'}><summary>Grammatikhinweise & Beispiele (${corrections.length})</summary>
              ${corrections.map((c, index) => `<article class="review-sentence"><h4>${escapeHTML(c.error_category)}</h4><div class="review-sentence-pair"><div><span class="review-label">Dein Satz</span><p>${escapeHTML(c.original_text)}</p></div><div class="review-improved"><span class="review-label">Verbesserte Formulierung</span><p>${escapeHTML(c.corrected_example)}</p></div></div><p>${escapeHTML(c.explanation)}</p><button class="btn-exam-action btn-exam-secondary" type="button" data-show-exam-correction="${index}">Satz an der Tafel ansehen</button></article>`).join('')}
            </details>` : ''}
          </main>
          <aside class="review-sidebar">
            <section class="review-section review-plan"><p class="review-eyebrow">02 · WEITERÜBEN</p><h3>Dein nächster Übungsschritt</h3><ol>${nextSteps.map(step => `<li>${escapeHTML(step)}</li>`).join('') || '<li>Prüfe einen Satz, höre Miras Formulierung an und formuliere danach selbst einen neuen Satz.</li>'}</ol></section>
            <section class="review-section"><h3>Was schon klappt</h3><ul>${(report.strengths || []).map(s => `<li>${escapeHTML(s)}</li>`).join('') || '<li>Für eine verlässliche Einschätzung fehlen noch Beispiele.</li>'}</ul></section>
            <section class="review-section"><h3>Deine Lernbereiche</h3><p class="review-muted">Nur anhand des Textes · keine Aussprachebewertung</p>
              <div class="review-criteria">${(report.criteria_scores || []).map(c => {
                const assessed = !limited && c.assessed !== false && !/Aussprache/i.test(c.criterion);
                return `<article><div class="review-criterion-head"><h4>${escapeHTML(c.criterion)}</h4><strong>${assessed ? `${Number(c.score)}/${Number(c.max_score || 15)}` : 'Offen'}</strong></div>${assessed ? `<meter min="0" max="${Number(c.max_score || 15)}" value="${Number(c.score)}" aria-label="${escapeHTML(c.criterion)}"></meter>` : ''}<p>${escapeHTML(c.feedback)}</p></article>`;
              }).join('')}</div>
            </section>
          </aside>
        </div>
        <section class="review-section"><p class="review-eyebrow">03 · FESTIGEN</p><h3>Deine offenen Lernziele (${targets.length})</h3><p class="review-muted">Nachsprechen ist der erste Schritt. Sicher wird ein Muster durch eigene Sätze in neuen Aufgaben.</p>
          <div class="review-targets">${targets.map(target => `<article class="review-sentence"><header><h4>${escapeHTML(target.category)}</h4><span class="review-tag">${escapeHTML(this.masteryStageLabel(target.mastery_stage))}</span></header><p class="review-target-text">${escapeHTML(target.corrected_text)}</p><p>${escapeHTML(target.reason)}</p><p class="review-muted">${Number(target.correct_uses || 0)} freie richtige Verwendung(en) · ${Number(target.coached_sessions || 0)} begleitete Korrekturtraining-Sitzung(en)</p><p>${escapeHTML(target.next_step || '')}</p><button class="btn-exam-action btn-exam-secondary" type="button" data-coach-target="${Number(target.id)}">Jetzt mit Mira üben</button></article>`).join('') || '<p>Hier erscheinen konkrete Lernziele, sobald Mira verlässliche Korrekturen gefunden hat.</p>'}</div>
        </section>
        ${(report.recommended_redemittel || []).length ? `<section class="review-section"><h3>Hilfreiche Formulierungen für diesen Teil</h3><ul class="review-phrases">${report.recommended_redemittel.map(r => `<li>${escapeHTML(r)}</li>`).join('')}</ul></section>` : ''}
        ${report.delivery_observations ? `<details class="review-section review-details"><summary>Sprechgewohnheiten im Transkript</summary><p>${Number(report.delivery_observations.filler_count || 0)} Füllwörter erkannt. ${escapeHTML((report.delivery_observations.english_code_switches || []).join(', '))}</p><p class="review-muted">${escapeHTML(report.delivery_observations.evidence_note || '')}</p></details>` : ''}
        ${report.overall_report ? `<details class="review-section review-details"><summary>Dein bisheriger Übungsstand</summary><p>${escapeHTML(report.overall_report.level_label)}</p><p class="review-muted">${Number(report.overall_report.attempts_count)} verlässlich analysierte Runden · Ø ${Number(report.overall_report.average_percentage)}% · Fokus: ${(report.overall_report.focus_areas || []).map(escapeHTML).join(', ')}</p></details>` : ''}
        <footer class="review-footer"><button class="btn-exam-action btn-exam-secondary" id="btn-scorecard-view-history" type="button">Übungsverlauf & alle Teile ansehen</button><p class="review-muted">KI-gestütztes Übungsfeedback · keine offizielle telc-Prüfung oder CEFR-Zertifizierung</p></footer>
      </div>`;
    document.getElementById('btn-close-scorecard')?.addEventListener('click', () => {
      this.scorecardContainer.style.display = 'none';
    });

    document.getElementById('btn-scorecard-view-history')?.addEventListener('click', () => {
      this.toggleHistory(true);
    });

    this.scorecardContainer.querySelectorAll('[data-coach-target]').forEach(button => {
      button.addEventListener('click', () => {
        const target = this.currentReport?.learning_targets?.find(
          item => Number(item.id) === Number(button.dataset.coachTarget)
        );
        if (target) void this.startTargetCoaching(target);
      });
    });

    this.scorecardContainer.querySelectorAll('[data-show-exam-correction]').forEach(button => {
      button.addEventListener('click', () => {
        const correction = this.currentReport?.corrections?.[Number(button.dataset.showExamCorrection)];
        if (!correction) return;
        this.app.showCorrectionOnTafel({
          original_text: correction.original_text,
          corrected_text: correction.corrected_example,
          explanation: correction.explanation,
          category: correction.error_category,
          source: `Prüfungstraining · Teil ${this.currentReport.teil}`
        });
      });
    });

    this.scorecardContainer.querySelectorAll('[data-listen-line]').forEach(button => {
      button.addEventListener('click', async () => {
        const line = lines[Number(button.dataset.listenLine)];
        const text = line?.improved_example || corrections.find(c => c.original_text === line?.spoken_text)?.corrected_example;
        if (!text) return;
        button.disabled = true;
        try { await this.app.speech.speakGerman(text); }
        catch (_) { button.textContent = 'Audio nicht verfügbar · Erneut versuchen'; }
        finally { button.disabled = false; }
      });
    });
    this.scorecardContainer.querySelectorAll('[data-board-line]').forEach(button => {
      button.addEventListener('click', () => {
        const line = lines[Number(button.dataset.boardLine)];
        this.app.showCorrectionOnTafel({ original_text: line.spoken_text,
          corrected_text: line.improved_example || corrections.find(c => c.original_text === line.spoken_text)?.corrected_example,
          explanation: line.rubric_note, source: `Prüfungstraining · Teil ${report.teil}` });
      });
    });
    this.scorecardContainer.querySelectorAll('[data-review-transcript]').forEach(button => {
      button.addEventListener('click', () => {
        const index = this.activeTranscript.findIndex(t => Number(t.turn_index) === Number(button.dataset.reviewTranscript));
        if (index < 0 || this.viewingSession || (report.attempt_id && this.currentSession?.reportId !== report.attempt_id)) {
          button.textContent = 'Öffne die zugehörige Runde im Verlauf';
          return;
        }
        this.editingTurnIndex = index;
        this.ifRenderTranscript();
        this.transcriptBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
        document.getElementById(`turn-edit-input-${index}`)?.focus();
      });
    });
    document.getElementById('btn-review-retry')?.addEventListener('click', async event => {
      const button = event.currentTarget;
      button.disabled = true;
      button.textContent = 'Mira prüft deine Sätze…';
      try {
        if (report.transcript?.length) await this.evaluateExam({ sourceReport: report });
        else if (this.currentSession?.reportId === report.attempt_id || !report.attempt_id) await this.evaluateExam();
        else this.toggleHistory(true);
      } finally { button.disabled = false; button.textContent = 'Diese Runde erneut auswerten'; }
    });

    this.scorecardContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  masteryStageLabel(stage) {
    return ({
      new: 'Neu',
      learning: 'In Bearbeitung',
      unstable: 'Noch unsicher',
      stable: 'Übertragung gezeigt',
      mastered: 'Beherrscht'
    })[stage] || 'Neu';
  }

  renderPracticeSessionHistory(filterTeil = null) {
    const sessions = this.practiceSessions
      .filter(session => filterTeil === null || session.teil === filterTeil)
      .slice()
      .sort((a, b) => String(b.startedAt || '').localeCompare(String(a.startedAt || '')));
    const savedRounds = this.practiceSessions.filter(session => !session.legacy).length;
    const legacyParts = this.practiceSessions.filter(session => session.legacy).length;
    const legacyNote = legacyParts
      ? ` · ${legacyParts} ältere Teilverläufe aus dem bisherigen Transkript`
      : '';
    const cards = sessions.map(session => {
      const timestamp = session.startedAt ? new Date(session.startedAt) : null;
      const dateLabel = timestamp && !Number.isNaN(timestamp.getTime())
        ? timestamp.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
        : 'Älterer gespeicherter Verlauf';
      const roundLabel = session.legacy
        ? `Gesammelter Verlauf · Teil ${session.teil}`
        : `Runde ${session.roundNumber || '–'} · Teil ${session.teil}`;
      const turns = this.sessionTurnCount(session);
      const localOnly = !session.legacy && !this.isSessionSynced(session) && this.serverHistoryAvailable !== null;
      const statusLabel = session.legacy ? 'Altverlauf' : ({
        running: 'Läuft', ended: 'Beendet', evaluated: 'Ausgewertet', interrupted: 'Unterbrochen'
      })[session.status] || 'Gespeichert';
      return `
        <div class="practice-session-row">
          <div class="practice-session-meta">
            <span class="practice-session-title">${escapeHTML(roundLabel)} · ${escapeHTML(session.topicTitle || 'B1-Prüfungstraining')}</span>
            <span class="practice-session-detail">${escapeHTML(dateLabel)} · ${turns} Beiträge · ${escapeHTML(statusLabel)}${localOnly ? ' · <span class="practice-session-unsynced">nur in diesem Browser – wird erneut gespeichert</span>' : ''}</span>
          </div>
          <button class="practice-session-open" data-practice-session-id="${escapeHTML(session.id)}" ${this.isExamRunning ? 'disabled title="Beende zuerst die laufende Runde"' : ''}>
            Gespräch öffnen
          </button>
        </div>
      `;
    }).join('');

    return `
      <section class="practice-session-history" aria-label="Gespeicherte Gesprächsrunden">
        <div class="practice-session-history-heading">
          <h4>🎙️ Gesprächsrunden</h4>
          <p>${savedRounds} gestartete Runde${savedRounds === 1 ? '' : 'n'}${legacyNote}</p>
          ${this.serverHistoryAvailable === false ? '<p class="practice-session-unsynced">⚠️ Der Server-Verlauf ist gerade nicht erreichbar. Neue Runden bleiben in diesem Browser gespeichert und werden nachgereicht.</p>' : ''}
        </div>
        <div class="practice-session-list">
          ${cards || '<div class="practice-session-detail">Für diesen Filter ist noch kein Gespräch gespeichert.</div>'}
        </div>
      </section>
    `;
  }

  bindPracticeSessionEvents() {
    this.historyContainer?.querySelectorAll('.practice-session-open').forEach(button => {
      button.addEventListener('click', () => this.openPracticeSession(button.dataset.practiceSessionId));
    });
  }

  openPracticeSession(sessionId) {
    if (this.isExamRunning) return;
    const session = this.practiceSessions.find(item => item.id === sessionId);
    if (!session) return;
    if (!Array.isArray(session.turns)) {
      // Older rounds are fetched from the server when opened.
      return this.loadPracticeSessionTurns(session)
        .then(() => this.showPracticeSession(session))
        .catch(() => {
          if (this.examStatusLabel) this.examStatusLabel.textContent = 'Diese Runde konnte gerade nicht geladen werden. Bitte später erneut versuchen.';
        });
    }
    this.showPracticeSession(session);
  }

  showPracticeSession(session) {
    this.viewingSession = session;
    this.activeTeil = session.teil;
    this.currentTopicId = session.topicId || null;
    this.teilBtns?.forEach(button => button.classList.toggle('active', Number(button.dataset.teil) === this.activeTeil));
    const tData = this.topicsData?.[String(this.activeTeil)] || this.topicsData?.[this.activeTeil];
    this.timerTotal = tData?.duration_seconds || (this.activeTeil === 1 ? 120 : this.activeTeil === 2 ? 300 : 360);
    this.timerRemaining = this.timerTotal;
    this.renderTeilSheet();
    this.updateTimerDisplay();
    this.editingTurnIndex = null;
    this.ifRenderTranscript();
    this.transcriptBox?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  async startTargetCoaching(target) {
    if (!target?.id || !target.corrected_text) return;
    if (this.isExamRunning) this.stopExam();
    this.coachingPreviousMode = this.activeMode;
    this.setMode('teacher');
    this.whoStarts = 'mira';
    await this.startExam({ guidedTarget: target });
  }

  toggleHistory(forceOpen = false) {
    if (!this.historyContainer) return;
    if (forceOpen) {
      this.isHistoryOpen = true;
    } else {
      this.isHistoryOpen = !this.isHistoryOpen;
    }

    if (this.isHistoryOpen) {
      this.historyContainer.style.display = 'block';
      this.loadAndRenderHistory(this.historyFilterTeil);
      this.historyContainer.scrollIntoView({ behavior: 'smooth' });
    } else {
      this.historyContainer.style.display = 'none';
    }
  }

  async loadAndRenderHistory(filterTeil = null) {
    if (!this.historyContainer) return;
    this.historyFilterTeil = filterTeil;

    this.historyContainer.innerHTML = `
      <div class="exam-history-card">
        <div style="text-align:center; padding:2rem; color:#94a3b8;">
          ⏳ Übungsverlauf wird geladen…
        </div>
      </div>
    `;

    try {
      const url = `/api/mira/exam/history${filterTeil ? `?teil=${filterTeil}` : ''}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error('Historie konnte nicht geladen werden.');
      const list = await res.json();

      if (!list || !list.length) {
        this.historyContainer.innerHTML = `
          <div class="exam-history-card">
            <div class="history-header">
              <div>
                <h3 style="font-size:1.15rem; color:#f8fafc; margin:0;">
                  📜 Übungsverlauf & Lernfortschritt
                </h3>
                <p style="font-size:0.8rem; color:#94a3b8; margin-top:0.25rem;">
                  Deine telc-orientierten Übungen mit Zeitstempel und Vergleich
                </p>
              </div>
              <div class="history-filter-pills">
                <button class="history-filter-btn ${filterTeil === null ? 'active' : ''}" data-teil="all">Alle Teile</button>
                <button class="history-filter-btn ${filterTeil === 1 ? 'active' : ''}" data-teil="1">Teil 1</button>
                <button class="history-filter-btn ${filterTeil === 2 ? 'active' : ''}" data-teil="2">Teil 2</button>
                <button class="history-filter-btn ${filterTeil === 3 ? 'active' : ''}" data-teil="3">Teil 3</button>
              </div>
            </div>
            ${this.renderPracticeSessionHistory(filterTeil)}
            <div style="text-align:center; padding:2.5rem 1rem; color:#94a3b8;">
              <div style="font-size:2rem; margin-bottom:0.5rem;">📝</div>
              <div style="font-size:0.95rem; font-weight:600; color:#e2e8f0;">Für diesen Filter gibt es noch keine gespeicherten Auswertungen.</div>
              <div style="font-size:0.8rem; margin-top:0.35rem;">Deine Gesprächsrunden stehen oben. Wähle nach einer Übung „Prüfung auswerten“, um hier auch Lernfeedback zu speichern.</div>
            </div>
          </div>
        `;
        this.bindHistoryFilterEvents();
        this.bindPracticeSessionEvents();
        return;
      }

      // Compute statistics
      const totalAttempts = list.length;
      const scoredAttempts = list.filter(a => a.assessment_source !== 'limited');
      const bestScore = scoredAttempts.length ? Math.max(...scoredAttempts.map(a => a.total_score)) : '—';
      const latestAttempt = list[0];
      const avgScore = scoredAttempts.length ? Math.round(scoredAttempts.reduce((sum, a) => sum + a.total_score, 0) / scoredAttempts.length) : '—';

      this.historyContainer.innerHTML = `
        <div class="exam-history-card">
          <div class="history-header">
            <div>
              <h3 style="font-size:1.15rem; color:#f8fafc; margin:0;">
                📜 Übungsverlauf & Lernfortschritt
              </h3>
              <p style="font-size:0.8rem; color:#94a3b8; margin-top:0.25rem;">
                Deine bisherigen telc-orientierten B1-Übungen und dein Lernfortschritt
              </p>
              <p class="exam-practice-note">KI-Übungsfeedback, keine offizielle Prüfungsbewertung oder Bescheinigung.</p>
            </div>
            <div style="display:flex; align-items:center; gap:0.75rem; flex-wrap:wrap;">
              <div class="history-filter-pills">
                <button class="history-filter-btn ${filterTeil === null ? 'active' : ''}" data-teil="all">Alle Teile</button>
                <button class="history-filter-btn ${filterTeil === 1 ? 'active' : ''}" data-teil="1">Teil 1</button>
                <button class="history-filter-btn ${filterTeil === 2 ? 'active' : ''}" data-teil="2">Teil 2</button>
                <button class="history-filter-btn ${filterTeil === 3 ? 'active' : ''}" data-teil="3">Teil 3</button>
              </div>
              <button class="btn-exam-action btn-exam-secondary" id="btn-close-history" style="padding:0.35rem 0.75rem; font-size:0.78rem;">
                ✕ Schließen
              </button>
            </div>
          </div>

          ${this.renderPracticeSessionHistory(filterTeil)}

          <!-- Overall metrics -->
          <div class="history-stats-grid">
            <div class="history-stat-box">
              <div class="history-stat-label">Dokumentierte Läufe</div>
              <div class="history-stat-value">${totalAttempts}</div>
            </div>
            <div class="history-stat-box">
              <div class="history-stat-label">Beste Punktzahl</div>
              <div class="history-stat-value" style="color:#4ade80;">${bestScore} <span style="font-size:0.8rem; color:#94a3b8;">/ 75</span></div>
            </div>
            <div class="history-stat-box">
              <div class="history-stat-label">Durchschnitt</div>
              <div class="history-stat-value">${avgScore} <span style="font-size:0.8rem; color:#94a3b8;">Pkt.</span></div>
            </div>
            <div class="history-stat-box">
              <div class="history-stat-label">Letzter Trend</div>
              <div class="history-stat-value">
                ${latestAttempt.score_delta_vs_previous !== null
                  ? (latestAttempt.score_delta_vs_previous > 0
                    ? `<span style="color:#4ade80;">+${latestAttempt.score_delta_vs_previous} Pkt.</span>`
                    : (latestAttempt.score_delta_vs_previous < 0
                      ? `<span style="color:#f87171;">${latestAttempt.score_delta_vs_previous} Pkt.</span>`
                      : `<span style="color:#cbd5e1;">±0 Pkt.</span>`))
                  : `<span style="color:#38bdf8; font-size:0.95rem;">Aktuell</span>`}
              </div>
            </div>
          </div>

          <!-- Attempts list -->
          <div class="history-attempts-list">
            ${list.map(att => {
              const dateStr = new Date(att.created_at).toLocaleString('de-DE', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
              });

              let deltaBadge = '';
              if (att.score_delta_vs_previous !== null) {
                if (att.score_delta_vs_previous > 0) {
                  deltaBadge = `<span class="history-delta-badge up">📈 +${att.score_delta_vs_previous} Pkt. verbessert</span>`;
                } else if (att.score_delta_vs_previous < 0) {
                  deltaBadge = `<span class="history-delta-badge down">📉 ${att.score_delta_vs_previous} Pkt.</span>`;
                } else {
                  deltaBadge = `<span class="history-delta-badge neutral">±0 Pkt. unverändert</span>`;
                }
              } else {
                deltaBadge = `<span class="history-delta-badge neutral">⭐ Erster Referenzversuch</span>`;
              }

              const gradeClass = att.passed ? 'passed' : 'failed';

              return `
                <div class="history-item-row" data-attempt-id="${att.id}">
                  <div class="history-item-meta">
                    <div style="display:flex; align-items:center; gap:0.5rem; flex-wrap:wrap;">
                      <span class="transcript-part-pill">Teil ${att.teil}</span>
                      <span class="history-item-title">${escapeHTML(att.topic_title)}</span>
                    </div>
                    <div class="history-item-date">
                      ⏱ ${dateStr} · ${att.turns_count || 0} Gesprächsbeiträge
                    </div>
                  </div>

                  <div class="history-item-scores">
                    ${deltaBadge}
                    <div class="score-grade-pill ${gradeClass}" style="font-size:0.75rem; padding:0.2rem 0.55rem;">
                      ${att.assessment_source === 'limited' ? 'Noch nicht bewertet' : `${att.total_score} / 75 (${att.percentage}%) · ${escapeHTML(att.grade_label)}`}
                    </div>
                    <button class="btn-view-attempt" data-attempt-id="${att.id}">
                      🔍 Auswertung & Details
                    </button>
                  </div>
                </div>
              `;
            }).join('')}
          </div>
        </div>
      `;

      this.bindHistoryFilterEvents();
      this.bindPracticeSessionEvents();

      // Bind individual attempt detail views
      this.historyContainer.querySelectorAll('.btn-view-attempt').forEach(btn => {
        btn.addEventListener('click', async () => {
          const id = btn.dataset.attemptId;
          if (!id) return;
          btn.textContent = '⏳ Laden…';
          try {
            const dRes = await fetch(`/api/mira/exam/history/${id}`);
            if (dRes.ok) {
              const fullReport = await dRes.json();
              this.renderScorecard(fullReport);
            }
          } catch (e) {
            alert('Konnte Versuch nicht laden: ' + e.message);
          } finally {
            btn.textContent = '🔍 Auswertung & Details';
          }
        });
      });

      document.getElementById('btn-close-history')?.addEventListener('click', () => {
        this.toggleHistory(false);
      });

    } catch (err) {
      this.historyContainer.innerHTML = `
        <div class="exam-history-card">
          ${this.renderPracticeSessionHistory(filterTeil)}
          <div style="color:#f87171; text-align:center; padding:2rem;">
            Fehler beim Laden des Übungsverlaufs: ${escapeHTML(err.message)}
          </div>
        </div>
      `;
      this.bindPracticeSessionEvents();
    }
  }

  bindHistoryFilterEvents() {
    this.historyContainer?.querySelectorAll('.history-filter-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const teilVal = btn.dataset.teil;
        const filter = teilVal === 'all' ? null : parseInt(teilVal, 10);
        this.loadAndRenderHistory(filter);
      });
    });
  }
}
