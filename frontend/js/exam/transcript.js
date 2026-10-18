/* The round's transcript: appending turns and rendering it with edit and drill controls. */
import { escapeHTML } from '../shared/html.js';

export const examTranscript = {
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
  },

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
        ? `${this.app?.learnerName || 'Du'} (Prüfling)`
        : (t.coached || shownSession?.guided
          ? 'Mira (Korrekturtraining)'
          : (shownSession?.mode || this.activeMode) === 'partner' ? 'Mira (Partnerin)' : 'Mira (Prüfungstrainerin)');
      const timeStr = t.timeFormatted || (t.timestamp ? new Date(t.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '');
      const tafelIds = isUser && !isEditing ? (shownSession?.tafelMarks?.[t.turn_index] || []) : [];
      const fixCount = tafelIds.reduce((sum, id) => sum + (this.app.tafelCorrections?.get(id)?.fixes?.length || 0), 0);
      const tafelTip = `${fixCount > 1 ? `${fixCount} Fehler` : fixCount === 1 ? 'Ein Fehler' : 'Fehler'} in diesem Beitrag · an der Tafel ansehen`;

      return `
        <div class="exam-turn-bubble ${t.role}" data-turn-idx="${idx}">
          <div class="turn-header-row">
            <span class="exam-turn-author">
              ${escapeHTML(author)}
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
          ${tafelIds.length ? `<button type="button" class="tafel-mark" data-tafel-id="${escapeHTML(tafelIds[0])}" data-tip="${escapeHTML(tafelTip)}" aria-label="${escapeHTML(tafelTip)}"></button>` : ''}
        </div>
      `;
    }).join('');

    this.transcriptBox.querySelectorAll('.tafel-mark').forEach(mark => {
      mark.addEventListener('click', event => {
        event.stopPropagation();
        this.app.openTafelAt?.(mark.dataset.tafelId);
      });
    });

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
  },
};
