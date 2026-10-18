/* Sticky notes and the editable sentence bracket (Satzklammer) cards. */
import { escapeHTML as escapeHtml } from '../shared/html.js';

export const boardCards = {
  createStickyNote(data, saveToBackend = false) {
    const id = data.id || 'sticky-' + Math.random().toString(36).substring(2, 9);
    const existing = document.getElementById(id);
    if (existing) existing.remove();

    // Auto-calculate position if not provided or colliding
    if (data.x === undefined || data.y === undefined) {
      const pos = this.findAvailablePosition('sticky', 230, 190);
      data.x = pos.x;
      data.y = pos.y;
    }

    const note = document.createElement('div');
    note.className = 'wb-item wb-sticky';
    note.id = id;
    note.style.left = `${data.x}px`;
    note.style.top = `${data.y}px`;
    note.style.backgroundColor = data.color || '#fef08a';

    const authorBadge = data.created_by === 'mira' 
      ? '<span class="wb-author-badge mira">👩‍🏫 Mira</span>' 
      : '<span class="wb-author-badge student">👤 Du</span>';

    note.innerHTML = `
      <div class="wb-item-header">
        ${authorBadge}
        <input class="wb-sticky-title" type="text" value="${escapeHtml(data.title || 'Notiz')}" />
        <button class="wb-item-btn wb-btn-delete" title="Löschen [Entf]">✕</button>
      </div>
      <textarea class="wb-sticky-body" placeholder="Schreibe etwas...">${escapeHtml(data.text || '')}</textarea>
      <div class="wb-item-footer">
        <button class="wb-ask-mira-btn" title="Mira bitten, diesen Notiz-Inhalt zu erklären">
          <span>✨</span> Mira fragen
        </button>
      </div>
    `;

    // Make Draggable with PointerCapture
    this.makeItemDraggable(note, id, (newX, newY) => {
      data.x = newX;
      data.y = newY;
      this.saveItemBackend(id, 'sticky', data);
    });

    // Content Edit Handlers
    const titleInput = note.querySelector('.wb-sticky-title');
    const bodyText = note.querySelector('.wb-sticky-body');

    const saveChanges = () => {
      data.title = titleInput.value;
      data.text = bodyText.value;
      this.saveItemBackend(id, 'sticky', data);
    };

    titleInput.addEventListener('input', saveChanges);
    bodyText.addEventListener('input', saveChanges);

    // Delete Button
    note.querySelector('.wb-btn-delete').addEventListener('click', (e) => {
      e.stopPropagation();
      note.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
      if (this.selectedItemId === id) this.selectedItemId = null;
    });

    // Ask Mira
    note.querySelector('.wb-ask-mira-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      const content = `${titleInput.value}: ${bodyText.value}`;
      this.triggerAskMira(id, content);
    });

    this.itemsLayer.appendChild(note);
    this.items.set(id, { id, item_type: 'sticky', data });
    this.updateEmptyHint();

    if (saveToBackend) {
      this.saveItemBackend(id, 'sticky', data);
    }
    return note;
  },

  createSentenceBracket(data, saveToBackend = false) {
    const id = data.id || 'bracket-' + Math.random().toString(36).substring(2, 9);
    const existing = document.getElementById(id);
    if (existing) existing.remove();

    // Auto-calculate position to avoid overlapping!
    if (data.x === undefined || data.y === undefined) {
      const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
      data.x = pos.x;
      data.y = pos.y;
    }

    const bd = data.bracket_data || {
      vorfeld: 'Morgen',
      verb: 'fahre',
      mittelfeld: 'ich mit dem Zug',
      satzende: 'ab.'
    };

    const bracket = document.createElement('div');
    bracket.className = 'wb-item wb-bracket';
    bracket.id = id;
    bracket.style.left = `${data.x}px`;
    bracket.style.top = `${data.y}px`;

    const authorBadge = data.created_by === 'mira' 
      ? '<span class="wb-author-badge mira">👩‍🏫 Mira</span>' 
      : '<span class="wb-author-badge student">👤 Du</span>';

    bracket.innerHTML = `
      <div class="wb-item-header">
        ${authorBadge}
        <span class="wb-bracket-heading">Deutsche Satzstruktur (V2-Regel & Satzklammer)</span>
        <button class="wb-item-btn wb-btn-delete" title="Löschen [Entf]">✕</button>
      </div>
      <div class="wb-bracket-grid">
        <div class="wb-bracket-col col-vorfeld">
          <label>Vorfeld (Position 1)</label>
          <input type="text" class="bracket-input vorfeld" value="${escapeHtml(bd.vorfeld || '')}" placeholder="Subjekt / Adverbiale" />
          <small>Thema / Betonung</small>
        </div>
        <div class="wb-bracket-col col-verb" id="${id}-col-verb">
          <label>Verb (Position 2)</label>
          <input type="text" class="bracket-input verb" value="${escapeHtml(bd.verb || '')}" placeholder="Finites Verb" />
          <small>Verb-Position 2 (Herz)</small>
        </div>
        <div class="wb-bracket-col col-mittelfeld">
          <label>Mittelfeld</label>
          <input type="text" class="bracket-input mittelfeld" value="${escapeHtml(bd.mittelfeld || '')}" placeholder="Objekte / TeKaMoLo" />
          <small>Dativ vor Akkusativ</small>
        </div>
        <div class="wb-bracket-col col-satzende">
          <label>Satzende (Klammer)</label>
          <input type="text" class="bracket-input satzende" value="${escapeHtml(bd.satzende || '')}" placeholder="Präfix / Infinitiv" />
          <small>Zweite Verb-Hälfte</small>
        </div>
      </div>
      <div class="wb-item-footer">
        <button class="wb-ask-mira-btn" title="Mira bitten, diesen Satz grammatikalisch zu analysieren">
          <span>✨</span> Mira, Satz prüfen & erklären
        </button>
      </div>
    `;

    this.makeItemDraggable(bracket, id, (newX, newY) => {
      data.x = newX;
      data.y = newY;
      this.saveItemBackend(id, 'sentence_bracket', data);
    });

    // Input handlers
    const inputs = bracket.querySelectorAll('.bracket-input');
    inputs.forEach(inp => {
      inp.addEventListener('input', () => {
        data.bracket_data = {
          vorfeld: bracket.querySelector('.vorfeld').value,
          verb: bracket.querySelector('.verb').value,
          mittelfeld: bracket.querySelector('.mittelfeld').value,
          satzende: bracket.querySelector('.satzende').value
        };
        this.saveItemBackend(id, 'sentence_bracket', data);
      });
    });

    // Delete Button
    bracket.querySelector('.wb-btn-delete').addEventListener('click', (e) => {
      e.stopPropagation();
      bracket.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
      if (this.selectedItemId === id) this.selectedItemId = null;
    });

    // Ask Mira
    bracket.querySelector('.wb-ask-mira-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      const s = `${bracket.querySelector('.vorfeld').value} ${bracket.querySelector('.verb').value} ${bracket.querySelector('.mittelfeld').value} ${bracket.querySelector('.satzende').value}`.trim();
      this.triggerAskMira(id, `Prüfe bitte diesen deutschen Satz nach der Satzklammer-Regel: '${s}'`);
    });

    this.itemsLayer.appendChild(bracket);
    this.items.set(id, { id, item_type: 'sentence_bracket', data });

    if (saveToBackend) {
      this.saveItemBackend(id, 'sentence_bracket', data);
    }
    return bracket;
  },
};
