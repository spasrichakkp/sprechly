/* The structured lesson of the level with its exercises and the three-step hint ladder. */

export const lesson = {
  async loadLesson() {
    try {
      const resp = await fetch('/api/mira/lesson');
      if (!resp.ok) return;
      const data = await resp.json();
      this.currentLesson = data;

      // Populate Title & Description
      document.getElementById('lesson-title').textContent = data.title;
      document.getElementById('lesson-description').textContent = data.communicative_goal || data.context || '';
      const levelTag = document.getElementById('lesson-level-tag');
      if (levelTag) levelTag.textContent = `GER ${data.level || this.examLevel}`;
      const contextLabel = document.getElementById('lesson-context-label');
      if (contextLabel) contextLabel.textContent = data.level === 'B2' ? 'Beruf & Argumentieren' : 'Berliner Alltag & Wohnungssuche';

      // Populate Vocabulary Grid
      const vocabGrid = document.getElementById('lesson-vocab-grid');
      vocabGrid.innerHTML = '';
      if (data.vocabulary) {
        data.vocabulary.forEach(v => {
          const pill = document.createElement('div');
          pill.className = 'vocab-pill';
          pill.innerHTML = `
            <div class="vocab-word">
              ${this.escapeHtml(v.word)}
              <button class="btn-vocab-audio" data-word="${this.escapeHtml(v.word)}" title="Aussprache anhören">🔊</button>
            </div>
            <div style="font-size:0.8rem; color:var(--text-secondary);">${this.escapeHtml(v.translation)}</div>
            <div style="font-size:0.75rem; color:var(--text-muted); font-style:italic; margin-top:2px;">"${this.escapeHtml(v.example)}"</div>
          `;
          vocabGrid.appendChild(pill);
        });
      }

      this.currentExerciseIndex = 0;
      this.displayCurrentExercise();

    } catch (e) {
      console.warn("[MiraApp] Failed to load lesson data:", e);
    }
  },

  displayCurrentExercise() {
    if (!this.currentLesson || !this.currentLesson.exercises) return;
    const ex = this.currentLesson.exercises[this.currentExerciseIndex];
    if (!ex) return;

    // Reset Hint Ladder for new exercise
    this.currentHintStep = 0;
    this.hintLadderBox.style.display = 'none';
    this.hintStep1.style.display = 'none';
    this.hintStep2.style.display = 'none';
    this.hintStep3.style.display = 'none';
    this.hintLevelSpan.textContent = "1";
    this.btnRequestHint.style.display = 'inline-flex';
    document.getElementById('exercise-feedback-card').style.display = 'none';

    document.getElementById('exercise-counter').textContent = `Aufgabe ${this.currentExerciseIndex + 1} von ${this.currentLesson.exercises.length}`;
    document.getElementById('exercise-target').textContent = `Ziel: ${ex.target_skill || ex.grammar_target}`;
    document.getElementById('exercise-prompt').textContent = ex.question || ex.prompt;
    document.getElementById('exercise-context').textContent = ex.instruction || `Kontext: ${ex.context || 'Berliner Wohnungssuche'}`;

    const optsContainer = document.getElementById('exercise-options-container');
    optsContainer.innerHTML = '';
    this.selectedExerciseOption = null;

    if (ex.options && ex.options.length > 0) {
      ex.options.forEach((opt) => {
        const btn = document.createElement('button');
        btn.className = 'opt-btn';
        btn.textContent = opt;
        btn.addEventListener('click', () => {
          document.querySelectorAll('.opt-btn').forEach(b => b.classList.remove('selected'));
          btn.classList.add('selected');
          this.selectedExerciseOption = opt;
        });
        optsContainer.appendChild(btn);
      });
    }
  },

  bindLessonEvents() {
    // Hint Ladder Button: Progressively unlocks 1 -> 2 -> 3
    this.btnRequestHint.addEventListener('click', () => {
      if (!this.currentLesson || !this.currentLesson.exercises) return;
      const ex = this.currentLesson.exercises[this.currentExerciseIndex];
      if (!ex || !ex.hints) return;

      this.hintLadderBox.style.display = 'block';
      this.currentHintStep = Math.min(3, this.currentHintStep + 1);

      const h1 = ex.hints.find(h => h.step === 1 || h.type === 'grammar_clue');
      const h2 = ex.hints.find(h => h.step === 2 || h.type === 'structural_frame');
      const h3 = ex.hints.find(h => h.step === 3 || h.type === 'worked_example');

      if (this.currentHintStep >= 1 && h1) {
        this.hintStep1.style.display = 'block';
        this.hintStep1Text.textContent = h1.text;
        this.hintLevelSpan.textContent = "2";
      }
      if (this.currentHintStep >= 2 && h2) {
        this.hintStep2.style.display = 'block';
        this.hintStep2Text.textContent = h2.text;
        this.hintLevelSpan.textContent = "3";
      }
      if (this.currentHintStep >= 3 && h3) {
        this.hintStep3.style.display = 'block';
        this.hintStep3Text.textContent = h3.text;
        this.btnRequestHint.style.display = 'none'; // Max ladder reached
      }
    });

    // Submit Exercise Answer
    const btnSubmitEx = document.getElementById('btn-submit-exercise');
    btnSubmitEx.addEventListener('click', async () => {
      if (!this.currentLesson) return;
      const ex = this.currentLesson.exercises[this.currentExerciseIndex];
      const answer = this.selectedExerciseOption || "";

      if (!answer) {
        alert("Bitte wähle eine Antwort aus!");
        return;
      }

      try {
        this.voice.setThinking();
        const resp = await fetch('/api/mira/exercise', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            exercise_id: ex.id,
            student_answer: answer
          })
        });

        const result = await resp.json();
        console.log("[MiraApp] Exercise evaluation result:", result);

        const fbCard = document.getElementById('exercise-feedback-card');
        fbCard.style.display = 'block';

        if (result.correct) {
          this.voice.setMood('happy');
          fbCard.innerHTML = `
            <div style="background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.35); border-radius:var(--radius-sm); padding:1rem;">
              <div style="color:#34d399; font-weight:700; font-size:0.95rem;">🎉 Ausgezeichnet${this.learnerName ? `, ${this.escapeHtml(this.learnerName)}` : ''}! Vollkommen richtig.</div>
              <p style="font-size:0.85rem; margin-top:0.4rem; color:var(--text-primary);">${this.escapeHtml(result.feedback)}</p>
              <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.4rem;">${this.escapeHtml(result.explanation)}</div>
              ${this.currentExerciseIndex < this.currentLesson.exercises.length - 1 ? 
                `<button class="btn-send" id="btn-next-exercise" style="margin-top:0.75rem;">Nächste Aufgabe ➔</button>` :
                `<div style="margin-top:0.5rem; color:#67e8f9; font-size:0.85rem;">🏆 Lektion erfolgreich abgeschlossen!</div>`
              }
            </div>
          `;
          if (document.getElementById('btn-next-exercise')) {
            document.getElementById('btn-next-exercise').addEventListener('click', () => {
              this.currentExerciseIndex++;
              this.displayCurrentExercise();
            });
          }
        } else {
          this.voice.setMood('serious');
          fbCard.innerHTML = `
            <div style="background:rgba(244,63,94,0.12); border:1px solid rgba(244,63,94,0.35); border-radius:var(--radius-sm); padding:1rem;">
              <div style="color:#fb7185; font-weight:700; font-size:0.95rem;">❌ Noch nicht ganz richtig:</div>
              <p style="font-size:0.85rem; margin-top:0.4rem; color:var(--text-primary);">${this.escapeHtml(result.feedback)}</p>
              <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:0.4rem;">${this.escapeHtml(result.explanation)}</div>
            </div>
          `;
        }

        // Mira explains feedback verbally
        this.speech.speakGerman(result.feedback);

      } catch (err) {
        console.error("[MiraApp] Exercise submission error:", err);
      }
    });
  },
};
