/* What the learner sees during a call: who is speaking and the announcement of a new part. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';
import { SECTIONS, sectionBadge } from './sections.js';

export const examStage = {
  // A new part: the signal and its announcement arrive as one clip, then the examiner or Mira goes on.
  handleSection(event) {
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    this.clearStallTimer();
    this.outputDone = false;
    this.armResponseWatchdog(45000, 'Mira antwortet nicht. Die Sprachverbindung wird wiederhergestellt.');
    const section = { part: Number(event.part) || 0, title: String(event.title || '') };
    this.playPCM(event.data, { speaker: 'announcement', section });
  },

  // `cue` is the clip heard now (null: nobody). The microphone is closed during announcements.
  showSpeaker(cue) {
    const speaker = cue?.speaker || '';
    if (speaker === this.speaker) return;
    this.speaker = speaker;
    this.announcing = speaker === 'announcement';
    if (this.announcing) {
      this.showAnnouncement(cue.section);
      this.app.voice.setState('speaking');
      this.examStatusLabel.textContent = 'Ansage · Gleich geht es weiter';
    } else {
      this.hideAnnouncement();
      if (speaker === 'examiner') this.examStatusLabel.textContent = 'Der Prüfer spricht…';
      if (speaker === 'mira') this.examStatusLabel.textContent = 'Mira spricht…';
    }
    this.markRoomSpeaker();
    this.renderScriptPanel();
  },

  // Lights up who is speaking in the exam room; `du` once it is the learner's turn.
  markRoomSpeaker(speaker = this.speaker || (this.outputDone ? 'du' : '')) {
    if (this.fullPanel?.dataset) {
      this.fullPanel.dataset.speaker = speaker === 'announcement' ? 'examiner' : speaker;
    }
  },

  showAnnouncement({ part = 0, title = '' } = {}) {
    const overlay = this.announceOverlay;
    if (!overlay) return;
    const isTeil = part >= 1 && part <= 3;
    const kicker = part === 0 ? 'Die Prüfung beginnt' : part === 4 ? 'Ende der Prüfung' : 'Achtung · Neuer Prüfungsteil';
    overlay.innerHTML = `
      <div class="exam-announce-card" data-part="${Number(part)}">
        <span class="exam-announce-bell">${icon('bell')}</span>
        <p class="exam-announce-kicker">${kicker}</p>
        <h2>${isTeil ? `Teil ${Number(part)}` : escapeHTML(title)}</h2>
        ${isTeil ? `<h3>${escapeHTML(title)}</h3>` : ''}
        ${this.fullExamRunning() ? this.partRail(part) : ''}
        <p class="exam-announce-note">${icon('ear')} Hör zu. Dein Mikrofon ist kurz aus.</p>
      </div>`;
    overlay.hidden = false;
  },

  hideAnnouncement() {
    if (this.announceOverlay) this.announceOverlay.hidden = true;
  },

  // The way through the exam with the current part marked; `current` -1 marks none.
  partRail(current, parts = [0, 1, 2, 3, 4]) {
    return `<ol class="exam-rail">${parts.map(part => {
      const state = current < 0 ? 'open' : part < current ? 'done' : part === current ? 'current' : 'todo';
      const label = part === 4 ? 'Ergebnis' : SECTIONS[part].label;
      return `<li data-part="${part}" data-state="${state}"${state === 'current' ? ' aria-current="step"' : ''}>
        ${sectionBadge(part)}<span>${label}</span></li>`;
    }).join('')}</ol>`;
  },
};
