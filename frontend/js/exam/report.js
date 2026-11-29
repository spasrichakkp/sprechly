/* Evaluating a round and rendering its scorecard (criteria, line by line, level skills). */
import { escapeHTML } from '../shared/html.js';
import { openFixPracticeDialog } from '../shared/fix-practice-dialog.js';
import { taskFromReportSentence } from '../shared/practice-tasks.js';

export const examReport = {
  async evaluateExam({ automatic = false, sourceReport = null } = {}) {
    // Still in the call: end it like "Prüfung beenden" so the last sentence is saved first.
    if (this.isExamRunning) {
      this.finishPracticeSession();
      return;
    }
    const turns = sourceReport?.transcript?.length ? sourceReport.transcript
      : this.currentSession?.teil === this.activeTeil && this.currentSession.turns?.length ? this.currentSession.turns
      : this.activeTranscript.slice(this.sessionTranscriptStartIndex || 0);
    if (!turns.length || !turns.some(t => t.role === 'user' && !t.coached && !t.edited)) {
      this.hideEvaluationLoader();
      if (automatic) {
        if (this.examStatusLabel) this.examStatusLabel.textContent = 'Zeit abgelaufen · Im Transkript war noch keine auswertbare Antwort.';
      } else {
        alert(`Es liegt noch kein Schüler-Transkript für Teil ${this.activeTeil} vor. Starte das Gespräch und sprich mindestens 1–2 Sätze.`);
      }
      return;
    }

    if (this.btnEvaluate) {
      this.btnEvaluate.disabled = true;
      this.btnEvaluate.textContent = '⏳ Wird ausgewertet…';
    }
    if (this.examStatusLabel) this.examStatusLabel.textContent = 'Dein Übungsfeedback wird erstellt…';
    this.showEvaluationLoader('Mira wertet deine Runde aus …', 'Das dauert meist 10 bis 40 Sekunden. Bitte bleib auf dieser Seite.');

    try {
      const res = await fetch('/api/mira/exam/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          teil: sourceReport?.teil || this.activeTeil,
          topic_title: sourceReport?.topic_title || this.getCurrentTopicTitle(),
          transcript: turns.map((t, idx) => ({
            role: t.role,
            content: t.content,
            timestamp: t.timestamp || new Date().toISOString(),
            turn_index: t.turn_index || (idx + 1),
            edited: !!t.edited,
            coached: !!t.coached
          })),
          learner_level: this.app?.cefrLevel || this.level,
          exam_level: sourceReport?.exam_level || this.level,
          exam_mode: this.activeMode
        })
      });

      if (!res.ok) throw new Error('Auswertung fehlgeschlagen.');
      const report = await res.json();
      if (!sourceReport && this.currentSession?.teil === this.activeTeil) {
        this.currentSession.status = 'evaluated';
        this.currentSession.evaluatedAt = new Date().toISOString();
        this.currentSession.reportId = report.attempt_id || null;
        this.currentSession.report = report;
      }
      if (!sourceReport) {
        this.sessionStartsByTeil[this.activeTeil] = this.activeTranscript.length;
        this.sessionTranscriptStartIndex = this.activeTranscript.length;
      }
      this.saveTranscriptsToStorage();
      this.updatePracticeRoundCount();
      this.renderScorecard(report);
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Auswertung fertig · Siehe dein Feedback unten';

      // Refresh history if drawer is open
      if (this.isHistoryOpen) {
        void this.loadAndRenderHistory();
      }

      // Verbal summary through neural speech synthesis and voice presence
      if (report.spoken_summary_de) {
        if (this.app.speech && typeof this.app.speech.speakGerman === 'function') {
          void this.app.speech.speakGerman(report.spoken_summary_de).catch(error => {
            console.error('[MiraB1Exam] Spoken feedback failed:', error);
            this.app.voice?.setState('idle');
            if (this.examStatusLabel) this.examStatusLabel.textContent = 'Auswertung fertig · Sprachausgabe fehlgeschlagen.';
          });
        } else if (this.examStatusLabel) {
          this.examStatusLabel.textContent = 'Auswertung fertig · Sprachausgabe ist nicht verfügbar.';
        }
      }
    } catch (err) {
      console.error('[MiraB1Exam] Evaluation error:', err);
      this.showEvaluationError(err.message, !sourceReport);
      if (this.examStatusLabel) this.examStatusLabel.textContent = 'Auswertung fehlgeschlagen · Dein Transkript ist gespeichert.';
    } finally {
      if (this.btnEvaluate) {
        this.btnEvaluate.disabled = false;
        this.btnEvaluate.textContent = '🎓 Prüfung auswerten';
      }
    }
  },

  // Shown in the scorecard's place from the end of the call until the report is there.
  showEvaluationLoader(title, detail) {
    if (!this.scorecardContainer) return;
    this.currentReport = null;
    this.scorecardContainer.style.display = 'block';
    this.scorecardContainer.innerHTML = `
      <div class="exam-eval-status" role="status" aria-live="polite">
        <span class="exam-eval-spinner" aria-hidden="true"></span>
        <div><strong>${escapeHTML(title)}</strong><p>${escapeHTML(detail)}</p></div>
      </div>`;
    this.scorecardContainer.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
  },

  hideEvaluationLoader() {
    if (!this.scorecardContainer || this.currentReport) return;
    this.scorecardContainer.innerHTML = '';
    this.scorecardContainer.style.display = 'none';
  },

  showEvaluationError(message, canRetry) {
    if (!this.scorecardContainer) return;
    this.scorecardContainer.style.display = 'block';
    this.scorecardContainer.innerHTML = `
      <div class="exam-eval-status is-error" role="alert">
        <div><strong>Die Auswertung hat nicht geklappt.</strong><p>${escapeHTML(message || 'Unbekannter Fehler.')} Dein Transkript ist gespeichert.</p></div>
        ${canRetry ? '<button class="btn-exam-action btn-exam-secondary" type="button" data-retry-evaluation>Erneut auswerten</button>' : ''}
      </div>`;
    this.scorecardContainer.querySelector?.('[data-retry-evaluation]')?.addEventListener('click', () => this.evaluateExam());
  },

  renderScorecard(report) {
    if (!this.scorecardContainer) return;
    this.currentReport = report;
    this.scorecardContainer.style.display = 'block';
    const limited = report.assessment_source === 'limited' || (report.criteria_scores || []).some(c => /Offline-Fallback|Grobe Textschätzung/.test(c.feedback));
    const lines = report.line_by_line || [];
    const targets = report.learning_targets || [];
    const corrections = report.corrections || [];
    const nextSteps = report.next_session_plan || [];
    const comp = report.comparison_with_previous;
    const label = { correct: 'Das passt schon', acceptable_variation: 'Gültige Variante', needs_correction: 'Hier kannst du besser werden', unassessed: 'Erkannten Text prüfen' };
    // Sentences to improve yourself: those Mira marked as wrong, with her better version.
    const practice = [];
    const sentenceCards = lines.map((line, index) => {
      const verdict = limited && !line.improved_example ? 'unassessed' : line.verdict;
      const correction = corrections.find(c => c.original_text === line.spoken_text);
      const improved = line.improved_example || correction?.corrected_example;
      const practiceIndex = verdict === 'needs_correction' && improved
        ? practice.push(taskFromReportSentence({ spoken: line.spoken_text, improved, note: line.rubric_note, category: correction?.error_category })) - 1
        : -1;
      return `<article class="review-sentence" aria-labelledby="review-sentence-${index}">
        <header><h4 id="review-sentence-${index}">Beitrag ${Number(line.turn_index)}</h4><span class="review-tag ${escapeHTML(verdict)}">${label[verdict] || label.unassessed}</span></header>
        <div class="review-sentence-pair">
          <div><span class="review-label">So wurde es erkannt</span><p>${escapeHTML(line.spoken_text)}</p></div>
          <div class="review-improved"><span class="review-label">${verdict === 'needs_correction' ? 'So klingt dein Satz richtig' : `Miras ${this.level}-Formulierung`}</span>
            <p>${improved ? escapeHTML(improved) : 'Noch kein verlässlicher Vorschlag.'}</p>
            ${verdict === 'correct' || verdict === 'acceptable_variation' ? '<span class="review-muted">Deine Formulierung ist gültig. Die Alternative ist freiwillig.</span>' : ''}
          </div>
        </div>
        <div class="review-reason"><strong>${limited ? 'Hinweis' : 'Darauf kommt es an'}</strong><p>${escapeHTML(line.rubric_note)}</p></div>
        <div class="review-actions">
          ${practiceIndex >= 0 ? `<button class="btn-exam-action btn-exam-primary" type="button" data-practice-sentence="${practiceIndex}">✍️ Selbst verbessern</button>` : ''}
          ${improved ? `<button class="btn-exam-action btn-exam-secondary" type="button" data-listen-line="${index}">▶ Formulierung anhören</button><button class="btn-exam-action btn-exam-secondary" type="button" data-board-line="${index}">An der Tafel verstehen</button>` : ''}
          <button class="btn-exam-action btn-exam-secondary" type="button" data-review-transcript="${Number(line.turn_index)}">Das habe ich anders gesagt</button>
        </div>
      </article>`;
    }).join('');
    this.scorecardContainer.innerHTML = `
      <div class="exam-scorecard-card exam-review">
        <header class="review-header">
          <div><p class="review-eyebrow">DEIN SPRECHTRAINING · TEIL ${Number(report.teil)}</p><h2>Dein Feedback. Dein nächster Schritt.</h2><p class="review-muted">${escapeHTML(report.topic_title)}</p></div>
          <button class="btn-exam-action btn-exam-secondary" id="btn-close-scorecard" type="button">Schließen</button>
        </header>
        <div class="review-summary ${limited ? 'is-limited' : ''}">
          <div class="review-score">${limited ? '<strong>Auswertung offen</strong><span>Deine Beiträge sind gespeichert.</span>' : `<strong>${Number(report.total_score)}<small> / ${Number(report.max_score || 75)}</small></strong><span class="review-pass ${report.passed ? 'is-passed' : 'is-failed'}">${report.passed ? '✓ Bestanden' : 'Noch nicht bestanden'} · Grenze 70 %</span><span>${escapeHTML(report.grade_label)} · ${Number(report.percentage)}%</span>`}</div>
          <div><h3>${limited ? 'Die ausführliche Analyse war nicht verfügbar.' : 'Ein Übungsstand, kein Prüfungsergebnis'}</h3>
            <p>${limited ? 'Diese Rückmeldung enthält keine verlässliche Punktzahl. Prüfe den erkannten Text und lass deine Runde erneut auswerten, um konkrete Satzverbesserungen zu erhalten.' : 'Die Bewertung bezieht sich auf den erkannten Text. Aussprache, Lautstärke und Sprechpausen werden nicht bewertet. Bestanden ab 70 % (53 von 75 Punkten).'}</p>
            ${!limited && comp?.has_previous ? `<p class="review-muted">${escapeHTML(comp.summary_text || '')}</p>` : ''}
            ${limited ? '<button class="btn-exam-action btn-exam-secondary" id="btn-review-retry" type="button">Diese Runde erneut auswerten</button>' : ''}
          </div>
        </div>
        <div class="review-layout">
          <main class="review-main">
            <section class="review-section" aria-labelledby="review-sentences-title">
              <div class="review-section-heading"><div><p class="review-eyebrow">01 · VERSTEHEN & VERBESSERN</p><h3 id="review-sentences-title">Deine Sätze, Schritt für Schritt</h3></div><span class="review-muted">${lines.length} Beiträge</span>${practice.length > 1 ? `<button class="btn-exam-action btn-exam-secondary" type="button" data-practice-sentence="0">✍️ Alle ${practice.length} selbst verbessern</button>` : ''}</div>
              <p class="review-muted">Vergleiche deinen erkannten Satz mit Miras Vorschlag. Ist der Text falsch erkannt, passe zuerst das Transkript an.</p>
              <div class="review-sentences">${sentenceCards || '<p>Noch keine einzelnen Sätze ausgewertet.</p>'}</div>
            </section>
            ${corrections.length ? `<details class="review-section review-details" ${lines.length ? '' : 'open'}><summary>Grammatikhinweise & Beispiele (${corrections.length})</summary>
              ${corrections.map((c, index) => `<article class="review-sentence"><h4>${escapeHTML(c.error_category)}</h4><div class="review-sentence-pair"><div><span class="review-label">Dein Satz</span><p>${escapeHTML(c.original_text)}</p></div><div class="review-improved"><span class="review-label">Verbesserte Formulierung</span><p>${escapeHTML(c.corrected_example)}</p></div></div><p>${escapeHTML(c.explanation)}</p><button class="btn-exam-action btn-exam-secondary" type="button" data-show-exam-correction="${index}">Satz an der Tafel ansehen</button></article>`).join('')}
            </details>` : ''}
          </main>
          <aside class="review-sidebar">
            <section class="review-section review-plan"><p class="review-eyebrow">02 · WEITERÜBEN</p><h3>Dein nächster Übungsschritt</h3><ol>${nextSteps.map(step => `<li>${escapeHTML(step)}</li>`).join('') || '<li>Prüfe einen Satz, höre Miras Formulierung an und formuliere danach selbst einen neuen Satz.</li>'}</ol></section>
            <section class="review-section"><h3>Was schon klappt</h3><ul>${(report.strengths || []).map(s => `<li>${escapeHTML(s)}</li>`).join('') || '<li>Für eine verlässliche Einschätzung fehlen noch Beispiele.</li>'}</ul></section>
            <section class="review-section"><h3>Deine Lernbereiche</h3><p class="review-muted">Nur anhand des Textes · keine Aussprachebewertung</p>
              <div class="review-criteria">${(report.criteria_scores || []).map(c => {
                const assessed = !limited && c.assessed !== false && !/Aussprache/i.test(c.criterion);
                return `<article><div class="review-criterion-head"><h4>${escapeHTML(c.criterion)}</h4><strong>${assessed ? `${Number(c.score)}/${Number(c.max_score || 15)}` : 'Offen'}</strong></div>${assessed ? `<meter min="0" max="${Number(c.max_score || 15)}" value="${Number(c.score)}" aria-label="${escapeHTML(c.criterion)}"></meter>` : ''}<p>${escapeHTML(c.feedback)}</p></article>`;
              }).join('')}</div>
            </section>
          </aside>
        </div>
        ${this.renderLevelSkills(report, limited)}
        <section class="review-section"><p class="review-eyebrow">03 · FESTIGEN</p><h3>Deine offenen Lernziele (${targets.length})</h3><p class="review-muted">Nachsprechen ist der erste Schritt. Sicher wird ein Muster durch eigene Sätze in neuen Aufgaben.</p>
          <div class="review-targets">${targets.map(target => `<article class="review-sentence"><header><h4>${escapeHTML(target.category)}</h4><span class="review-tag">${escapeHTML(this.masteryStageLabel(target.mastery_stage))}</span></header><p class="review-target-text">${escapeHTML(target.corrected_text)}</p><p>${escapeHTML(target.reason)}</p><p class="review-muted">${Number(target.correct_uses || 0)} freie richtige Verwendung(en) · ${Number(target.coached_sessions || 0)} begleitete Korrekturtraining-Sitzung(en)</p><p>${escapeHTML(target.next_step || '')}</p><button class="btn-exam-action btn-exam-secondary" type="button" data-coach-target="${Number(target.id)}">Jetzt mit Mira üben</button></article>`).join('') || '<p>Hier erscheinen konkrete Lernziele, sobald Mira verlässliche Korrekturen gefunden hat.</p>'}</div>
        </section>
        ${(report.recommended_redemittel || []).length ? `<section class="review-section"><h3>Hilfreiche Formulierungen für diesen Teil</h3><ul class="review-phrases">${report.recommended_redemittel.map(r => `<li>${escapeHTML(r)}</li>`).join('')}</ul></section>` : ''}
        ${report.delivery_observations ? `<details class="review-section review-details"><summary>Sprechgewohnheiten im Transkript</summary><p>${Number(report.delivery_observations.filler_count || 0)} Füllwörter erkannt. ${escapeHTML((report.delivery_observations.english_code_switches || []).join(', '))}</p><p class="review-muted">${escapeHTML(report.delivery_observations.evidence_note || '')}</p></details>` : ''}
        ${report.overall_report ? `<details class="review-section review-details"><summary>Dein bisheriger Übungsstand</summary><p>${escapeHTML(report.overall_report.level_label)}</p><p class="review-muted">${Number(report.overall_report.attempts_count)} verlässlich analysierte Runden · Ø ${Number(report.overall_report.average_percentage)}% · Fokus: ${(report.overall_report.focus_areas || []).map(escapeHTML).join(', ')}</p></details>` : ''}
<footer class="review-footer"><button class="btn-exam-action btn-exam-secondary" id="btn-scorecard-view-history" type="button">Verlauf mit allen Gesprächen ansehen</button><p class="review-muted">KI-gestütztes Übungsfeedback · keine offizielle telc-Prüfung oder CEFR-Zertifizierung</p></footer>
      </div>`;
    document.getElementById('btn-close-scorecard')?.addEventListener('click', () => {
      this.scorecardContainer.style.display = 'none';
    });

    document.getElementById('btn-scorecard-view-history')?.addEventListener('click', () => {
      this.toggleHistory(true);
    });

    this.scorecardContainer.querySelectorAll('[data-coach-target]').forEach(button => {
      button.addEventListener('click', () => {
        const target = this.currentReport?.learning_targets?.find(
          item => Number(item.id) === Number(button.dataset.coachTarget)
        );
        if (target) void this.startTargetCoaching(target);
      });
    });

    this.scorecardContainer.querySelectorAll('[data-practice-sentence]').forEach(button => {
      button.addEventListener('click', () => {
        const single = button.closest('.review-sentence');
        const startIndex = Number(button.dataset.practiceSentence);
        openFixPracticeDialog(single ? [practice[startIndex]] : practice, {
          title: single ? 'Verbessere deinen Satz' : 'Verbessere deine Sätze',
          startIndex: single ? 0 : startIndex,
          speak: text => this.app.speech.speakGerman(text),
          canDictate: () => !this.isExamRunning && !this.app.live?.active
        });
      });
    });

    this.scorecardContainer.querySelectorAll('[data-show-exam-correction]').forEach(button => {
      button.addEventListener('click', () => {
        const correction = this.currentReport?.corrections?.[Number(button.dataset.showExamCorrection)];
        if (!correction) return;
        this.app.showCorrectionOnTafel({
          original_text: correction.original_text,
          corrected_text: correction.corrected_example,
          explanation: correction.explanation,
          category: correction.error_category,
          source: `Mündliche Prüfung · Teil ${this.currentReport.teil}`
        });
      });
    });

    this.scorecardContainer.querySelectorAll('[data-listen-line]').forEach(button => {
      button.addEventListener('click', async () => {
        const line = lines[Number(button.dataset.listenLine)];
        const text = line?.improved_example || corrections.find(c => c.original_text === line?.spoken_text)?.corrected_example;
        if (!text) return;
        button.disabled = true;
        try { await this.app.speech.speakGerman(text); }
        catch (_) { button.textContent = 'Audio nicht verfügbar · Erneut versuchen'; }
        finally { button.disabled = false; }
      });
    });
    this.scorecardContainer.querySelectorAll('[data-board-line]').forEach(button => {
      button.addEventListener('click', () => {
        const line = lines[Number(button.dataset.boardLine)];
        this.app.showCorrectionOnTafel({ original_text: line.spoken_text,
          corrected_text: line.improved_example || corrections.find(c => c.original_text === line.spoken_text)?.corrected_example,
          explanation: line.rubric_note, source: `Mündliche Prüfung · Teil ${report.teil}` });
      });
    });
    this.scorecardContainer.querySelectorAll('[data-review-transcript]').forEach(button => {
      button.addEventListener('click', () => {
        const index = this.activeTranscript.findIndex(t => Number(t.turn_index) === Number(button.dataset.reviewTranscript));
        if (index < 0 || this.isHistoryOpen || (report.attempt_id && this.currentSession?.reportId !== report.attempt_id)) {
          button.textContent = 'Öffne die zugehörige Runde im Verlauf';
          return;
        }
        this.editingTurnIndex = index;
        this.ifRenderTranscript();
        this.transcriptBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
        document.getElementById(`turn-edit-input-${index}`)?.focus();
      });
    });
    document.getElementById('btn-review-retry')?.addEventListener('click', async event => {
      const button = event.currentTarget;
      button.disabled = true;
      button.textContent = 'Mira prüft deine Sätze…';
      try {
        if (report.transcript?.length) await this.evaluateExam({ sourceReport: report });
        else if (this.currentSession?.reportId === report.attempt_id || !report.attempt_id) await this.evaluateExam();
        else this.toggleHistory(true);
      } finally { button.disabled = false; button.textContent = 'Diese Runde erneut auswerten'; }
    });

    this.scorecardContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
  },

  // The level's grammar, vocabulary and discourse skills, each judged from the
  // learner's own sentences (server: LevelSkillCheck, quotes checked against the transcript).
  renderLevelSkills(report, limited) {
    const skills = report.level_skills || [];
    if (limited || !skills.length) return '';
    const level = report.exam_level || this.level;
    const status = {
      used_correctly: { label: 'Sicher verwendet', icon: '✓' },
      used_with_errors: { label: 'Mit Fehlern', icon: '!' },
      not_shown: { label: 'Noch nicht gezeigt', icon: '○' },
    };
    const areas = [['grammar', 'Grammatik'], ['vocabulary', 'Wortschatz'], ['discourse', 'Gesprächsführung']];
    const secure = skills.filter(skill => skill.status === 'used_correctly').length;
    const groups = areas.map(([area, title]) => {
      const items = skills.filter(skill => skill.area === area);
      if (!items.length) return '';
      return `<div class="level-skill-group"><h4>${title}</h4><ul>${items.map(skill => {
        const info = status[skill.status] || status.not_shown;
        return `<li class="level-skill ${escapeHTML(skill.status)}">
          <span class="level-skill-icon" aria-hidden="true">${info.icon}</span>
          <div><div class="level-skill-head"><strong>${escapeHTML(skill.skill)}</strong><span class="level-skill-status">${info.label}</span></div>
            ${skill.evidence_quote ? `<p class="level-skill-quote">„${escapeHTML(skill.evidence_quote)}“${skill.turn_index ? ` · Beitrag ${Number(skill.turn_index)}` : ''}</p>` : ''}
            ${skill.note ? `<p class="review-muted">${escapeHTML(skill.note)}</p>` : ''}</div>
        </li>`;
      }).join('')}</ul></div>`;
    }).join('');
    return `<section class="review-section level-skills" aria-labelledby="level-skills-title">
      <div class="review-section-heading"><div><p class="review-eyebrow">${escapeHTML(level)}-PROFIL</p><h3 id="level-skills-title">Deine ${escapeHTML(level)}-Strukturen in dieser Runde</h3></div><span class="review-muted">${secure} von ${skills.length} sicher</span></div>
      <p class="review-muted">Mira prüft, welche ${escapeHTML(level)}-typischen Strukturen und Wörter du selbst verwendet hast. Jeder Treffer zitiert deinen Satz.</p>
      <div class="level-skill-groups">${groups}</div>
    </section>`;
  },

  masteryStageLabel(stage) {
    return ({
      new: 'Neu',
      learning: 'In Bearbeitung',
      unstable: 'Noch unsicher',
      stable: 'Übertragung gezeigt',
      mastered: 'Beherrscht'
    })[stage] || 'Neu';
  },
};
