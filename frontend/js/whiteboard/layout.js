/* Collision-free placement: corrections in one column, notes in a grid beside it. */
import { ITEM_GAP, ITEM_SIZES, NOTE_AREA_X, rectsOverlap } from './geometry.js';

export const boardLayout = {
  // The rectangle an item covers: its rendered size, or a safe estimate while hidden.
  itemRect(item) {
    const element = document.getElementById(item.id);
    const size = ITEM_SIZES[item.item_type] || ITEM_SIZES.sticky;
    return {
      x: Number(item.data.x) || 0,
      y: Number(item.data.y) || 0,
      w: element?.offsetWidth || size.w,
      h: element?.offsetHeight || size.h
    };
  },

  occupiedRects(exceptId = null) {
    return [...this.items.values()].filter(item => item.id !== exceptId).map(item => this.itemRect(item));
  },

  /* Corrections and sentence brackets stack in one column on the left, each below
     everything already in that column; notes fill a grid to the right of it, so
     nothing is ever drawn on top of a correction. */
  findAvailablePosition(preferredType = 'sticky', width = 230, height = 190, occupied = this.occupiedRects()) {
    if (preferredType === 'sentence_bracket' || preferredType === 'learner_correction') {
      const x = preferredType === 'sentence_bracket' ? 120 : 80;
      const bottom = occupied
        .filter(rect => rect.x < x + width && x < rect.x + rect.w)
        .reduce((max, rect) => Math.max(max, rect.y + rect.h), 0);
      return { x, y: bottom ? bottom + ITEM_GAP : 80 };
    }
    for (let slot = 0; slot < 90; slot++) {
      const candidate = {
        x: NOTE_AREA_X + (slot % 3) * (width + 30),
        y: 80 + Math.floor(slot / 3) * (height + 30),
        w: width,
        h: height
      };
      if (!occupied.some(rect => rectsOverlap(rect, candidate))) return { x: candidate.x, y: candidate.y };
    }
    return { x: NOTE_AREA_X, y: 80 };
  },

  /* Older boards saved items on top of each other. Lay out any item that overlaps one
     drawn before it again; the stored position changes only if the learner moves it. */
  resolveOverlaps() {
    const placed = [];
    for (const item of this.items.values()) {
      const element = document.getElementById(item.id);
      let rect = this.itemRect(item);
      if (element && placed.some(other => rectsOverlap(other, rect))) {
        const pos = this.findAvailablePosition(item.item_type, rect.w, rect.h, placed);
        item.data.x = pos.x;
        item.data.y = pos.y;
        element.style.left = `${pos.x}px`;
        element.style.top = `${pos.y}px`;
        rect = this.itemRect(item);
      }
      placed.push(rect);
    }
  },

  addNewStickyAtCenter() {
    const center = this.getViewportCenter();
    const pos = this.findAvailablePosition('sticky', 230, 190);
    // Position near viewport center if empty, otherwise in available slot
    const targetX = Math.max(pos.x, center.x - 115);
    const targetY = Math.max(pos.y, center.y - 95);

    this.createStickyNote({
      id: 'sticky-' + Date.now(),
      x: targetX,
      y: targetY,
      color: this.currentColor,
      title: 'Notiz',
      text: 'Neue Notiz hier schreiben...',
      created_by: 'student'
    }, true);
  },

  addNewBracketAtAvailableSlot() {
    const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
    this.createSentenceBracket({
      id: 'bracket-' + Date.now(),
      x: pos.x,
      y: pos.y,
      bracket_data: {
        vorfeld: 'Morgen',
        verb: 'fahre',
        mittelfeld: 'ich mit dem Zug nach Berlin',
        satzende: 'ab.'
      },
      created_by: 'student'
    }, true);
  },
};
