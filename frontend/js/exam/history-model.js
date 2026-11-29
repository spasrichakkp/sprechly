/* What the history lists: full exams with their parts, single practice rounds and older reports.
   Pure functions; `rounds` are the listed rounds of one level. */

const newestFirst = (a, b) => String(b.startedAt || '').localeCompare(String(a.startedAt || ''));
const hasLearnerTurn = turns => (turns || []).some(turn => turn.role === 'user' && String(turn.content || '').trim());
// Server times are UTC without a zone.
const utcTime = value => (value ? `${String(value).replace(/Z$/, '')}Z` : null);

// A full exam from its record and the rounds that carry its id; either may be missing.
function examItems(rounds, records) {
  const exams = new Map();
  const exam = id => {
    if (!exams.has(id)) exams.set(id, { kind: 'exam', id, record: null, parts: {} });
    return exams.get(id);
  };
  rounds.filter(round => round.examId).forEach(round => { exam(round.examId).parts[round.teil] = round; });
  records.filter(record => exams.has(record.id) || record.result || hasLearnerTurn(record.warmup))
    .forEach(record => { exam(record.id).record = record; });
  return [...exams.values()].map(item => ({
    ...item,
    startedAt: utcTime(item.record?.started_at) || Object.values(item.parts).map(part => part.startedAt).sort()[0] || null,
  }));
}

export function buildHistory({ rounds, records, reports, level, filter = 'all' }) {
  const exams = examItems(rounds, level === 'B2' ? records : []);
  const byReport = new Map(reports.map(report => [report.id, report]));
  const single = rounds.filter(round => !round.examId).map(round => ({
    kind: 'round', id: round.id, round, report: byReport.get(round.reportId) || null, startedAt: round.startedAt,
  }));
  const linked = new Set(rounds.map(round => round.reportId).filter(Boolean));
  const loose = reports.filter(report => !linked.has(report.id))
    .map(report => ({ kind: 'report', id: report.id, report, startedAt: utcTime(report.created_at) }));
  const scored = reports.filter(report => report.assessment_source !== 'limited')
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
  const rated = exams.map(exam => exam.record?.result?.points).filter(Number.isFinite);
  const stats = {
    exams: exams.length,
    rounds: rounds.filter(round => !round.legacy).length,
    bestExam: rated.length ? Math.max(...rated) : null,
    lastReport: scored[0] || null,
  };
  let items;
  if (filter === 'exam') items = exams;
  else if (filter === 'all') items = [...exams, ...single, ...loose];
  else {
    const parts = exams.filter(exam => exam.parts[filter])
      .map(exam => ({ kind: 'part', id: exam.id, round: exam.parts[filter], startedAt: exam.parts[filter].startedAt }));
    items = [...parts, ...single.filter(item => item.round.teil === filter),
      ...loose.filter(item => item.report.teil === filter)];
  }
  return { items: items.sort(newestFirst), exams, stats };
}
