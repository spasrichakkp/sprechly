/* The rating of a full exam, shown after it and again in the history. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';
import { FULL_PART_NAMES, sectionBadge } from './sections.js';

const VERDICTS = {
  passed: 'Bestanden – auch ohne die Punkte für die Aussprache',
  failed: 'Noch nicht bestanden',
  open: 'Offen – das Ergebnis hängt von deiner Aussprache ab',
};
const VERDICT_ICONS = { passed: 'trophy', failed: 'chart', open: 'ear' };

export const pointsRange = result => result.points_possible > result.points
  ? `${Number(result.points)}–${Number(result.points_possible)}` : `${Number(result.points)}`;

// One Teil: its points and the grade and comment for each criterion.
export function partRatingHTML(part) {
  return `
    <section class="exam-rating" data-part="${Number(part.teil)}">
      <h4>${sectionBadge(part.teil)}<span>Teil ${Number(part.teil)} · ${FULL_PART_NAMES[part.teil] || ''}</span>
        <strong>${Number(part.points)} / 21 Punkte</strong></h4>
      <meter min="0" max="21" value="${Number(part.points)}" aria-label="Punkte in Teil ${Number(part.teil)}"></meter>
      <ul class="exam-criteria">${part.criteria.map(c => `
        <li><span class="exam-grade" data-grade="${escapeHTML(c.grade)}">${escapeHTML(c.grade)}</span>
          <div><strong>${escapeHTML(c.name)}</strong> <small>${Number(c.points)} / 7</small><p>${escapeHTML(c.comment)}</p></div></li>`).join('')}
        <li><span class="exam-grade" data-grade="none">–</span>
          <div><strong>Aussprache und Intonation</strong> <small>? / 4</small><p>Aus der Mitschrift nicht bewertbar.</p></div></li>
      </ul>
    </section>`;
}

export function oralResultHTML(result) {
  const share = value => Math.min(100, Math.round((Number(value) / Number(result.max_points)) * 100));
  return `
    <div class="exam-full-result" role="status">
      <header class="exam-score" data-verdict="${escapeHTML(result.verdict)}">
        <div class="exam-score-ring" style="--got:${share(result.points)};--possible:${share(result.points_possible)}">
          <span><strong>${pointsRange(result)}</strong><small>Punkte</small></span></div>
        <div>
          <h3>${pointsRange(result)} von ${Number(result.max_points)} Punkten</h3>
          <p class="exam-verdict">${icon(VERDICT_ICONS[result.verdict] || 'chart')}<strong>${escapeHTML(VERDICTS[result.verdict] || '')}</strong></p>
          <p class="exam-full-note">Bestanden ab ${Number(result.pass_points)} Punkten. Übungsbewertung nach dem telc-Raster, keine offizielle Prüfung. Deine Sätze zum Korrigieren stehen auf der Tafel.</p>
        </div>
      </header>
      <div class="exam-ratings">${result.parts.map(partRatingHTML).join('')}</div>
    </div>`;
}
