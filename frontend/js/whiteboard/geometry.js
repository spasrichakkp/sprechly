/* Board geometry: card sizes and overlap tests for the collision-free layout. */

// Estimated sizes while the board is hidden (matching the CSS widths).
export const ITEM_SIZES = {
  learner_correction: { w: 620, h: 260 },
  sentence_bracket: { w: 580, h: 280 },
  sticky: { w: 230, h: 190 }
};
export const ITEM_GAP = 28;
export const NOTE_AREA_X = 740; // notes start right of the correction column (x 80, 620 wide)

export function rectsOverlap(a, b, margin = 12) {
  return a.x < b.x + b.w + margin && b.x < a.x + a.w + margin
    && a.y < b.y + b.h + margin && b.y < a.y + a.h + margin;
}
