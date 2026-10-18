/* Earlier rounds and reports: lists, filters, opening one and coaching a learning target. */
import { escapeHTML } from '../shared/html.js';

export const examHistory = {
  renderPracticeSessionHistory(filterTeil = null) {
    const sessions = this.practiceSessions
      .filter(session => filterTeil === null || session.teil === filterTeil)
      .filter(session => this.isListedRound(session) && this.sessionLevel(session) === this.level)
      .slice()
      .sort((a, b) => String(b.startedAt || '').localeCompare(String(a.startedAt || '')));
    const savedRounds = this.practiceRoundCount;
    const legacyParts = this.level === 'B1' ? this.practiceSessions.filter(session => session.legacy).length : 0;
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
            <span class="practice-session-title">${escapeHTML(roundLabel)} · ${escapeHTML(session.topicTitle || `${this.sessionLevel(session)}-Prüfungstraining`)}</span>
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
  },

  bindPracticeSessionEvents() {
    this.historyContainer?.querySelectorAll('.practice-session-open').forEach(button => {
      button.addEventListener('click', () => this.openPracticeSession(button.dataset.practiceSessionId));
    });
  },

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
  },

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
  },

  async startTargetCoaching(target) {
    if (!target?.id || !target.corrected_text) return;
    if (this.isExamRunning) this.stopExam();
    this.coachingPreviousMode = this.activeMode;
    this.setMode('teacher');
    this.whoStarts = 'mira';
    await this.startExam({ guidedTarget: target });
  },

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
  },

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
      const url = `/api/mira/exam/history?level=${encodeURIComponent(this.level)}${filterTeil ? `&teil=${filterTeil}` : ''}`;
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
                Deine bisherigen telc-orientierten ${this.level}-Übungen und dein Lernfortschritt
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
  },

  bindHistoryFilterEvents() {
    this.historyContainer?.querySelectorAll('.history-filter-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const teilVal = btn.dataset.teil;
        const filter = teilVal === 'all' ? null : parseInt(teilVal, 10);
        this.loadAndRenderHistory(filter);
      });
    });
  },
};
