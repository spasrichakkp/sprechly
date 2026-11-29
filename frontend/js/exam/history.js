/* The history view: loading and filtering it, opening one conversation; coaching a learning target. */
import { buildHistory } from './history-model.js';
import { conversationHTML, detailHTML, examTabsHTML, historyListHTML, reportButton } from './history-view.js';
import { partRatingHTML } from './oral-result.js';
import { WARMUP_NAME } from './sections.js';

export const examHistory = {
  async startTargetCoaching(target) {
    if (!target?.id || !target.corrected_text) return;
    if (this.isExamRunning) this.stopExam();
    this.coachingPreviousMode = this.activeMode;
    this.setMode('teacher');
    this.whoStarts = 'mira';
    await this.startExam({ guidedTarget: target });
  },

  toggleHistory(forceOpen = false) {
    this.setView(forceOpen || !this.isHistoryOpen ? 'history' : 'practice');
  },

  // `open` ({ examId, part } or { roundId }) shows one conversation instead of the list.
  async loadAndRenderHistory(filter = this.historyFilter, open = null) {
    if (!this.historyContainer) return;
    this.historyFilter = filter;
    this.historyOpen = open;
    const request = ++this.historyRequest;
    this.historyContainer.innerHTML = '<p class="history-loading" role="status">Dein Verlauf wird geladen …</p>';
    let reports = [];
    this.historyError = '';
    try {
      const response = await fetch(`/api/mira/exam/history?level=${encodeURIComponent(this.level)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const list = await response.json();
      if (Array.isArray(list)) reports = list;
    } catch (error) {
      console.warn('[MiraB1Exam] Loading the reports failed:', error);
      this.historyError = 'Die Auswertungen konnten gerade nicht geladen werden.';
    }
    await this.loadOralExams();
    if (request !== this.historyRequest) return;
    this.historyReports = reports;
    await this.renderHistory();
  },

  historyModel(filter) {
    const rounds = this.practiceSessions
      .filter(session => this.isListedRound(session) && this.sessionLevel(session) === this.level);
    return buildHistory({ rounds, records: this.oralExams, reports: this.historyReports, level: this.level, filter });
  },

  async renderHistory() {
    if (this.historyOpen) return this.showHistoryDetail();
    const { items, stats } = this.historyModel(this.historyFilter);
    const notices = [
      this.serverHistoryAvailable === false
        ? '⚠️ Der Server-Verlauf ist gerade nicht erreichbar. Neue Runden bleiben in diesem Browser gespeichert und werden nachgereicht.' : '',
      this.historyError,
    ].filter(Boolean);
    this.historyContainer.innerHTML = historyListHTML({
      items, stats, notices, filter: this.historyFilter, level: this.level,
      helpers: {
        names: round => this.teilName(round.teil, round.topicId),
        count: round => this.sessionTurnCount(round),
        localOnly: round => !round.legacy && !this.isSessionSynced(round) && this.serverHistoryAvailable !== null,
      },
    });
  },

  openHistory(open) {
    this.historyOpen = open;
    return this.renderHistory();
  },

  async showHistoryDetail() {
    const open = this.historyOpen;
    const exam = open.examId ? this.historyModel('exam').exams.find(item => item.id === open.examId) : null;
    const part = exam ? open.part ?? [0, 1, 2, 3].find(n => (n ? exam.parts[n] : exam.record?.warmup?.length)) ?? 0 : null;
    const round = exam ? exam.parts[part] : this.practiceSessions.find(session => session.id === open.roundId);
    if (!exam && !round) {
      this.historyOpen = null;
      return this.renderHistory();
    }
    this.renderHistoryDetail(exam, part, round);
    if (!round || Array.isArray(round.turns)) return undefined;
    try {
      await this.loadPracticeSessionTurns(round); // older rounds are fetched when opened
    } catch (error) {
      console.warn('[MiraB1Exam] Loading a conversation failed:', error);
      if (this.historyOpen === open) this.renderHistoryDetail(exam, part, round, true);
      return undefined;
    }
    if (this.historyOpen === open) this.renderHistoryDetail(exam, part, round);
    return undefined;
  },

  renderHistoryDetail(exam, part, round, failed = false) {
    const teil = exam ? part : round.teil;
    const warmup = exam && !part;
    const rating = exam?.record?.result?.parts.find(item => item.teil === teil && item.spoke);
    const report = !exam && round.reportId
      ? this.historyReports.find(item => item.id === round.reportId) || { id: round.reportId } : null;
    const turns = warmup ? exam.record?.warmup || [] : round ? round.turns : [];
    const conversation = failed
      ? '<p class="history-loading" role="alert">Dieses Gespräch konnte gerade nicht geladen werden. <button type="button" class="btn-exam-action btn-exam-secondary" data-action="retry">Erneut versuchen</button></p>'
      : conversationHTML(turns, {
        author: turn => this.turnAuthor(turn, round || { mode: 'partner' }),
        marks: turn => this.tafelMarkHTML(turn, round),
      });
    this.historyContainer.innerHTML = detailHTML({
      part: teil,
      title: warmup ? WARMUP_NAME : this.teilName(teil, round?.topicId) || `Teil ${teil}`,
      topic: round?.topicTitle,
      startedAt: round?.startedAt || exam?.startedAt,
      tabs: exam ? examTabsHTML(exam, part, item => this.sessionTurnCount(item)) : '',
      rating: rating ? `<div class="history-rating">${partRatingHTML(rating)}</div>` : '',
      actions: reportButton(report),
      conversation,
    });
  },

  handleHistoryClick(event) {
    const mark = event.target.closest?.('.tafel-mark');
    if (mark) {
      this.app.openTafelAt?.(mark.dataset.tafelId);
      return undefined;
    }
    const button = event.target.closest?.('[data-action]');
    if (!button || button.disabled) return undefined;
    const { action, id, part, filter } = button.dataset;
    if (action === 'report') return this.openHistoryReport(id, button);
    if (action === 'retry') return this.renderHistory();
    if (action === 'open-round') return this.openHistory({ roundId: id });
    if (action === 'open-exam') return this.openHistory({ examId: id, part: Number(part) });
    if (action === 'filter') this.historyFilter = Number(filter) || filter;
    return this.openHistory(null);
  },

  async openHistoryReport(id, button) {
    button.disabled = true;
    try {
      const response = await fetch(`/api/mira/exam/history/${encodeURIComponent(id)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      this.renderScorecard(await response.json());
    } catch (error) {
      console.warn('[MiraB1Exam] Loading a report failed:', error);
      button.textContent = 'Nicht geladen · Erneut versuchen';
    } finally {
      button.disabled = false;
    }
  },
};
