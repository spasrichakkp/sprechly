/* Scenarios: the conversation topic, the hub, the studio for own scenarios, selecting and deleting. */

export const scenarios = {
  bindScenarioEvents() {
    const modal = document.getElementById('scenario-modal');
    const btnOpen = document.getElementById('btn-open-scenarios');
    const btnClose = document.getElementById('btn-close-scenarios');
    const btnToggleCreator = document.getElementById('btn-toggle-creator');
    const formCustom = document.getElementById('form-custom-scenario');
    const creatorArrow = document.getElementById('creator-arrow');

    document.getElementById('btn-topic-free')?.addEventListener('click', () => this.setScenarioTopic(false));
    document.getElementById('btn-topic-scenario')?.addEventListener('click', () => this.setScenarioTopic(true));

    // Open/Close Modal
    if (btnOpen && modal) {
      btnOpen.addEventListener('click', () => {
        modal.classList.add('open');
        this.loadActiveScenario();
      });
    }

    if (btnClose && modal) {
      btnClose.addEventListener('click', () => {
        modal.classList.remove('open');
      });
    }

    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) {
          modal.classList.remove('open');
        }
      });
    }

    // Category Filter Chips
    const filterChips = document.querySelectorAll('.scenario-filter-chip');
    filterChips.forEach(chip => {
      chip.addEventListener('click', () => {
        filterChips.forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        this.currentScenarioCategory = chip.dataset.cat || 'all';
        this.renderScenariosList();
      });
    });

    // Custom Scenario Creator Accordion
    if (btnToggleCreator && formCustom) {
      btnToggleCreator.addEventListener('click', () => {
        const isHidden = formCustom.style.display === 'none' || formCustom.style.display === '';
        formCustom.style.display = isHidden ? 'block' : 'none';
        if (creatorArrow) creatorArrow.textContent = isHidden ? '▲' : '▼';
      });
    }

    // Custom Scenario Form Submit
    if (formCustom) {
      formCustom.addEventListener('submit', async (e) => {
        e.preventDefault();
        const title = document.getElementById('cust-title')?.value.trim();
        const category = document.getElementById('cust-category')?.value || 'custom';
        const level = document.getElementById('cust-level')?.value || 'B1';
        const role = document.getElementById('cust-role')?.value.trim();
        const goal = document.getElementById('cust-goal')?.value.trim();
        const vocabRaw = document.getElementById('cust-vocab')?.value || '';
        const vocab = vocabRaw.split(',').map(v => v.trim()).filter(Boolean);

        if (!title || !role) {
          alert('Bitte Titel und Rolle/Instruktion für Mira angeben!');
          return;
        }

        try {
          const resp = await fetch('/api/mira/scenarios', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title: title,
              category: category,
              target_level: level,
              instructions: role,
              communicative_goal: goal,
              key_vocabulary: vocab
            })
          });

          if (!resp.ok) {
            throw new Error(`Fehler beim Speichern (HTTP ${resp.status})`);
          }

          const createdSc = await resp.json();
          formCustom.reset();
          formCustom.style.display = 'none';
          if (creatorArrow) creatorArrow.textContent = '▼';

          // Select this new scenario
          await this.selectScenario(createdSc.id, createdSc.title, createdSc.prompt_context);
          if (modal) modal.classList.remove('open');

        } catch (err) {
          alert('Fehler: ' + err.message);
        }
      });
    }

  },

  async loadActiveScenario() {
    try {
      const resp = await fetch('/api/mira/scenarios');
      if (!resp.ok) return;
      this.scenarios = await resp.json();

      // A chosen situation that this level no longer lists ends the roleplay topic.
      if (!this.scenarios.some(s => s.is_active)) this.useScenarioTopic = false;
      const active = this.scenarios.find(s => s.is_active) || this.scenarios[0];
      if (active) {
        this.currentScenarioId = active.id;
        if (this.whiteboard) {
          this.whiteboard.currentScenarioId = active.id;
        }
      }

      this.renderScenariosList();
    } catch (err) {
      console.warn("[MiraApp] Could not load scenarios:", err);
    }
  },

  /* One topic for typed and spoken turns: free conversation, or the chosen situation. */
  activeTopicId() {
    return this.useScenarioTopic ? this.currentScenarioId : 'free_conversation';
  },

  setScenarioTopic(useScenario) {
    this.useScenarioTopic = useScenario;
    this.renderTopicChips();
  },

  renderTopicChips() {
    const free = document.getElementById('btn-topic-free');
    const chosen = document.getElementById('btn-topic-scenario');
    if (!free || !chosen) return;
    const scenario = this.scenarios.find(s => s.id === this.currentScenarioId);
    chosen.hidden = !scenario;
    chosen.textContent = scenario?.title || '';
    chosen.title = scenario?.title || '';
    free.setAttribute('aria-pressed', String(!this.useScenarioTopic));
    chosen.setAttribute('aria-pressed', String(this.useScenarioTopic));
  },

  renderScenariosList() {
    this.renderTopicChips();
    const grid = document.getElementById('scenarios-grid');
    if (!grid) return;

    const filtered = this.scenarios.filter(s => {
      if (this.currentScenarioCategory === 'all') return true;
      return s.category === this.currentScenarioCategory;
    });

    if (filtered.length === 0) {
      grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:2rem; color:var(--text-muted);">Keine Situationen in dieser Kategorie gefunden.</div>`;
      return;
    }

    grid.innerHTML = filtered.map(s => {
      const isActive = s.id === this.currentScenarioId;
      const isCustom = s.is_custom || s.category === 'custom';
      return `
        <div class="scenario-card ${isActive ? 'active' : ''}" data-id="${this.escapeHtml(s.id)}">
          <div>
            <div class="sc-badge-row">
              <span class="sc-level-tag">${this.escapeHtml(s.target_level || 'B1')}</span>
              <span style="font-size:0.75rem; color:var(--text-muted);">${this.formatCategoryName(s.category)}</span>
            </div>
            <div class="sc-title">${this.escapeHtml(s.title)}</div>
            <div class="sc-desc">${this.escapeHtml(s.instructions || s.prompt_context || '')}</div>
            ${s.communicative_goal ? `<div style="font-size:0.75rem; color:#67e8f9; margin-bottom:0.5rem;">🎯 <em>${this.escapeHtml(s.communicative_goal)}</em></div>` : ''}
          </div>
          <div class="sc-footer">
            <button class="btn-send btn-select-scenario" data-id="${this.escapeHtml(s.id)}" style="font-size:0.75rem; padding:0.35rem 0.65rem;">
              ${isActive ? '✓ Aktiv' : 'Auswählen'}
            </button>
            ${isCustom ? `<button class="sc-delete-btn" data-id="${this.escapeHtml(s.id)}" title="Löschen" style="background:none; border:none; color:#f87171; cursor:pointer; font-size:0.85rem; padding:0.2rem 0.4rem;">🗑️</button>` : ''}
          </div>
        </div>
      `;
    }).join('');

    // Wire clicks on cards & select buttons
    grid.querySelectorAll('.scenario-card').forEach(card => {
      card.addEventListener('click', async (e) => {
        if (e.target.closest('.sc-delete-btn')) {
          const deleteBtn = e.target.closest('.sc-delete-btn');
          const scId = deleteBtn.dataset.id;
          if (confirm("Möchtest du diese eigene Situation wirklich löschen?")) {
            await this.deleteScenario(scId);
          }
          return;
        }

        const scId = card.dataset.id;
        const targetSc = this.scenarios.find(s => s.id === scId);
        if (targetSc) {
          await this.selectScenario(targetSc.id, targetSc.title, targetSc.prompt_context);
          const modal = document.getElementById('scenario-modal');
          if (modal) modal.classList.remove('open');
        }
      });
    });
  },

  formatCategoryName(cat) {
    const map = {
      exam: 'Prüfung',
      daily_life: 'Alltag',
      tech_work: 'Tech & Beruf',
      custom: 'Individuell'
    };
    return map[cat] || cat;
  },

  async selectScenario(scenarioId, title, promptContext = null) {
    try {
      // Choosing a scenario opens the conversation; never end a running B1 round unasked.
      if (this.exam?.isExamRunning && this.switchTab('conversation') === false) return;
      if (this.live?.active || this.live?.connecting) this.live.stop();
      this.currentScenarioId = scenarioId;
      this.useScenarioTopic = true;

      await fetch(`/api/mira/scenarios/select/${encodeURIComponent(scenarioId)}`, {
        method: 'POST'
      });

      // The Tafel is per session, not per scenario; only new items record the scenario.
      if (this.whiteboard) this.whiteboard.currentScenarioId = scenarioId;

      // Re-render scenario list with active status
      this.scenarios.forEach(s => s.is_active = (s.id === scenarioId));
      this.renderScenariosList();

      // Switch to conversation tab
      this.switchTab('conversation');

      // Announce new scenario
      const intro = `Sehr gut! Wir starten das Szenario: "${title}".`;
      this.appendTeacherMessage(intro, `Scenario active: ${title}`);
      this.speech.speakGerman(intro);

    } catch (err) {
      console.warn("[MiraApp] Error selecting scenario:", err);
    }
  },

  async deleteScenario(scenarioId) {
    try {
      const resp = await fetch(`/api/mira/scenarios/${encodeURIComponent(scenarioId)}`, {
        method: 'DELETE'
      });
      if (resp.ok) {
        this.scenarios = this.scenarios.filter(s => s.id !== scenarioId);
        if (this.currentScenarioId === scenarioId && this.scenarios.length > 0) {
          await this.selectScenario(this.scenarios[0].id, this.scenarios[0].title);
        } else {
          this.renderScenariosList();
        }
      }
    } catch (err) {
      console.warn("[MiraApp] Error deleting scenario:", err);
    }
  },
};
