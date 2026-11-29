/* The history record of a full exam on the server: its times and the unrated warm-up. The three
   rated parts are practice rounds that carry the exam's id; the rating is saved by the server. */

export const examRecords = {
  startOralRecord() {
    this.oralRecord = {
      id: this.full.id, startedAt: new Date().toISOString(), endedAt: null, revision: 0,
      warmup: null, parts: this.full.sessions, timer: null,
    };
  },

  queueOralRecordSync(delay = 800) {
    const record = this.oralRecord;
    if (!record) return;
    clearTimeout(record.timer);
    record.timer = setTimeout(() => void this.syncOralRecord(record), delay);
  },

  endOralRecord() {
    if (!this.oralRecord || this.oralRecord.endedAt) return;
    this.oralRecord.endedAt = new Date().toISOString();
    this.queueOralRecordSync(0);
  },

  // An exam counts once the learner said something in it; failed saves are retried.
  async syncOralRecord(record, attempt = 0) {
    const sessions = [record.warmup, ...Object.values(record.parts)].filter(Boolean);
    if (!sessions.some(session => this.hasLearnerTurn(session))) return;
    record.revision += 1;
    try {
      const response = await fetch(`/api/mira/exam/oral-exams/${encodeURIComponent(record.id)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          revision: record.revision,
          started_at: record.startedAt,
          ended_at: record.endedAt,
          warmup: this.serializeSessionForServer(record.warmup || {}).turns.slice(0, 200),
        }),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
    } catch (error) {
      console.warn('[MiraB1Exam] Saving the exam failed:', error);
      if (attempt < 5) {
        clearTimeout(record.timer);
        record.timer = setTimeout(() => void this.syncOralRecord(record, attempt + 1), Math.min(30000, 2000 * 2 ** attempt));
      }
    }
  },

  // The saved exams, newest first; the last known list stays when the server cannot be reached.
  async loadOralExams() {
    try {
      const response = await fetch('/api/mira/exam/oral-exams');
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const exams = await response.json();
      if (Array.isArray(exams)) this.oralExams = exams;
    } catch (error) {
      console.warn('[MiraB1Exam] Loading the exams failed:', error);
    }
    return this.oralExams;
  },
};
