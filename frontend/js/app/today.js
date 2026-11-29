/* "Heute": the start page. Today's plan (talk, cards, own fixes, one exam part), the last 14
   days, the mistakes by learning area and the last exam results, from GET /api/mira/today. */
import { escapeHTML } from '../shared/html.js';
import { openFixPracticeDialog } from '../shared/fix-practice-dialog.js';
import { TAFEL_PRACTICE_NOTE, taskFromReviewCard } from '../shared/practice-tasks.js';
import {
  correctionTrend, dayDescription, dayTotal, formatRate, longDate, percent, planItems,
  shortDate, streakLabel, streakText, weekdayShort, weeklyRate
} from './today-model.js';

const TASK_ICONS = { speak: '🗣️', cards: '🗂️', fix: '✍️', exam: '📝' };
const TREND_ARROWS = { down: '↓', up: '↑', same: '→' };

function meter(value, goal, label) {
  const share = goal ? Math.min(1, value / goal) : 1;
  return `<div class="td-meter" role="meter" aria-valuemin="0" aria-valuemax="${goal}" aria-valuenow="${Math.min(value, goal)}" aria-label="${escapeHTML(label)}">
    <span style="width:${(share * 100).toFixed(1)}%"></span></div>`;
}

export const today = {
  async loadToday() {
    const pane = document.getElementById('pane-today');
    if (!pane) return;
    pane.classList.add('is-loading');
    try {
      const resp = await fetch(`/api/mira/today?tz_offset=${new Date().getTimezoneOffset()}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      this.todayData = await resp.json();
      this.renderToday(this.todayData);
    } catch (error) {
      console.warn('[MiraApp] Could not load the plan for today:', error);
      if (!this.todayData) pane.innerHTML = '<p class="td-error">Dein Plan konnte nicht geladen werden. Bitte lade die Seite neu.</p>';
    } finally {
      pane.classList.remove('is-loading');
    }
  },

  renderToday(data) {
    const pane = document.getElementById('pane-today');
    const items = planItems(data);
    this.todayItems = items;
    const done = items.filter(item => item.done).length;
    const name = this.learnerName ? ` ${escapeHTML(this.learnerName)}` : '';
    pane.innerHTML = `
      <section class="td" aria-labelledby="td-title">
        <header class="td-head">
          <div>
            <p class="td-kicker">${escapeHTML(longDate(data.date))} · ${escapeHTML(data.level)}-Training</p>
            <h2 id="td-title">Hallo${name}! Dein Plan für heute</h2>
            <p class="td-sub">${done === items.length ? 'Alles erledigt – richtig gut. 🎉' : `${done} von ${items.length} erledigt`}</p>
          </div>
          <div class="td-streak" aria-label="${escapeHTML(streakText(data.streak, data.today))}">
            <span class="td-streak-value" aria-hidden="true">${Number(data.streak) || 0}</span>
            <span class="td-streak-label" aria-hidden="true">${escapeHTML(streakLabel(data.streak, data.today))}</span>
          </div>
        </header>
        <ol class="td-plan">${items.map((item, index) => this.renderTodayTask(item, index)).join('')}</ol>
        <div class="td-columns">
          ${this.renderTodayWeek(data)}
          ${this.renderTodayAreas(data)}
        </div>
        ${this.renderTodayExam(data)}
        <p class="td-note">Dein Übungsstand aus deinen eigenen Übungen mit Mira – keine offizielle Prüfungsbewertung.</p>
      </section>
      <div class="td-tip" role="tooltip" hidden></div>`;
  },

  renderTodayTask(item, index) {
    return `
      <li class="td-task${item.done ? ' is-done' : ''}" data-task="${item.id}">
        <div class="td-task-head">
          <span class="td-task-icon" aria-hidden="true">${TASK_ICONS[item.id] || '•'}</span>
          <h3>${escapeHTML(item.title)}</h3>
          ${item.done ? '<span class="td-done"><span aria-hidden="true">✓</span> erledigt</span>' : ''}
        </div>
        <p class="td-task-detail">${escapeHTML(item.detail)}</p>
        ${item.goal ? meter(item.value, item.goal, `${item.title}: ${item.value} von ${item.goal}`) : ''}
        <div class="td-task-foot">
          <span class="td-task-count">${item.goal ? `${Math.min(item.value, item.goal)} / ${item.goal}` : ''}</span>
          ${item.button ? `<button type="button" class="td-task-btn" data-today-task="${index}">${escapeHTML(item.button)}</button>` : ''}
        </div>
      </li>`;
  },

  renderTodayWeek(data) {
    const days = data.days || [];
    const rate = weeklyRate(data.weeks);
    const week = data.weeks?.this || { turns: 0, corrections: 0 };
    const last = data.weeks?.last || { turns: 0, corrections: 0 };
    const trend = rate.trend;
    return `
      <section class="td-card td-week" aria-labelledby="td-week-title">
        <h3 id="td-week-title">Deine letzten 14 Tage</h3>
        <ol class="td-days">${days.map(day => {
          const active = dayTotal(day) > 0;
          const label = `${weekdayShort(day.date)} ${shortDate(day.date)}: ${dayDescription(day)}`;
          return `<li><button type="button" class="td-day${active ? ' is-active' : ''}${day.date === data.date ? ' is-today' : ''}" data-tip="${escapeHTML(label)}" aria-label="${escapeHTML(label)}"></button><span aria-hidden="true">${weekdayShort(day.date)}</span></li>`;
        }).join('')}</ol>
        <p class="td-legend"><span class="td-key td-key-day is-active" aria-hidden="true"></span> geübt <span class="td-key td-key-day" aria-hidden="true"></span> nicht geübt</p>
        <dl class="td-weeks">
          <div><dt>Diese Woche</dt><dd>${week.turns} Beiträge · ${week.corrections} Korrekturen</dd><dd class="td-muted">${formatRate(rate.thisRate)} Korrekturen je Beitrag</dd></div>
          <div><dt>Vorwoche</dt><dd>${last.turns} Beiträge · ${last.corrections} Korrekturen</dd><dd class="td-muted">${formatRate(rate.lastRate)} Korrekturen je Beitrag</dd></div>
        </dl>
        <p class="td-week-trend">${trend
          ? `<span class="td-trend is-${trend.direction}" aria-hidden="true">${TREND_ARROWS[trend.direction]}</span> Mira korrigiert dich ${trend.word} als in der Vorwoche.`
          : 'Für einen Vergleich brauchst du in beiden Wochen mindestens zehn Beiträge.'}</p>
      </section>`;
  },

  renderTodayAreas(data) {
    const areas = data.areas || [];
    if (!areas.length) {
      return `<section class="td-card td-areas"><h3>Deine Fehler nach Bereichen</h3><p class="td-muted">Noch keine Fehler gesammelt. Sobald Mira dich korrigiert, siehst du hier, woran du arbeitest.</p></section>`;
    }
    const largest = Math.max(...areas.map(area => area.open + area.mastered), 1);
    return `
      <section class="td-card td-areas" aria-labelledby="td-areas-title">
        <h3 id="td-areas-title">Deine Fehler nach Bereichen</h3>
        <p class="td-legend"><span class="td-key td-key-open" aria-hidden="true"></span> offen <span class="td-key td-key-mastered" aria-hidden="true"></span> gemeistert (3× hintereinander gewusst)</p>
        <ul class="td-area-list">${areas.map(area => {
          const total = area.open + area.mastered;
          const trend = correctionTrend(area.this_week, area.last_week);
          const label = `${area.label}: ${area.open} offen, ${area.mastered} gemeistert`;
          return `<li class="td-area${data.focus?.id === area.id ? ' is-focus' : ''}">
            <div class="td-area-head"><span class="td-area-name">${escapeHTML(area.label)}${data.focus?.id === area.id ? ' <span class="td-tag">Fokus heute</span>' : ''}</span>
              <span class="td-area-num">${area.open} offen · ${area.mastered} gemeistert</span></div>
            <div class="td-area-bar" role="img" aria-label="${escapeHTML(label)}" data-tip="${escapeHTML(label)}" style="width:${((total / largest) * 100).toFixed(1)}%">
              ${area.open ? `<span class="td-seg-open" style="flex:${area.open}"></span>` : ''}${area.mastered ? `<span class="td-seg-mastered" style="flex:${area.mastered}"></span>` : ''}
            </div>
            <p class="td-area-trend">${trend
              ? `Korrigiert: ${area.this_week}× diese Woche, ${area.last_week}× in der Vorwoche · <span class="td-trend is-${trend.direction}" aria-hidden="true">${TREND_ARROWS[trend.direction]}</span> ${trend.word}`
              : 'In den letzten zwei Wochen nicht korrigiert.'}</p>
          </li>`;
        }).join('')}</ul>
      </section>`;
  },

  renderTodayExam(data) {
    const parts = data.exam || [];
    const next = data.next_exam;
    const row = part => {
      const latest = part.results.at(-1);
      const isNext = next && next.kind === part.kind && next.key === part.key;
      return `<li class="td-exam-row${isNext ? ' is-next' : ''}">
        <span class="td-exam-title">${escapeHTML(part.title)}${isNext ? ' <span class="td-tag">Als Nächstes</span>' : ''}</span>
        <span class="td-spark" aria-hidden="true">${part.results.map(result => `<span class="td-spark-col" style="height:${Math.max(4, Math.round(result.ratio * 100))}%" data-tip="${escapeHTML(`${shortDate(result.date)}: ${percent(result.ratio)}`)}"></span>`).join('') || '<span class="td-muted">noch nicht geübt</span>'}</span>
        <span class="td-exam-latest">${latest ? `zuletzt ${percent(latest.ratio)}` : ''}</span>
      </li>`;
    };
    const group = (kind, title) => {
      const list = parts.filter(part => part.kind === kind);
      return list.length ? `<div class="td-exam-group"><h4>${title}</h4><ul>${list.map(row).join('')}</ul></div>` : '';
    };
    const tableRows = parts.flatMap(part => part.results.map(result =>
      `<tr><td>${escapeHTML(part.title)}</td><td>${escapeHTML(shortDate(result.date))}</td><td>${percent(result.ratio)}</td></tr>`)).join('');
    return `
      <section class="td-card td-exam" aria-labelledby="td-exam-title">
        <h3 id="td-exam-title">Deine Prüfungsteile · ${escapeHTML(data.level)}</h3>
        <p class="td-muted">Die letzten fünf Ergebnisse je Teil, älteste links. Ein Teil ohne Antworten zählt nicht.</p>
        <div class="td-exam-groups">
          ${group('oral', 'Mündliche Prüfung')}
          ${group('written', 'Schriftliche Prüfung')}
        </div>
        ${tableRows ? `<details class="td-table"><summary>Alle Ergebnisse als Tabelle</summary>
          <table><thead><tr><th>Teil</th><th>Datum</th><th>Ergebnis</th></tr></thead><tbody>${tableRows}</tbody></table></details>` : ''}
      </section>`;
  },

  bindTodayEvents() {
    const pane = document.getElementById('pane-today');
    if (!pane) return;
    pane.addEventListener('click', event => {
      const button = event.target.closest('[data-today-task]');
      const item = button && this.todayItems?.[Number(button.dataset.todayTask)];
      if (item) void this.runTodayTask(item);
    });
    const showTip = target => {
      const tip = pane.querySelector('.td-tip');
      if (!tip) return;
      if (!target) { tip.hidden = true; return; }
      tip.textContent = target.dataset.tip;
      tip.hidden = false;
      const box = target.getBoundingClientRect();
      const host = pane.getBoundingClientRect();
      tip.style.left = `${Math.max(8, Math.min(box.left - host.left + box.width / 2 - tip.offsetWidth / 2, host.width - tip.offsetWidth - 8))}px`;
      tip.style.top = `${box.top - host.top - tip.offsetHeight - 8 + pane.scrollTop}px`;
    };
    pane.addEventListener('pointerover', event => showTip(event.target.closest('[data-tip]')));
    pane.addEventListener('pointerleave', () => showTip(null));
    pane.addEventListener('focusin', event => showTip(event.target.closest('[data-tip]')));
    pane.addEventListener('focusout', () => showTip(null));
  },

  async runTodayTask(item) {
    const { action } = item;
    if (action.type === 'tab') {
      this.switchTab(action.tab);
    } else if (action.type === 'practice') {
      const data = this.todayData;
      const tasks = (data?.focus?.practice || []).slice(0, data.goals.fixes).map(taskFromReviewCard).filter(Boolean);
      openFixPracticeDialog(tasks, {
        title: `Fokus: ${data.focus.label}`,
        summaryNote: TAFEL_PRACTICE_NOTE,
        speak: text => this.speech.speakTextDirect(text, 0.85),
        canDictate: () => !this.live?.active && !this.live?.connecting,
        onClose: () => void this.loadToday()
      });
    } else if (action.type === 'exam' && action.kind === 'oral') {
      if (this.switchTab('b1-exam') === false) return;
      this.exam?.setView?.('practice');
      this.exam?.switchTeil?.(Number(action.key));
    } else if (action.type === 'exam') {
      // A practice Teil is generated on the learner's key: show its tile, the learner starts it.
      if (this.switchTab('mock-exam') === false) return;
      for (let i = 0; i < 30; i++) {
        const tile = document.querySelector(`#pane-mock-exam [data-action="start-practice"][data-section="${action.key}"]`);
        if (tile) {
          tile.scrollIntoView({ block: 'center', behavior: 'smooth' });
          tile.classList.add('td-suggested');
          tile.focus({ preventScroll: true });
          setTimeout(() => tile.classList.remove('td-suggested'), 4000);
          return;
        }
        await new Promise(resolve => setTimeout(resolve, 100));
      }
    }
  },
};
