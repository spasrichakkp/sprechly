/* The server copy of the board: loading a session's items, saving, deleting and clearing. */

export const boardSync = {
  async loadBoardItems() {
    const token = ++this.loadToken;
    const sessionId = this.viewSessionId;

    try {
      const resp = await fetch(`/api/mira/whiteboard?tafel_session_id=${encodeURIComponent(sessionId)}`);
      if (!resp.ok) return;
      const items = await resp.json();
      if (token !== this.loadToken) return; // another session was opened meanwhile

      this.itemsLayer.innerHTML = '';
      this.items.clear();
      this.sentenceFocus.hidden = true;
      this.sentenceFocus.innerHTML = '';
      this.drawingStrokes = [];
      this.drawingCtx.clearRect(0, 0, this.drawingCanvas.width, this.drawingCanvas.height);
      this.clearShapePreview();

      // The server leaves out notes older live calls generated from Mira's own replies.
      items.forEach(it => {
        if (it.item_type === 'sticky') {
          this.createStickyNote({ id: it.id, ...it.data, created_by: it.created_by }, false);
        } else if (it.item_type === 'sentence_bracket') {
          this.createSentenceBracket({ id: it.id, ...it.data, created_by: it.created_by }, false);
        } else if (it.item_type === 'sentence_correction') {
          this.renderSentenceFocus(it.id, it.data);
        } else if (it.item_type === 'learner_correction') {
          this.drawLearnerCorrection({ ...it.data, id: it.id }, { animate: false });
        } else if (it.item_type === 'drawing_path') {
          if (it.data && it.data.strokes) {
            this.drawingStrokes = it.data.strokes;
            this.redrawAllStrokes();
          }
        }
      });
      this.resolveOverlaps();
      this.updateEmptyHint();
    } catch (err) {
      console.warn('Could not load whiteboard items:', err);
    }
    this.loadSessions();
  },

  async saveItemBackend(id, itemType, data) {
    try {
      await fetch('/api/mira/whiteboard/item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: id,
          item_type: itemType,
          scenario_id: this.currentScenarioId,
          // The server keeps an existing item in the session it was created in.
          data: { tafel_session_id: this.viewSessionId, ...data },
          created_by: data.created_by || 'student'
        })
      });
    } catch (err) {
      console.warn('Failed to save whiteboard item:', err);
    }
  },

  async deleteItemBackend(id) {
    this.updateEmptyHint();
    this.scheduleSessionsRefresh();
    try {
      await fetch(`/api/mira/whiteboard/item/${encodeURIComponent(id)}`, { method: 'DELETE' });
    } catch (err) {
      console.warn('Failed to delete whiteboard item:', err);
    }
  },

  async clearBoard() {
    this.itemsLayer.innerHTML = '';
    this.items.clear();
    this.sentenceFocus.hidden = true;
    this.sentenceFocus.innerHTML = '';
    this.selectedItemId = null;
    this.drawingStrokes = [];
    this.drawingCtx.clearRect(0, 0, this.drawingCanvas.width, this.drawingCanvas.height);
    this.updateEmptyHint();
    try {
      await fetch(`/api/mira/whiteboard/clear?tafel_session_id=${encodeURIComponent(this.viewSessionId)}`, { method: 'DELETE' });
    } catch (err) {
      console.warn('Failed to clear whiteboard:', err);
    }
    this.loadSessions();
  },

  async saveDrawingLayer() {
    try {
      await fetch('/api/mira/whiteboard/item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: `drawings-${this.viewSessionId}`,
          item_type: 'drawing_path',
          scenario_id: this.currentScenarioId,
          data: { tafel_session_id: this.viewSessionId, strokes: this.drawingStrokes },
          created_by: 'student'
        })
      });
    } catch (err) {
      console.warn('Failed to save drawings:', err);
    }
  },
};
