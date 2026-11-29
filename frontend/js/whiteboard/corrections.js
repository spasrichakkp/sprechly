/* Learner-correction cards and the sentence focus view of one correction. */
import { escapeHTML as escapeHtml } from '../shared/html.js';
import { ITEM_SIZES } from './geometry.js';
import { findChangedSentenceTokens, identifyVerbFrame, renderDiffTokens, splitSentenceTokens } from './sentence-analysis.js';
import { buildLearnerCorrectionMarkup } from './correction-markup.js';
import { openFixPracticeDialog } from '../shared/fix-practice-dialog.js';
import { TAFEL_PRACTICE_NOTE, tasksFromTafelCorrection } from '../shared/practice-tasks.js';

export const boardCorrections = {
  /* The learner's own sentence on the board. A "fix" card is marked up like a teacher
     would — red pen through the wrong word, the fix handwritten above it, a highlighter
     over the corrected sentence and a short note per fix. A "rewrite" card shows the
     sentence and the better way to say it. */
  drawLearnerCorrection(correction, { animate = true } = {}) {
    const id = correction.id || `learner-correction-${Date.now()}`;
    document.getElementById(id)?.remove();
    const data = {
      kind: correction.kind === 'rewrite' ? 'rewrite' : 'fix',
      original: correction.original || '',
      corrected: correction.corrected || '',
      fixes: Array.isArray(correction.fixes) ? correction.fixes : [],
      sentence_structure: correction.sentence_structure || '', // older cards only
      tip: correction.tip || '',
      turn_id: correction.turn_id
    };
    const hasPosition = value => value !== null && value !== undefined && Number.isFinite(Number(value));
    if (hasPosition(correction.x) && hasPosition(correction.y)) {
      data.x = Number(correction.x);
      data.y = Number(correction.y);
    } else {
      const pos = this.findAvailablePosition('learner_correction', ITEM_SIZES.learner_correction.w,
        ITEM_SIZES.learner_correction.h, this.occupiedRects(id));
      data.x = pos.x;
      data.y = pos.y;
    }

    const card = document.createElement('article');
    card.className = `wb-item wb-learner-correction ${animate ? 'is-animating' : 'is-static'}`;
    card.id = id;
    card.style.left = `${data.x}px`;
    card.style.top = `${data.y}px`;
    card.innerHTML = buildLearnerCorrectionMarkup(data);
    this.itemsLayer.appendChild(card);
    this.items.set(id, { id, item_type: 'learner_correction', data });
    this.updateEmptyHint();
    this.scheduleSessionsRefresh();
    // Reserve the real handwriting width so neighbouring fixes never overlap.
    const fitHandwriting = () => card.querySelectorAll('.lc-wrong').forEach(wrong => {
      const written = wrong.querySelector('.lc-handwrite');
      if (written?.scrollWidth) wrong.style.minWidth = `${written.scrollWidth + 6}px`;
    });
    fitHandwriting();
    document.fonts?.ready?.then(fitHandwriting);

    this.makeItemDraggable(card, id, (x, y) => {
      data.x = x;
      data.y = y;
      this.saveItemBackend(id, 'learner_correction', { ...data, created_by: 'mira' });
    });
    card.querySelector('.wb-btn-practice')?.addEventListener('click', event => {
      event.stopPropagation();
      openFixPracticeDialog(tasksFromTafelCorrection(data), {
        title: 'Wie ist es richtig?',
        summaryNote: TAFEL_PRACTICE_NOTE
      });
    });
    card.querySelector('.wb-btn-delete')?.addEventListener('click', () => {
      card.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
    });

    if (animate) {
      const fixCount = Math.max(1, data.fixes.length);
      const totalMs = (fixCount * 1.1 + 2.2) * 1000;
      this.smoothPanTo(data.x + 180, data.y + 60);
      if (this.teacherCursor) {
        this.teacherCursor.style.display = 'flex';
        this.teacherCursor.style.left = `${data.x + 40}px`;
        this.teacherCursor.style.top = `${data.y + 70}px`;
        this.teacherStatus.textContent = data.kind === 'rewrite'
          ? '✏️ Mira sagt deinen Satz besser…'
          : '✏️ Mira korrigiert deinen Satz…';
      }
      setTimeout(() => {
        card.classList.replace('is-animating', 'is-static');
        if (this.teacherCursor) this.teacherCursor.style.display = 'none';
      }, totalMs);
    }
    return card;
  },

  showCorrection(correction) {
    const data = {
      original_text: correction.original_text || correction.original || '',
      corrected_text: correction.corrected_text || correction.corrected || correction.corrected_example || '',
      explanation: correction.explanation || correction.reason || '',
      category: correction.category || correction.error_category || 'Grammatik',
      source: correction.source || 'Mündliche Prüfung',
      created_by: 'student'
    };
    const id = `sentence-focus-${this.viewSessionId}`;
    this.renderSentenceFocus(id, data);
    this.saveItemBackend(id, 'sentence_correction', data);
  },

  renderSentenceFocus(id, data) {
    if (!this.sentenceFocus) return;
    const original = String(data.original_text || '');
    const corrected = String(data.corrected_text || '');
    const originalTokens = splitSentenceTokens(original);
    const correctedTokens = splitSentenceTokens(corrected);
    const changed = findChangedSentenceTokens(originalTokens, correctedTokens);
    const frame = identifyVerbFrame(corrected);

    this.sentenceFocus.innerHTML = `
      <div class="wb-focus-header">
        <div>
          <span class="wb-focus-eyebrow">${escapeHtml(data.source || 'Miras Tafel')} · SATZ IM FOKUS</span>
          <h3>${escapeHtml(data.category || 'Dein Lernpunkt')}</h3>
        </div>
        <button class="wb-item-btn wb-focus-close" type="button" title="Satzbild schließen" aria-label="Satzbild schließen">✕</button>
      </div>
      <div class="wb-focus-comparison">
        <section class="wb-focus-sentence is-original">
          <div class="wb-focus-label"><span>01</span> Dein Satz</div>
          <p>${renderDiffTokens(originalTokens, changed.original, 'is-changed')}</p>
        </section>
        <div class="wb-focus-transition" aria-hidden="true"><span>↓</span></div>
        <section class="wb-focus-sentence is-corrected">
          <div class="wb-focus-label"><span>02</span> Miras Korrektur</div>
          <p>${renderDiffTokens(correctedTokens, changed.corrected, 'is-improved')}</p>
        </section>
      </div>
      <section class="wb-focus-structure">
        <h4>So hängt der Satz zusammen</h4>
        ${frame ? `
          <div class="wb-clause-map">
            <div class="wb-clause-bridge" aria-hidden="true"></div>
            <div class="wb-clause-parts">
              <div class="wb-clause-endpoint">
                <small>${escapeHtml(frame.leftLabel)}</small>
                <strong>${escapeHtml(frame.left)}</strong>
              </div>
              <div class="wb-clause-middle">
                <small>${escapeHtml(frame.middleLabel)}</small>
                <span>${escapeHtml(frame.middle || '—')}</span>
              </div>
              <div class="wb-clause-endpoint is-final">
                <small>${escapeHtml(frame.rightLabel)}</small>
                <strong>${escapeHtml(frame.right)}</strong>
              </div>
            </div>
            <p class="wb-clause-caption">${escapeHtml(frame.caption)}</p>
          </div>
        ` : `
          <div class="wb-token-flow" aria-label="Wortfolge in Miras Korrektur">
            ${correctedTokens.map((token, index) => `
              <span class="wb-flow-token ${changed.corrected.has(index) ? 'is-improved' : ''}">${escapeHtml(token)}</span>
            `).join('<span class="wb-flow-link" aria-hidden="true">→</span>')}
          </div>
          <p class="wb-focus-hint">Die farbigen Wörter zeigen, was sich geändert hat. Nutze Pfeil, Rahmen oder Stift, um weitere Verbindungen einzuzeichnen.</p>
        `}
      </section>
      ${data.explanation ? `<div class="wb-focus-explanation"><span>💡</span><p><strong>Warum?</strong> ${escapeHtml(data.explanation)}</p></div>` : ''}
    `;
    this.sentenceFocus.hidden = false;
    this.sentenceFocus.querySelector('.wb-focus-close')?.addEventListener('click', () => {
      this.sentenceFocus.hidden = true;
      this.deleteItemBackend(id);
    });
  },

  /* Opened from the dot under a sentence: move to the card and replay the correction. */
  focusLearnerCorrection(id) {
    const item = this.items.get(id);
    if (!item || item.item_type !== 'learner_correction') return false;
    const card = this.drawLearnerCorrection({ ...item.data, id }, { animate: true });
    card.classList.add('is-focused');
    setTimeout(() => card.classList.remove('is-focused'), 4000);
    return true;
  },
};
