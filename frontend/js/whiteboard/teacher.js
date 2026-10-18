/* Mira explaining on the board: her pointer, step-by-step drawing and Ask Mira. */

export const boardTeacher = {
  // Mira's notes from a typed turn. The server already saved them under act.item_id;
  // drawing one here only adds its position. They belong to this page's session.
  handleTeacherActions(actions) {
    if (!actions || actions.length === 0 || !this.isShowingCurrentSession()) return;

    actions.forEach((act, idx) => {
      setTimeout(() => {
        this.animateTeacherStep(act, idx);
      }, idx * 1200);
    });
  },

  animateTeacherStep(act, stepIndex) {
    // Show Teacher Cursor
    if (this.teacherCursor) {
      this.teacherCursor.style.display = 'flex';
      this.teacherStatus.textContent = '👩‍🏫 Mira zeichnet...';
    }

    // Determine target location (use intelligent staggered coordinates to avoid overlap!)
    let targetX = act.x;
    let targetY = act.y;

    if (act.action === 'create_sentence_bracket') {
      const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
      targetX = pos.x;
      targetY = pos.y;
    } else if (act.action === 'create_sticky') {
      const pos = this.findAvailablePosition('sticky', 230, 190);
      targetX = pos.x;
      targetY = pos.y;
    }

    // Move Teacher Cursor smoothly to target
    if (this.teacherCursor) {
      this.teacherCursor.style.left = `${targetX + 40}px`;
      this.teacherCursor.style.top = `${targetY - 10}px`;
    }

    // Smooth pan viewport to focus on Mira's drawing
    this.smoothPanTo(targetX, targetY);

    setTimeout(() => {
      if (act.action === 'create_sticky') {
        const note = this.createStickyNote({
          id: act.item_id || 'mira-sticky-' + Date.now() + '-' + stepIndex,
          x: targetX,
          y: targetY,
          color: act.color || '#bae6fd',
          title: act.title || 'Grammatik-Regel von Mira',
          text: act.text || '',
          created_by: 'mira'
        }, true);

        note.classList.add('pop-in');

        // Hide pointer after drawing finishes
        setTimeout(() => {
          if (this.teacherCursor) this.teacherCursor.style.display = 'none';
        }, 1200);

      } else if (act.action === 'create_sentence_bracket') {
        const bracketId = act.item_id || 'mira-bracket-' + Date.now() + '-' + stepIndex;
        const bd = act.bracket_data || {};

        const bracket = this.createSentenceBracket({
          id: bracketId,
          x: targetX,
          y: targetY,
          bracket_data: bd,
          created_by: 'mira'
        }, true);

        bracket.classList.add('pop-in');

        // Live Teacher Presentation: Pulse the Verb (Position 2) column to visually emphasize the V2 rule!
        const verbCol = bracket.querySelector('.col-verb');
        if (verbCol) {
          verbCol.classList.add('highlight-pulse');
          if (this.teacherCursor) {
            this.teacherCursor.style.left = `${targetX + 180}px`;
            this.teacherCursor.style.top = `${targetY + 50}px`;
            this.teacherStatus.textContent = '🌟 Verb auf Position 2!';
          }

          setTimeout(() => {
            verbCol.classList.remove('highlight-pulse');
            if (this.teacherCursor) this.teacherCursor.style.display = 'none';
          }, 3500);
        } else {
          setTimeout(() => {
            if (this.teacherCursor) this.teacherCursor.style.display = 'none';
          }, 1500);
        }
      }
    }, 450);
  },

  smoothPanTo(targetX, targetY) {
    const rect = this.viewport.getBoundingClientRect();
    const desiredPanX = rect.width / 2 - targetX * this.zoom - 150;
    const desiredPanY = rect.height / 2 - targetY * this.zoom - 80;

    this.panX = desiredPanX;
    this.panY = desiredPanY;
    this.updateTransform();
  },

  triggerAskMira(itemId, content) {
    const event = new CustomEvent('mira:ask-whiteboard', {
      detail: { itemId, content, scenarioId: this.currentScenarioId }
    });
    window.dispatchEvent(event);
  },
};
