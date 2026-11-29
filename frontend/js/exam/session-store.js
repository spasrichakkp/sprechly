/* Practice rounds: the server copy (source of truth), its bounded localStorage cache and syncing. */

export const sessionStore = {
  saveTranscriptsToStorage() {
    if (this.currentSession) this.currentSession.revision = (this.currentSession.revision || 0) + 1;
    this.writeLocalSessionCache();
    // The warm-up of a full exam is saved with the exam, every other round on its own.
    if (this.currentSession?.warmup) this.queueOralRecordSync();
    else if (this.currentSession) this.queueSessionSync(this.currentSession);
  },

  isSessionSynced(session) {
    return Boolean(session.syncedRevision) && session.syncedRevision >= (session.revision || 0);
  },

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
  },

  sessionTurnCount(session) {
    return Array.isArray(session.turns) ? session.turns.length : (session.turnCount || 0);
  },

  /* A round counts once the learner said something. Rounds where only Mira spoke (the
     learner left or stopped at once) are not saved and not listed. */
  hasLearnerTurn(session) {
    if (session.legacy) return true;
    if (Array.isArray(session.turns)) {
      return session.turns.some(turn => turn.role === 'user' && String(turn.content || '').trim());
    }
    return (session.learnerTurnCount ?? 1) > 0;
  },

  isListedRound(session) {
    return (session === this.currentSession && this.isExamRunning) || Boolean(session.reportId)
      || this.hasLearnerTurn(session);
  },

  serializeSessionForServer(session) {
    const turns = Array.isArray(session.turns) ? session.turns : [];
    return {
      teil: session.teil,
      level: this.sessionLevel(session),
      mode: session.mode === 'teacher' ? 'teacher' : 'partner',
      guided: Boolean(session.guided),
      legacy: Boolean(session.legacy),
      topic_id: session.topicId || null,
      topic_title: String(session.topicTitle || '').slice(0, 255),
      status: session.legacy ? 'archived' : (session.status || 'running'),
      report_id: session.reportId || null,
      exam_id: session.examId || null,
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
        coached: Boolean(turn.coached),
        speaker: turn.speaker === 'examiner' ? 'examiner' : null
      }))
    };
  },

  queueSessionSync(session, delayMs = null) {
    if (!session?.id || session.warmup || !Array.isArray(session.turns) || !this.hasLearnerTurn(session)) return;
    const delay = delayMs ?? (session.status === 'running' ? 800 : 0);
    clearTimeout(this.sessionSyncTimers.get(session.id));
    this.sessionSyncTimers.set(session.id, setTimeout(() => {
      this.sessionSyncTimers.delete(session.id);
      void this.syncSession(session);
    }, delay));
  },

  async syncSession(session, { keepalive = false, attempt = 0 } = {}) {
    if (!session?.id || session.warmup || !Array.isArray(session.turns) || this.isSessionSynced(session)) return true;
    if (!this.hasLearnerTurn(session)) return true; // nothing worth keeping yet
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
  },

  flushSessionSyncs({ keepalive = false } = {}) {
    this.practiceSessions.forEach(session => {
      if (this.isSessionSynced(session) || !Array.isArray(session.turns)) return;
      clearTimeout(this.sessionSyncTimers.get(session.id));
      this.sessionSyncTimers.delete(session.id);
      void this.syncSession(session, { keepalive });
    });
  },

  normalizeServerSession(summary) {
    return {
      id: summary.id,
      roundNumber: summary.round_number,
      level: summary.level || 'B1',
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
      examId: summary.exam_id || null,
      revision: summary.revision,
      syncedRevision: summary.revision,
      turnCount: summary.turn_count || 0,
      learnerTurnCount: summary.learner_turn_count ?? null,
      turns: null
    };
  },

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
  },

  async loadPracticeSessionTurns(session) {
    const response = await fetch(`/api/mira/exam/sessions/${encodeURIComponent(session.id)}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const detail = await response.json();
    session.turns = (detail.turns || []).map(turn => ({ ...turn }));
    session.turnCount = session.turns.length;
    return session;
  },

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
  },

  // Rounds from before B2 existed have no level: they are B1.
  sessionLevel(session) {
    return session?.level === 'B2' ? 'B2' : 'B1';
  },

  updatePracticeRoundCount() {
    const count = document.getElementById('exam-session-count');
    if (count) {
      count.textContent = String(this.practiceRoundCount);
      count.title = `${this.practiceRoundCount} ${this.practiceRoundCount === 1 ? 'Gesprächsrunde' : 'Gesprächsrunden'}`;
    }
    this.renderTeilCards();
  },

  createPracticeSession() {
    const session = {
      id: `${this.level.toLowerCase()}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      roundNumber: this.practiceRoundCount + 1,
      level: this.level,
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
    if (this.fullExamRunning()) session.examId = this.full.id;
    // The warm-up of the full exam is not a rated round: it is kept with the exam.
    if (this.fullExamRunning() && !this.full.part) {
      session.warmup = true;
      this.oralRecord.warmup = session;
    } else this.practiceSessions.push(session);
    this.currentSession = session;
    // Earlier rounds are kept in their own session; the working transcript starts empty.
    this.transcriptTurnsByTeil[this.activeTeil] = [];
    this.sessionTranscriptStartIndex = 0;
    this.sessionStartsByTeil[this.activeTeil] = this.sessionTranscriptStartIndex;
    this.forceNewTranscriptTurn = true;
    this.saveTranscriptsToStorage();
    this.updatePracticeRoundCount();
    return session;
  },

  getVisibleTranscript() {
    if (this.currentSession?.teil === this.activeTeil) return this.currentSession.turns || [];
    return [];
  },
};
