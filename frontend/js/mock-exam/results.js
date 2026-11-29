/* Schriftliche Prüfung results (Ergebnisbogen): points per skill against the telc pass mark, then
   every item with the learner's answer, the key, why, and the decisive line; the Hören
   transcripts; the Schreiben rating with criteria I–III and quoted corrections. */

import { icon } from '../exam/icons.js';
import { escapeHTML } from '../shared/html.js';
import { scoreRing } from './home-view.js';
import { SECTION_LABELS, SKILLS, formatPoints, percent, scoresBySkill, writingBonuses } from './model.js';

const TF = { r: 'richtig', f: 'falsch' };

/* The text behind an answer letter, so the review reads "c) Neue Kurse für Senioren". */
function answerText(section, number, letter) {
  if (!letter) return '–';
  const content = section.content || {};
  if (section.skill === 'hoeren') return TF[letter] || letter;
  if (letter === 'x') return 'x (keine passende Anzeige)';
  const pools = {
    lesen_1: content.headlines,
    lesen_3: content.ads?.map(ad => ({ letter: ad.letter, text: ad.title })),
    sprachbausteine_2: content.words,
    lesen_2: content.questions?.find(q => q.number === number)?.options,
    sprachbausteine_1: content.gaps?.find(g => g.number === number)?.options,
  };
  const hit = (pools[section.section] || []).find(option => option.letter === letter);
  return hit ? `${letter}) ${hit.text}` : letter;
}

function itemRows(section) {
  return (section.results || []).map(item => `
    <li class="mx-result ${item.correct ? 'is-right' : 'is-wrong'}">
      <span class="mx-result-mark" aria-label="${item.correct ? 'richtig' : 'falsch'}">${item.correct ? '✓' : '✗'}</span>
      <span class="mx-item-number">${item.number}</span>
      <div class="mx-result-body">
        <p>Deine Antwort: <strong>${escapeHTML(answerText(section, item.number, item.given))}</strong>
          ${item.correct ? '' : `· Lösung: <strong>${escapeHTML(answerText(section, item.number, item.answer))}</strong>`}</p>
        ${item.explanation ? `<p class="mx-muted">${escapeHTML(item.explanation)}</p>` : ''}
        ${item.evidence ? `<blockquote class="mx-evidence">${escapeHTML(item.evidence)}</blockquote>` : ''}
      </div>
    </li>`).join('');
}

function transcripts(section) {
  if (section.skill !== 'hoeren' || !section.content?.clips) return '';
  return `<details class="mx-transcript"><summary>Hörtexte lesen</summary>
    ${section.content.clips.map(clip => `
      <h5>${escapeHTML(clip.title)}</h5>
      ${(clip.lines || []).map(line => `<p><strong>${escapeHTML(line.speaker)}:</strong> ${escapeHTML(line.text)}</p>`).join('')}`).join('')}
  </details>`;
}

function writingReport(section) {
  const report = section.writing;
  if (!report) return '<p class="mx-muted">Kein Text abgegeben.</p>';
  const leitpunkte = section.content?.tasks?.find(task => task.letter === (section.answers?.task || 'A'))?.leitpunkte || [];
  return `
    ${report.message ? `<p class="mx-notice-inline">${escapeHTML(report.message)}</p>` : ''}
    ${report.criteria.length ? `<ul class="mx-criteria">${report.criteria.map(criterion => `
      <li><span class="mx-grade mx-grade--${escapeHTML(criterion.grade)}">${escapeHTML(criterion.grade)}</span>
        <div><strong>${escapeHTML(criterion.title || criterion.criterion)}</strong>
        ${criterion.comment ? `<p class="mx-muted">${escapeHTML(criterion.comment)}</p>` : ''}</div></li>`).join('')}${
      writingBonuses(report).map(bonus => `
      <li class="mx-bonus"><span class="mx-grade mx-grade--bonus">+1</span>
        <div><strong>Zusatzpunkt: ${escapeHTML(bonus)}</strong></div></li>`).join('')}</ul>` : ''}
    ${report.off_topic ? '<p class="mx-notice-inline">Thema verfehlt: Der Text passt nicht zur Aufgabe, daher D in allen Kriterien.</p>' : ''}
    ${leitpunkte.length && report.leitpunkte_covered.length ? `
      ${section.content?.leitpunkte_rule ? `<p class="mx-muted">${escapeHTML(section.content.leitpunkte_rule)}.</p>` : ''}
      <ul class="mx-leitpunkte mx-leitpunkte--done">${leitpunkte.map((point, index) => `
      <li class="${report.leitpunkte_covered[index] ? 'is-right' : 'is-wrong'}">${report.leitpunkte_covered[index] ? '✓' : '✗'} ${escapeHTML(point)}</li>`).join('')}${
        report.own_aspect ? '<li class="is-right">✓ Eigener Aspekt, passend zur Situation</li>' : ''}</ul>` : ''}
    ${report.summary ? `<p>${escapeHTML(report.summary)}</p>` : ''}
    ${report.corrections.length ? `<h5>Korrekturen</h5><ul class="mx-corrections">${report.corrections.map(c => `
      <li><s>${escapeHTML(c.original)}</s> → <strong>${escapeHTML(c.corrected)}</strong>
        ${c.explanation ? `<span class="mx-muted">${escapeHTML(c.explanation)}</span>` : ''}</li>`).join('')}</ul>` : ''}
    ${report.improved_version ? `<details class="mx-transcript"><summary>Verbesserte Fassung</summary>
      <p class="mx-improved">${escapeHTML(report.improved_version).replace(/\n/g, '<br>')}</p></details>` : ''}
    <p class="mx-muted">${report.word_count} Wörter</p>`;
}

export const results = {
  renderResults() {
    this.view = 'results';
    this.setExamChrome(false);
    const paper = this.paper;
    const total = paper.total_score ?? paper.sections.reduce((sum, s) => sum + (s.score || 0), 0);
    const verdict = paper.passed === true ? 'Bestanden'
      : paper.passed === false ? 'Noch nicht bestanden' : 'Schreiben nicht bewertet';
    const skills = scoresBySkill(paper).map(skill => `
      <li class="mx-skill mx-module--${skill.id}">
        <span class="mx-ico">${icon(SKILLS.find(entry => entry.id === skill.id).icon)}</span>
        <span>${escapeHTML(skill.title)}</span>
        <span class="mx-bar-track"><span class="mx-bar-fill" style="width:${percent(skill.score, skill.max)}%"></span></span>
        <span class="mx-score">${formatPoints(skill.score)} / ${formatPoints(skill.max)}</span>
      </li>`).join('');
    const wrong = section => (section.results || []).filter(item => !item.correct).length;
    const jumps = paper.sections.length > 1 ? `
      <nav class="mx-jumps" aria-label="Zu einem Prüfungsteil springen">
        ${paper.sections.map(section => `<button type="button" class="mx-jump mx-jump--${section.skill}" data-action="jump" data-section="${section.section}">
          <span>${escapeHTML(SECTION_LABELS[section.section]?.short || section.title)}</span>
          <span class="mx-score">${formatPoints(section.score || 0)}/${formatPoints(section.max_score)}</span></button>`).join('')}
      </nav>` : '';
    const anyWrong = paper.sections.some(section => wrong(section) > 0);
    const filter = anyWrong ? `
      <label class="mx-filter"><input type="checkbox" data-action="only-wrong"${this.onlyWrong ? ' checked' : ''}>
        Nur falsche Antworten zeigen</label>` : '';
    const sections = paper.sections.map(section => `
      <section class="mx-card mx-result-section mx-result-section--${section.skill}" id="mx-result-${section.section}">
        <header class="mx-result-head">
          <h3>${escapeHTML(section.title)} <span class="mx-muted">· ${escapeHTML(SECTION_LABELS[section.section]?.focus || '')}</span></h3>
          <span class="mx-score">${formatPoints(section.score || 0)} / ${formatPoints(section.max_score)}${
            section.skill !== 'schreiben' && section.results?.length ? ` <span class="mx-muted">· ${wrong(section)} falsch</span>` : ''}</span>
        </header>
        ${section.skill === 'schreiben' ? writingReport(section) : `<ol class="mx-results">${itemRows(section)}</ol>${transcripts(section)}`}
      </section>`).join('');
    this.root.innerHTML = `
      <div class="mx-results-page">
        <p class="mx-live" aria-live="polite"></p>
        <header class="mx-bar">
          <button type="button" class="mx-link" data-action="home">← Übersicht</button>
          <div class="mx-bar-title"><span class="mx-kicker">telc Deutsch ${escapeHTML(paper.level)} · Ergebnis</span>
            <strong>${paper.mode === 'full' ? 'Schriftliche Prüfung' : 'Übung'}</strong></div>
        </header>
        <section class="mx-card mx-summary" data-verdict="${paper.passed === true ? 'passed' : paper.passed === false ? 'failed' : 'open'}">
          <div class="mx-summary-head">
            ${scoreRing(total, paper.max_score, paper.passed)}
            <div>
              <h3>${verdict}</h3>
              <p class="mx-total"><strong>${formatPoints(total)}</strong> von ${formatPoints(paper.max_score)} Punkten
                <span class="mx-muted">(${percent(total, paper.max_score)} %, bestanden ab ${formatPoints(paper.pass_score)})</span></p>
            </div>
          </div>
          <div class="mx-total-track" aria-hidden="true">
            <span class="mx-total-fill${paper.passed ? ' is-pass' : ''}" style="width:${percent(total, paper.max_score)}%"></span>
            <span class="mx-pass-mark" style="left:${percent(paper.pass_score, paper.max_score)}%" data-label="${formatPoints(paper.pass_score)}" title="Bestehensgrenze"></span>
          </div>
          <ul class="mx-skills">${skills}</ul>
          ${this.downloadsHTML()}
          <p class="mx-disclaimer">Übungsergebnis von Mira (KI) nach dem telc-Punkteschema, keine offizielle telc-Bewertung.</p>
        </section>
        ${jumps}
        ${filter}
        <div class="mx-result-list${this.onlyWrong ? ' is-only-wrong' : ''}">${sections}</div>
      </div>`;
    this.announce(`Ergebnis: ${formatPoints(total)} von ${formatPoints(paper.max_score)} Punkten.`);
  },
};
