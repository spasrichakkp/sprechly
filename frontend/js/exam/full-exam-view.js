/* The screens of the full exam: preparation, exam room and the head above the result. */
import { escapeHTML } from '../shared/html.js';
import { clock, PREP_SECONDS } from './full-exam.js';
import { icon } from './icons.js';
import { briefingHTML, FULL_PART_NAMES, sectionBadge, WARMUP_BRIEFING, WARMUP_NAME } from './sections.js';

// The people in the room, as at telc: two examiners and two candidates.
const ROOM = [
  { actor: 'examiner', icon: 'examiner', name: 'Herr Becker', role: 'Prüfer · moderiert' },
  { actor: 'assessor', icon: 'clipboard', name: 'Frau Sommer', role: 'Prüferin · bewertet' },
  { actor: 'mira', icon: 'chat', name: 'Mira', role: 'Teilnehmerin B' },
  { actor: 'du', icon: 'mic', name: 'Du', role: 'Teilnehmer/in A' },
];

export const examFullView = {
  renderFullSheet(teil) {
    const item = this.fullTask(teil);
    if (!item) return '';
    const points = (item.subpoints || []).map(point => `<li>${escapeHTML(point)}</li>`).join('');
    const picker = teil === 1 && this.full.phase === 'prep' ? `
      <label for="exam-full-topic">Dein Thema (frei wählbar)</label>
      <select id="exam-full-topic" class="task-topic-select">${this.topicOptions(this.fullTasks(1), item)}</select>
      <p>${escapeHTML(item.title)}</p>` : `<p class="exam-full-task">${escapeHTML(item.title)}</p>`;
    return `
      <section class="exam-full-sheet" data-part="${teil}">
        <header>${sectionBadge(teil)}<h4>Teil ${teil} · ${FULL_PART_NAMES[teil]}</h4></header>
        ${picker}
        ${item.situation ? `<p class="exam-full-situation">${escapeHTML(item.situation)}</p>` : ''}
        <ul>${points}</ul>
        ${this.full.phase === 'prep' ? `<details><summary>So läuft dieser Teil</summary>${briefingHTML(this.topicsData?.[teil]?.exam_briefing)}</details>` : ''}
      </section>`;
  },

  renderPreparation() {
    const left = Math.max(0, Math.round((this.full.endsAt - Date.now()) / 1000));
    return `
      <header class="exam-full-head">
        <div>${this.partRail(-1)}<h3>${icon('clipboard')} Vorbereitung</h3>
          <p>Wie in der Prüfung: Du hast alle Aufgabenblätter und 20 Minuten Zeit.</p>
          <ul class="exam-facts"><li>${icon('check')}Stichpunkte erlaubt – du nimmst sie mit</li><li>${icon('check')}Kein Wörterbuch, kein Handy</li><li>${icon('check')}Nicht ablesen</li></ul></div>
        <div class="exam-countdown" style="--left:${left / PREP_SECONDS}">
          <strong id="exam-full-prep-clock">${clock(left)}</strong><small>Minuten</small></div>
      </header>
      <div class="exam-full-sheets">${[1, 2, 3].map(teil => this.renderFullSheet(teil)).join('')}</div>
      <label class="exam-notes-label" for="exam-full-notes">Deine Notizen</label>
      <textarea id="exam-full-notes" class="exam-full-notes" rows="8" placeholder="Stichpunkte zu allen drei Teilen …">${escapeHTML(this.full.notes)}</textarea>
      <div class="exam-full-actions">
        <button type="button" class="exam-cta" data-full-enter><span class="exam-cta-icon">${icon('examiner')}</span>
          <span><strong>In den Prüfungsraum gehen</strong><small>Mikrofon bereit? Der Prüfer beginnt sofort.</small></span>${icon('chevron')}</button>
        <button type="button" class="btn-exam-action btn-exam-secondary" data-full-leave>Abbrechen</button>
      </div>`;
  },

  renderExamRoom() {
    const part = this.full.part;
    const name = part ? FULL_PART_NAMES[part] : WARMUP_NAME;
    return `
      ${this.partRail(part)}
      <ul class="exam-stage" aria-label="Wer im Prüfungsraum sitzt und wer spricht">${ROOM.map(person => `
        <li data-actor="${person.actor}"><span class="exam-avatar">${icon(person.icon)}</span>
          <strong>${person.name}</strong><small>${person.role}</small></li>`).join('')}</ul>
      <header class="exam-part-head" data-part="${part}">${sectionBadge(part)}
        <div><p>${part ? `Teil ${part} von 3` : 'Zum Aufwärmen'}</p><h3>${name}</h3></div></header>
      ${briefingHTML(part ? this.topicsData?.[part]?.exam_briefing : WARMUP_BRIEFING)}
      ${part ? this.renderFullSheet(part) : ''}
      <details class="exam-full-sheet" open><summary>Deine Notizen (nicht ablesen)</summary>
        <p class="exam-full-notes-view">${escapeHTML(this.full.notes) || '–'}</p></details>
      <div class="exam-full-actions"><button type="button" class="btn-exam-action btn-exam-secondary" data-full-leave>Simulation verlassen</button></div>`;
  },

  renderFullExam() {
    const panel = this.fullPanel;
    const container = panel?.parentElement;
    const phase = this.full?.phase || '';
    if (container?.dataset) {
      if (phase) container.dataset.full = phase;
      else delete container.dataset.full;
    }
    if (!panel) return;
    panel.hidden = !phase;
    if (!phase) { panel.innerHTML = ''; return; }
    if (phase === 'prep') panel.innerHTML = this.renderPreparation();
    else if (phase === 'exam') panel.innerHTML = this.renderExamRoom();
    else {
      panel.innerHTML = `
        ${this.partRail(4)}
        <header class="exam-full-head"><div><h3>${icon('trophy')} Prüfung beendet</h3><p>Die Bewertung steht darunter. Alle Gespräche findest du im Verlauf.</p></div>
          <div class="exam-full-actions">
            <button type="button" class="btn-exam-action btn-exam-primary" data-full-history>${icon('history')} Gespräche im Verlauf</button>
            <button type="button" class="btn-exam-action btn-exam-secondary" data-full-leave>Zurück zum Training</button>
          </div></header>`;
    }
    this.markRoomSpeaker();
    panel.querySelector?.('[data-full-enter]')?.addEventListener('click', () => void this.enterExamRoom());
    panel.querySelector?.('[data-full-leave]')?.addEventListener('click', () => this.leaveFullExam({ ask: true }));
    panel.querySelector?.('[data-full-history]')?.addEventListener('click', () => {
      const examId = this.full.id;
      this.leaveFullExam();
      this.setView('history', { examId });
    });
    panel.querySelector?.('#exam-full-notes')?.addEventListener('input', event => { this.full.notes = event.target.value; });
    panel.querySelector?.('#exam-full-topic')?.addEventListener('change', event => {
      this.full.topics[1] = event.target.value;
      this.renderFullExam();
    });
  },
};
