/* Settings: name, Muttersprache, explanation language, Mira's character, data export and reset. */

export const settings = {
  async loadProfileData() {
    try {
      const [profResp, charResp] = await Promise.all([
        fetch('/api/mira/profile'),
        fetch('/api/mira/character')
      ]);

      if (profResp.ok) {
        const prof = await this.migrateExplanationLanguage(await profResp.json());
        this.applyProfile(prof);
        const level = prof.current_level || 'A2';
        this.cefrLevel = level;
        this.renderLearnerLevel();
        document.getElementById('prof-level-select').value = level;
        document.getElementById('prof-goals').value = (prof.learning_goals || []).join(', ');
      }

      if (charResp.ok) {
        const char = await charResp.json();
        if (char.correction_mode) this.setCorrectionMode(char.correction_mode, false, { persist: false });
        const personality = document.getElementById('mira-personality');
        if (personality) {
          const known = [...personality.options].some(option => option.value === char.tone);
          personality.value = known ? char.tone : 'friendly_encouraging';
        }
      }

      // Load OpenRouter settings from localStorage. Older versions pre-filled the model
      // field and stored it on every save, silently replacing the server's model for
      // typed replies; drop that automatic value once.
      if (!localStorage.getItem('mira_model_prefill_cleared')) {
        if (localStorage.getItem('mira_openrouter_model') === 'meta-llama/llama-3.3-70b-instruct') {
          localStorage.removeItem('mira_openrouter_model');
        }
        localStorage.setItem('mira_model_prefill_cleared', '1');
      }
      const savedModel = localStorage.getItem('mira_openrouter_model') || '';
      const modelInput = document.getElementById('openrouter-model');
      if (modelInput) modelInput.value = savedModel;
    } catch (e) {
      console.warn("[MiraApp] Could not load profile/character:", e);
    }
  },

  // Older versions kept the explanation language only in this browser, so live calls
  // never saw it. Move it to the server once; the server is the source of truth now.
  async migrateExplanationLanguage(prof) {
    let stored = null;
    try { stored = localStorage.getItem('mira_expl_lang'); } catch (_) { return prof; }
    if (!stored) return prof;
    try {
      const known = (prof.explanation_language_options || []).some(option => option.code === stored);
      if (known && stored !== prof.explanation_language) {
        const resp = await fetch('/api/mira/profile', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ explanation_language: stored })
        });
        if (!resp.ok) return prof;
        prof = await resp.json();
      }
      localStorage.removeItem('mira_expl_lang');
    } catch (err) {
      console.warn('[MiraApp] Could not move the explanation language to the server:', err);
    }
    return prof;
  },

  // Name, native language and explanation language: state, settings form and every
  // text that greets the learner.
  applyProfile(prof) {
    this.learnerName = (prof.display_name || '').trim();
    this.nativeLanguage = prof.native_language || this.nativeLanguage;
    this.explanationLanguage = prof.explanation_language || 'en';
    this.explanationLanguageOptions = prof.explanation_language_options || [];

    const nameInput = document.getElementById('prof-display-name');
    if (nameInput) nameInput.value = this.learnerName;
    const nativeSelect = document.getElementById('prof-native-lang');
    if (nativeSelect && prof.native_language_options?.length) {
      this.fillSelect(nativeSelect, prof.native_language_options, this.nativeLanguage);
    }
    const explSelect = document.getElementById('prof-expl-lang');
    if (explSelect && this.explanationLanguageOptions.length) {
      this.fillSelect(explSelect, this.explanationLanguageOptions, this.explanationLanguage);
    }
    this.applyExamLevelTexts();
  },

  fillSelect(select, options, value) {
    select.replaceChildren(...options.map(option => new Option(option.label, option.code)));
    select.value = options.some(option => option.code === value) ? value : options[0].code;
  },

  // Explanation languages for a native language not saved yet: English, it, German.
  explanationOptionsFor(nativeCode, nativeLabel) {
    const options = [{ code: 'en', label: 'English (standard)' }];
    if (nativeCode !== 'en' && nativeCode !== 'de') {
      options.push({ code: nativeCode, label: `${nativeLabel} (Muttersprache)` });
    }
    options.push({ code: 'de', label: 'Deutsch (volle Immersion)' });
    return options;
  },

  bindSettingsEvents() {
    // A new native language changes which explanation languages exist; keep
    // "my native language" selected when it was.
    const nativeSelect = document.getElementById('prof-native-lang');
    nativeSelect?.addEventListener('change', () => {
      const explSelect = document.getElementById('prof-expl-lang');
      if (!explSelect) return;
      const wasNative = explSelect.value !== 'en' && explSelect.value !== 'de';
      const label = nativeSelect.selectedOptions[0]?.textContent || nativeSelect.value;
      const options = this.explanationOptionsFor(nativeSelect.value, label);
      this.fillSelect(explSelect, options, wasNative ? nativeSelect.value : explSelect.value);
    });

    // Save Settings
    const btnSave = document.getElementById('btn-save-settings');
    if (btnSave) {
      btnSave.addEventListener('click', async () => {
        const targetLevel = document.getElementById('prof-level-select').value;
        const goalsInput = document.getElementById('prof-goals').value;
        const goals = goalsInput.split(',').map(g => g.trim()).filter(Boolean);
        const displayName = (document.getElementById('prof-display-name')?.value || '').trim();
        if (!displayName) {
          alert('Bitte gib deinen Namen ein.');
          document.getElementById('prof-display-name')?.focus();
          return;
        }
        const profileUpdate = {
          display_name: displayName,
          current_level: targetLevel,
          learning_goals: goals,
        };
        const nativeLanguage = document.getElementById('prof-native-lang')?.value;
        if (nativeLanguage) profileUpdate.native_language = nativeLanguage;
        const explLang = document.getElementById('prof-expl-lang')?.value;
        if (explLang) profileUpdate.explanation_language = explLang;

        // An empty model field means "use the standard model". The key is saved on the
        // server (Dein Konto), never in this browser.
        const openrouterModel = document.getElementById('openrouter-model')?.value.trim();
        if (openrouterModel) localStorage.setItem('mira_openrouter_model', openrouterModel);
        else localStorage.removeItem('mira_openrouter_model');

        const tone = document.getElementById('mira-personality')?.value || 'friendly_encouraging';
        const correctionMode = document.getElementById('mira-correction-style')?.value || this.correctionMode;
        this.setCorrectionMode(correctionMode, true, { persist: false });

        try {
          // The character first: the profile reply then carries the final explanation language.
          const charResp = await fetch('/api/mira/character', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ correction_mode: this.correctionMode, tone })
          });
          if (!charResp.ok) throw new Error(`HTTP ${charResp.status}`);
          const profResp = await fetch('/api/mira/profile', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(profileUpdate)
          });
          if (!profResp.ok) {
            const detail = await profResp.json().catch(() => null);
            throw new Error(typeof detail?.detail === 'string' ? detail.detail : `HTTP ${profResp.status}`);
          }
          this.applyProfile(await profResp.json());
          // Running calls keep the settings they started with; say so instead of silently waiting.
          const liveNote = this.live?.active ? ' Das laufende Gespräch nutzt sie ab dem nächsten Start.' : '';
          alert(`Einstellungen gespeichert.${liveNote}`);
          this.loadProfileData();
        } catch (e) {
          alert("Fehler beim Speichern der Einstellungen: " + e.message);
        }
      });
    }


    // Export Data
    const btnExport = document.getElementById('btn-export-data');
    if (btnExport) {
      btnExport.addEventListener('click', async () => {
        try {
          const resp = await fetch('/api/mira/export');
          const data = await resp.json();
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          const fileName = (this.learnerName || 'lernende').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'lernende';
          a.download = `sprechly_lerndaten_${fileName}_${new Date().toISOString().slice(0,10)}.json`;
          a.click();
          URL.revokeObjectURL(url);
        } catch (e) {
          alert("Export fehlgeschlagen: " + e.message);
        }
      });
    }

    // Reset Progress
    const btnReset = document.getElementById('btn-reset-data');
    if (btnReset) {
      btnReset.addEventListener('click', async () => {
        if (confirm("Möchtest du wirklich deinen gesamten Lernstand und alle Fehlerprotokolle zurücksetzen?")) {
          try {
            await fetch('/api/mira/reset', { method: 'POST' });
            alert("Lernstand wurde erfolgreich zurückgesetzt.");
            location.reload();
          } catch (e) {
            alert("Reset fehlgeschlagen: " + e.message);
          }
        }
      });
    }
  },
};
