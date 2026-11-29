/* The parts of the oral exam and who acts in them: names, icons and the step-by-step instructions. */
import { escapeHTML } from '../shared/html.js';
import { icon } from './icons.js';

// 0 is the warm-up of the full exam, 4 its end.
export const SECTIONS = {
  0: { icon: 'hello', label: 'Kennenlernen' },
  1: { icon: 'story', label: 'Teil 1' },
  2: { icon: 'scale', label: 'Teil 2' },
  3: { icon: 'plan', label: 'Teil 3' },
  4: { icon: 'trophy', label: 'Ende' },
};

export const WARMUP_NAME = 'Einander kennenlernen';
export const FULL_PART_NAMES = { 1: 'Über Erfahrungen sprechen', 2: 'Diskussion', 3: 'Gemeinsam etwas planen' };
export const WARMUP_BRIEFING = [
  { who: 'du', text: 'Stell dich Mira kurz vor: Interessen, Beruf oder warum du Deutsch lernst.' },
  { who: 'mira', text: 'Mira stellt sich vor und fragt dich etwas. Antworte kurz. Dieser Teil wird nicht bewertet.' },
];

const ACTORS = {
  du: { icon: 'mic', label: 'Du' },
  mira: { icon: 'chat', label: 'Mira' },
  beide: { icon: 'people', label: 'Ihr beide' },
};

// "Teil 2: Diskussion" → "Diskussion"
export const partName = title => String(title || '').replace(/^Teil \d:\s*/, '');

export const sectionBadge = part => `<span class="ex-badge" data-part="${Number(part)}">${icon(SECTIONS[part]?.icon)}</span>`;

// The numbered "So läuft's" steps of a part, each with who acts.
export function briefingHTML(steps) {
  if (!steps?.length) return '';
  return `<ol class="exam-steps">${steps.map(step => {
    const actor = ACTORS[step.who] || ACTORS.beide;
    return `<li data-who="${escapeHTML(step.who)}"><span class="exam-step-icon">${icon(actor.icon)}</span>
      <div><strong>${actor.label}</strong><p>${escapeHTML(step.text)}</p></div></li>`;
  }).join('')}</ol>`;
}
