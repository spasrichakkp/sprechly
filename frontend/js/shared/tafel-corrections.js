/* What a Tafel card holds, for the places that announce it (toast, dot, round notice).
   A "fix" card marks the mistakes in the learner's sentence; a "rewrite" card shows a
   better way to say it and lists no mistakes. */

export const isRewrite = correction => correction?.kind === 'rewrite';

export function hasTafelCard(correction) {
  if (!correction?.id) return false;
  return Boolean(isRewrite(correction) ? correction.corrected : correction.fixes?.length);
}

// A sentence end: not the dots of "z. B.", which follow single letters.
const SENTENCE_END = /(?<=[^\s.]{2}[.!?][“"]?)\s+(?=[A-ZÄÖÜ„])/;

/** The compact line under a spoken sentence: the better version and one reason sentence
    (the Tafel card keeps the full text). A word-choice reason comes first; ``more`` counts
    the other mistakes on the card. */
export function betterVersion(correction) {
  const fixes = correction.fixes || [];
  const main = fixes.find(fix => fix.category === 'vocabulary') || fixes[0];
  return {
    text: correction.corrected,
    reason: ((isRewrite(correction) ? correction.tip : main?.explanation) || '').split(SENTENCE_END)[0],
    more: Math.max(0, fixes.length - 1)
  };
}

/** "Ein Fehler", "3 Fehler", "Besser gesagt" or "3 Fehler · 2× besser gesagt". */
export function tafelSummary(corrections) {
  const fixes = corrections.reduce((sum, correction) => sum + (correction?.fixes?.length || 0), 0);
  const rewrites = corrections.filter(isRewrite).length;
  const parts = [];
  if (fixes) parts.push(fixes === 1 ? 'Ein Fehler' : `${fixes} Fehler`);
  if (rewrites) parts.push(rewrites === 1 && !fixes ? 'Besser gesagt' : `${rewrites}× besser gesagt`);
  return parts.join(' · ');
}

/** Tooltip of the dot under a sentence ("Satz") or under a turn of a practice round ("Beitrag"). */
export function tafelTip(corrections, unit) {
  const place = corrections.some(isRewrite) ? '' : ` in diesem ${unit}`;
  return `${tafelSummary(corrections) || 'Fehler'}${place} · an der Tafel ansehen`;
}
