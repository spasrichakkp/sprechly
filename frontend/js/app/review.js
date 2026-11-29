/* The mistake notebook and the review cards (SM-2 spaced repetition). A "find and fix"
   card is answered first (typed or spoken, checked against Mira's fix); the check
   suggests a rating, the learner still picks it. */
import { mountFixPractice } from '../shared/fix-practice.js';
import { suggestedGrade, taskFromReviewCard } from '../shared/practice-tasks.js';

const GRADE_LABELS = { 1: '1 Nochmals', 3: '3 Schwer', 4: '4 Gut', 5: '5 Einfach' };
const dueLabel = count => `${count} ${count === 1 ? 'Karte' : 'Karten'} fällig`;

export const review = {
  async loadSRSData() {
    try {
      const resp = await fetch('/api/mira/srs/due');
      if (!resp.ok) return;
      const data = await resp.json();
      this.dueCards = data.cards || [];
      this.srsDueCount.textContent = dueLabel(this.dueCards.length);
      this.currentCardIndex = 0;
      this.displayCurrentCard();
      this.renderMistakeNotebook(data);
    } catch (e) {
      console.warn("[MiraApp] Failed to load SRS due cards:", e);
    }
  },

  // Reload only the notebook list (e.g. after a review mastered a mistake).
  async refreshMistakeNotebook() {
    try {
      const resp = await fetch('/api/mira/srs/due');
      if (resp.ok) this.renderMistakeNotebook(await resp.json());
    } catch (e) {
      console.warn("[MiraApp] Failed to refresh the mistake notebook:", e);
    }
  },

  // A card is rated only after its answer was seen. Turning it over ends the answer box.
  setCardFlipped(flipped) {
    this.flashcardStage.classList.toggle('flipped', flipped);
    if (flipped) this.cardPractice?.reveal({ quiet: true });
    const hasCard = this.currentCardIndex < this.dueCards.length;
    document.querySelectorAll('.btn-rate').forEach(btn => { btn.disabled = !flipped || !hasCard; });
    const hint = document.getElementById('srs-rate-hint');
    // The answer box says what to do; after it, the hint carries the suggested rating.
    if (hint) hint.hidden = !hasCard || (!this.suggestedCardGrade && (flipped || Boolean(this.cardPractice)));
  },

  // Highlight the rating the answer suggests; the learner may still choose another one.
  suggestCardGrade(grade) {
    this.suggestedCardGrade = grade;
    document.querySelectorAll('.btn-rate').forEach(btn => {
      btn.classList.toggle('is-suggested', Number(btn.dataset.grade) === grade);
    });
    const hint = document.getElementById('srs-rate-hint');
    if (!hint) return;
    hint.textContent = grade
      ? `Vorschlag: ${GRADE_LABELS[grade]} – du entscheidest.`
      : 'Erst überlegen, dann die Karte umdrehen und bewerten.';
    hint.hidden = !grade && (this.flashcardStage.classList.contains('flipped') || Boolean(this.cardPractice));
    if (grade) document.querySelector(`.btn-rate[data-grade="${grade}"]`)?.focus({ preventScroll: true });
  },

  // The answer box under a "find and fix" card; other cards are only turned over.
  mountCardPractice(card) {
    this.cardPractice?.destroy();
    this.cardPractice = null;
    const box = document.getElementById('srs-answer');
    const frontHint = document.getElementById('card-front-hint');
    const task = card ? taskFromReviewCard(card) : null;
    if (frontHint) frontHint.textContent = task ? 'Schreib deine Korrektur unten – oder klick zum Umdrehen' : 'Klicken zum Umdrehen';
    if (box) box.hidden = !task;
    if (box && task) this.cardPractice = mountFixPractice(box, task, {
      showPrompt: false,
      showSolution: false,
      finalOnWrong: true,
      log: false,
      autofocus: Boolean(document.getElementById('pane-srs')?.classList.contains('active')),
      speak: text => this.speech.speakTextDirect(text, 0.85),
      canDictate: () => !this.live?.active && !this.live?.connecting,
      onChange: result => {
        if (!result.done) return;
        if (!this.flashcardStage.classList.contains('flipped')) this.setCardFlipped(true);
        this.suggestCardGrade(suggestedGrade(result));
      }
    });
    this.suggestCardGrade(null);
  },

  displayCurrentCard() {
    this.cardPractice?.destroy();
    this.cardPractice = null;
    this.suggestCardGrade(null);
    this.setCardFlipped(false);
    this.setSrsMessage('');

    if (this.dueCards.length === 0 || this.currentCardIndex >= this.dueCards.length) {
      this.cardCategory.textContent = "Fertig für heute! 🎉";
      this.cardFrontPrompt.textContent = "Keine fälligen Karten mehr. Großartige Arbeit!";
      this.cardBackAnswer.textContent = "Alle Wiederholungen für heute erledigt.";
      this.cardBackExplanation.textContent = "Komm morgen wieder oder erstelle neue Karten im Gespräch.";
      this.setCardFlipped(false);
      this.mountCardPractice(null);
      return;
    }

    const card = this.dueCards[this.currentCardIndex];
    this.mountCardPractice(card);
    const position = `Karte ${this.currentCardIndex + 1} von ${this.dueCards.length}`;
    if (card.source === 'tafel') {
      // "Find and fix" card from a live Tafel correction: the front holds the learner's
      // wrong phrase, so it gets no audio button — only the correct form is spoken.
      this.cardCategory.textContent = `${position} • Fehler korrigieren`;
      this.cardFrontPrompt.innerHTML = `Korrigiere: „${this.escapeHtml(card.word)}“`
        + (card.context ? `<span class="flashcard-context">Dein Satz: ${this.escapeHtml(card.context)}</span>` : '');
      this.cardBackAnswer.innerHTML = `${this.escapeHtml(card.definition)} <button class="btn-vocab-audio" data-word="${this.escapeHtml(card.definition)}" title="Richtige Form anhören">🔊</button>`;
      this.cardBackExplanation.textContent = card.example || '';
      return;
    }
    this.cardCategory.textContent = `${position} • Wortschatz`;
    this.cardFrontPrompt.innerHTML = `${this.escapeHtml(card.word)} <button class="btn-vocab-audio" data-word="${this.escapeHtml(card.word)}" title="Aussprache anhören">🔊</button>`;
    this.cardBackAnswer.textContent = card.definition;
    this.cardBackExplanation.textContent = card.example || "Kein Beispielsatz.";
  },

  setSrsMessage(text, tone = 'info') {
    const message = document.getElementById('srs-message');
    if (!message) return;
    message.textContent = text;
    message.dataset.tone = tone;
    message.hidden = !text;
  },

  bindSRSEvents() {
    // Flip card on click or handle audio click
    this.flashcardStage.addEventListener('click', (e) => {
      const audioBtn = e.target.closest('.btn-vocab-audio');
      if (audioBtn) {
        e.stopPropagation();
        const word = audioBtn.dataset.word;
        if (word) this.speech.speakTextDirect(word, 0.85);
        return;
      }
      this.setCardFlipped(!this.flashcardStage.classList.contains('flipped'));
    });

    // Rating buttons: 1, 3, 4, 5 (enabled once the card was turned over)
    document.querySelectorAll('.btn-rate').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        if (btn.disabled || this.srsReviewPending) return;
        if (this.dueCards.length === 0 || this.currentCardIndex >= this.dueCards.length) return;

        const grade = parseInt(btn.dataset.grade, 10);
        const card = this.dueCards[this.currentCardIndex];
        this.srsReviewPending = true;
        try {
          const resp = await fetch('/api/mira/srs/review', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ card_id: card.id, quality: grade })
          });
          if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
          const res = await resp.json();

          this.currentCardIndex++;
          this.srsDueCount.textContent = dueLabel(Math.max(0, this.dueCards.length - this.currentCardIndex));
          this.displayCurrentCard();
          if (res.mistake_mastered) {
            this.setSrsMessage(`Gemeistert: „${card.word}“ → „${card.definition}“. Dreimal hintereinander gewusst – der Fehler ist aus deinem Notizbuch abgehakt.`, 'success');
            void this.refreshMistakeNotebook();
          } else if (card.source === 'tafel') {
            void this.refreshMistakeNotebook();
          }
        } catch (err) {
          // Keep the card: the rating was not saved, so it must not count as done.
          console.error("[MiraApp] SRS review submit error:", err);
          this.setSrsMessage('Die Bewertung wurde nicht gespeichert. Bitte noch einmal versuchen.', 'error');
        } finally {
          this.srsReviewPending = false;
        }
      });
    });

    document.getElementById('mistakes-table-container')?.addEventListener('click', (e) => {
      if (!e.target.closest('[data-show-all-mistakes]')) return;
      this.showAllMistakes = true;
      this.renderMistakeNotebook(this.lastNotebook || {});
    });
  },

  mistakeCategoryLabel(category) {
    const value = String(category || '');
    const examTarget = /^(B1|B2)-Prüfung:\s*(.*)$/.exec(value);
    if (examTarget) return `${examTarget[1]} · ${examTarget[2]}`;
    return window.learnerErrorLabel?.(value) || value || 'Grammatik';
  },

  renderMistakeNotebook(data = {}) {
    const container = document.getElementById('mistakes-table-container');
    if (!container) return;
    this.lastNotebook = data;
    const mistakes = data.mistakes || [];
    const goal = data.mastery_goal || 3;
    const mastered = data.mastered_count || 0;
    const masteredNote = mastered
      ? `<p class="mistakes-summary">${mastered === 1 ? '1 Fehler' : `${mastered} Fehler`} schon gemeistert.</p>`
      : '';
    if (!mistakes.length) {
      container.innerHTML = `<div class="mistakes-empty">${mastered ? 'Alle Fehler gemeistert. 🎉' : 'Noch keine Fehler protokolliert. Sprich mit Mira, um dein Fehlernotizbuch aufzubauen!'}</div>${masteredNote}`;
      return;
    }
    const visible = this.showAllMistakes ? mistakes : mistakes.slice(0, 10);
    const progress = m => m.review_progress === null || m.review_progress === undefined
      ? '<span class="mistake-progress muted">–</span>'
      : `<span class="mistake-progress" title="Karte ${m.review_progress} von ${goal} Mal hintereinander gewusst">${m.review_progress}/${goal}</span>`;
    container.innerHTML = `
      <p class="mistakes-summary">${mistakes.length === 1 ? '1 offener Fehler' : `${mistakes.length} offene Fehler`} · gemeistert, wenn du die Karte ${goal}× hintereinander weißt.</p>
      <table class="mistakes-table">
        <thead>
          <tr><th>Kategorie</th><th>Dein Satz</th><th>Korrektur</th><th>Erklärung</th><th>Karte</th></tr>
        </thead>
        <tbody>
          ${visible.map(m => `
            <tr>
              <td class="mistake-category">${this.escapeHtml(this.mistakeCategoryLabel(m.category))}</td>
              <td class="mistake-wrong">${this.escapeHtml(m.original)}</td>
              <td class="mistake-right">${this.escapeHtml(m.corrected)}</td>
              <td class="mistake-reason">${this.escapeHtml(m.reason)}</td>
              <td>${progress(m)}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
      ${mistakes.length > visible.length ? `<button type="button" class="mistakes-show-all" data-show-all-mistakes>Alle ${mistakes.length} anzeigen</button>` : ''}
      ${masteredNote}
    `;
  },
};
