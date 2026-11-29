/* The "Heute" page from GET /api/mira/today, without the DOM: the plan items with their
   progress, the trend words and the labels of days and results. Pure functions. */

const WEEKDAYS = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const WEEKDAYS_LONG = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag'];
const MONTHS = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];

/** A day from the server ("2026-10-24") as a local calendar date. */
function parseDay(value) {
  const [year, month, day] = String(value).split('-').map(Number);
  return new Date(year, (month || 1) - 1, day || 1);
}

export function weekdayShort(value) {
  return WEEKDAYS[parseDay(value).getDay()];
}

export function longDate(value) {
  const day = parseDay(value);
  return `${WEEKDAYS_LONG[day.getDay()]}, ${day.getDate()}. ${MONTHS[day.getMonth()]}`;
}

export function shortDate(value) {
  const day = parseDay(value);
  return `${day.getDate()}.${day.getMonth() + 1}.`;
}

export const percent = ratio => `${Math.round(Math.max(0, Math.min(1, Number(ratio) || 0)) * 100)} %`;
const plural = (count, one, many) => `${count} ${count === 1 ? one : many}`;

/** The four things to do today, each { id, title, detail, value, goal, done, button, action }. */
export function planItems(data) {
  const today = data.today || {};
  const goals = data.goals || { cards: 20, turns: 20, fixes: 5 };
  const items = [];

  const turns = today.turns || 0;
  items.push({
    id: 'speak', title: 'Mit Mira sprechen', value: turns, goal: goals.turns, done: turns >= goals.turns,
    detail: turns >= goals.turns
      ? `${plural(turns, 'Beitrag', 'Beiträge')} im Gespräch – stark!`
      : `${turns} von ${goals.turns} Beiträgen im Gespräch`,
    button: 'Gespräch starten', action: { type: 'tab', tab: 'conversation' }
  });

  const reviewed = today.cards || 0;
  const cardGoal = Math.min(goals.cards, reviewed + (data.cards_due || 0));
  items.push({
    id: 'cards', title: 'Karten wiederholen', value: reviewed, goal: cardGoal, done: reviewed >= cardGoal,
    detail: cardGoal === 0
      ? 'Heute ist keine Karte fällig.'
      : `${reviewed} von ${cardGoal} Karten${data.cards_due > cardGoal - reviewed ? ` · ${data.cards_due} fällig` : ''}`,
    button: 'Karten üben', action: { type: 'tab', tab: 'srs' }
  });

  const fixes = today.fixes || 0;
  const focus = data.focus;
  items.push({
    id: 'fix', title: 'Fehler selbst korrigieren', value: fixes, goal: goals.fixes, done: fixes >= goals.fixes,
    detail: focus
      ? `Fokus: ${focus.label} · ${plural(focus.open, 'offener Fehler', 'offene Fehler')}`
      : 'Noch keine offenen Fehler – sprich mit Mira, sie sammelt sie für dich.',
    button: focus?.practice?.length ? `${Math.min(goals.fixes, focus.practice.length)} Fehler üben` : null,
    action: { type: 'practice' }
  });

  const exam = data.next_exam;
  const practisedExam = (today.exam || 0) > 0;
  if (exam) {
    items.push({
      id: 'exam', title: exam.title, value: practisedExam ? 1 : 0, goal: 1, done: practisedExam,
      detail: practisedExam
        ? 'Heute schon einen Prüfungsteil geübt.'
        : `${exam.kind === 'oral' ? 'Mündlich' : 'Schriftlich'} · ${exam.last_ratio === null ? 'noch nie geübt' : `zuletzt ${percent(exam.last_ratio)}`}`,
      button: exam.kind === 'oral' ? 'Teil üben' : 'Schriftlich üben',
      action: { type: 'exam', kind: exam.kind, key: exam.key }
    });
  }
  return items;
}

/** "seltener" / "häufiger" / "gleich oft" for corrections in an area, or null without data. */
export function correctionTrend(thisWeek, lastWeek) {
  if (!thisWeek && !lastWeek) return null;
  if (thisWeek < lastWeek) return { word: 'seltener', direction: 'down' };
  if (thisWeek > lastWeek) return { word: 'häufiger', direction: 'up' };
  return { word: 'gleich oft', direction: 'same' };
}

/** Corrections per turn this and last week, compared only when both weeks had enough talk. */
export const MIN_TURNS_FOR_RATE = 10;
export function weeklyRate(weeks = {}) {
  const rate = week => (week?.turns ? week.corrections / week.turns : null);
  const thisRate = rate(weeks.this);
  const lastRate = rate(weeks.last);
  const comparable = (weeks.this?.turns || 0) >= MIN_TURNS_FOR_RATE && (weeks.last?.turns || 0) >= MIN_TURNS_FOR_RATE;
  return { thisRate, lastRate, comparable, trend: comparable ? correctionTrend(thisRate, lastRate) : null };
}

export const formatRate = rate => (rate === null ? '–' : rate.toLocaleString('de-DE', { maximumFractionDigits: 1, minimumFractionDigits: 1 }));

export function dayTotal(day) {
  return (day.turns || 0) + (day.cards || 0) + (day.fixes || 0) + (day.exam || 0);
}

export function dayDescription(day) {
  const parts = [];
  if (day.turns) parts.push(plural(day.turns, 'Beitrag', 'Beiträge'));
  if (day.cards) parts.push(plural(day.cards, 'Karte', 'Karten'));
  if (day.fixes) parts.push(plural(day.fixes, 'Fehler korrigiert', 'Fehler korrigiert'));
  if (day.exam) parts.push(plural(day.exam, 'Prüfungsteil', 'Prüfungsteile'));
  return parts.length ? parts.join(' · ') : 'nicht geübt';
}

/** The words beside the streak number: "Tage in Folge", "… – heute noch üben". */
export function streakLabel(streak, today) {
  if (!streak) return 'Starte heute deine Serie.';
  const days = `${streak === 1 ? 'Tag' : 'Tage'} in Folge`;
  return dayTotal(today || {}) > 0 ? days : `${days} – heute noch üben`;
}

/** The whole streak as one sentence (for screen readers). */
export function streakText(streak, today) {
  return streak ? `${streak} ${streakLabel(streak, today)}` : streakLabel(streak, today);
}
