/* Satzmaschine selection: hover a word to read it, click or drag across words to pin them
   (Shift+click extends), click the sentence number or a blueprint block for bigger ranges.
   Keyboard: one tab stop in the text, arrows move, Shift+arrows extend, Enter pins, Esc
   clears. A selection never leaves its sentence. */

import { escapeHTML } from '../shared/html.js';
import { caseInfo } from './labels.js';
import { adjacentToken, rangeIds, sentenceOf } from './model.js';

const tokenElement = target => target?.closest?.('.sm-tok') || null;

export const selection = {
  tokenFrom(target) {
    const element = tokenElement(target);
    if (!element || !this.root.contains(element)) return null;
    return this.reading?.tokens.get(Number(element.dataset.token)) || null;
  },

  selectedTokens() {
    return this.selection.map(id => this.reading.tokens.get(id)).filter(Boolean);
  },

  /* Pin a range (anchor → focus) and show it in the inspector. */
  pin(anchorId, focusId = anchorId) {
    this.anchorId = anchorId;
    this.selection = rangeIds(this.reading, anchorId, focusId);
    this.syncSelection();
    this.showSelection(this.selectedTokens());
  },

  clearSelection() {
    if (!this.reading) return;
    this.selection = [];
    this.anchorId = null;
    this.drag = null;
    this.syncSelection();
    this.hideTutor();
    const sentence = sentenceOf(this.reading, this.activeSentenceId);
    const token = this.reading.tokens.get(this.focusId) || this.reading.tokens.get(sentence?.tokenIds[0]);
    if (token) this.showFocus(token);
  },

  selectSentence(sentenceId) {
    const sentence = sentenceOf(this.reading, sentenceId);
    if (!sentence?.tokenIds.length) return;
    this.pin(sentence.tokenIds[0], sentence.tokenIds[sentence.tokenIds.length - 1]);
  },

  selectChunk(sentenceId, chunkIdx) {
    const chunk = sentenceOf(this.reading, sentenceId)?.chunks[Number(chunkIdx)];
    if (!chunk?.tokenIds.length) return;
    this.pin(chunk.tokenIds[0], chunk.tokenIds[chunk.tokenIds.length - 1]);
  },

  /* Only the words whose state changes are touched (a long text has thousands). */
  syncSelection() {
    const chosen = new Set(this.selection);
    const shown = this.shownSelection || new Set();
    const set = (id, on) => {
      const element = this.root.querySelector(`#sm-t-${id}`);
      element?.classList.toggle('is-selected', on);
      element?.setAttribute('aria-pressed', String(on));
    };
    for (const id of shown) if (!chosen.has(id)) set(id, false);
    for (const id of chosen) set(id, true);
    this.shownSelection = chosen;
  },

  /* Pointer: hover reads, press + drag marks. */
  handlePointerDown(event) {
    const token = this.tokenFrom(event.target);
    if (!token || event.button !== 0) return;
    event.preventDefault(); // no native text selection while marking
    this.moveFocus(token, { show: false });
    if (event.shiftKey && this.selection.length) {
      this.pin(this.anchorId ?? this.selection[0], token.id);
      return;
    }
    if (this.selection.length === 1 && this.selection[0] === token.id) {
      this.clearSelection();
      return;
    }
    this.drag = { anchorId: token.id, pointerId: event.pointerId };
    this.anchorId = token.id;
    this.selection = [token.id];
    this.syncSelection();
  },

  handlePointerMove(event) {
    if (this.drag && event.pointerId === this.drag.pointerId) {
      const under = this.doc.elementFromPoint?.(event.clientX, event.clientY);
      const token = this.tokenFrom(under);
      if (token) {
        const ids = rangeIds(this.reading, this.drag.anchorId, token.id);
        if (ids.length !== this.selection.length || ids[0] !== this.selection[0]) {
          this.selection = ids;
          this.syncSelection();
        }
      }
      return;
    }
    if (event.pointerType !== 'touch') this.moveHud(event);
  },

  handlePointerUp(event) {
    if (!this.drag || event.pointerId !== this.drag.pointerId) return;
    this.drag = null;
    // The far end of the dragged range is the focus (the drag may have gone left).
    const last = this.selection[this.selection.length - 1];
    this.pin(this.anchorId, last === this.anchorId ? this.selection[0] : last);
  },

  handlePointerCancel() {
    if (!this.drag) return;
    this.drag = null;
    if (this.selection.length) this.showSelection(this.selectedTokens());
  },

  handlePointerOver(event) {
    const token = this.tokenFrom(event.target);
    if (!token || this.drag) return;
    this.markChunkMates(token);
    if (event.pointerType !== 'touch') this.showHud(token, event);
    if (!this.selection.length) this.showFocus(token);
  },

  handlePointerOut(event) {
    if (!this.tokenFrom(event.target) || tokenElement(event.relatedTarget)) return;
    this.markChunkMates(null);
    this.hideHud();
  },

  markChunkMates(token) {
    for (const id of this.mateIds || []) this.root.querySelector(`#sm-t-${id}`)?.classList.remove('is-mate');
    this.mateIds = token ? [...token.chunk.tokenIds] : [];
    for (const id of this.mateIds) this.root.querySelector(`#sm-t-${id}`)?.classList.add('is-mate');
  },

  /* Keyboard inside the text: one roving tab stop. */
  handleTokenKey(event, token) {
    const tokens = this.reading.tokens;
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (step) {
      event.preventDefault();
      const next = adjacentToken(this.reading, token, step);
      if (!next) return;
      if (event.shiftKey) {
        const anchor = this.anchorId ?? token.id;
        if (next.sentence !== tokens.get(anchor)?.sentence) return;
        this.moveFocus(next, { show: false });
        this.pin(anchor, next.id);
      } else {
        this.moveFocus(next, { show: !this.selection.length });
      }
      return;
    }
    if (event.key === 'Home' || event.key === 'End') {
      event.preventDefault();
      const ids = token.sentence.tokenIds;
      this.moveFocus(tokens.get(event.key === 'Home' ? ids[0] : ids[ids.length - 1]), { show: !this.selection.length });
      return;
    }
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (this.selection.length === 1 && this.selection[0] === token.id) this.clearSelection();
      else this.pin(token.id);
    }
  },

  moveFocus(token, { show }) {
    if (!token) return;
    const previous = this.root.querySelector(`#sm-t-${this.focusId}`);
    previous?.setAttribute('tabindex', '-1');
    this.focusId = token.id;
    const element = this.root.querySelector(`#sm-t-${token.id}`);
    element?.setAttribute('tabindex', '0');
    if (element && this.doc.activeElement !== element && this.root.contains(this.doc.activeElement)) element.focus?.({ preventScroll: false });
    if (show) {
      this.showFocus(token);
      this.announce(`${token.text}: ${token.data.translation || token.chunk.translation}`);
    }
  },

  /* Floating card next to the pointer, so the eyes can stay on the line. */
  showHud(token, event) {
    const hud = this.root.querySelector('#sm-hud');
    if (!hud) return;
    const { chunk, data } = token;
    const info = caseInfo(chunk.case);
    hud.innerHTML = `
      <p class="sm-row"><strong lang="de">${escapeHTML(token.text)}</strong><span class="sm-hud-badge">${info ? `${info.mark} · ` : ''}${escapeHTML(String(chunk.role).split('(')[0].trim())}</span></p>
      <p lang="en">${escapeHTML(data.translation || chunk.translation)}${chunk.tokens.length > 1 ? ` <span class="sm-muted">· „${escapeHTML(chunk.tokens.map(item => item.text).join(' '))}“ = ${escapeHTML(chunk.translation)}</span>` : ''}</p>
      ${data.note || chunk.note ? `<p class="sm-hud-note">${escapeHTML(data.note || chunk.note)}</p>` : ''}`;
    hud.hidden = false;
    this.moveHud(event);
  },

  moveHud(event) {
    const hud = this.root.querySelector('#sm-hud');
    if (!hud || hud.hidden || typeof event?.clientX !== 'number') return;
    const pad = 16;
    const width = hud.offsetWidth || 280;
    const height = hud.offsetHeight || 90;
    const view = this.win;
    let left = event.clientX + pad;
    let top = event.clientY + pad + 6;
    if (left + width > (view.innerWidth || 1024) - 12) left = Math.max(12, event.clientX - width - pad);
    if (top + height > (view.innerHeight || 768) - 12) top = Math.max(12, event.clientY - height - pad);
    hud.style.left = `${left}px`;
    hud.style.top = `${top}px`;
  },

  hideHud() {
    const hud = this.root.querySelector('#sm-hud');
    if (hud) hud.hidden = true;
  },
};
