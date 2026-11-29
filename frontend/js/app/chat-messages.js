/* Rendering the chat: the learner's and Mira's messages, corrections, explanations and saved turns. */
import { mountFixPractice } from '../shared/fix-practice.js';
import { taskFromChatCorrection } from '../shared/practice-tasks.js';

export const chatMessages = {
  appendUserMessage(text) {
    const row = document.createElement('div');
    row.className = 'msg-row user';
    row.innerHTML = `
      <span class="msg-sender">${this.escapeHtml(this.learnerName || 'Du')}</span>
      <div class="msg-bubble">${this.escapeHtml(text)}</div>
    `;
    this.chatHistoryEl.appendChild(row);
    this.scrollToBottom({ force: true });
    return row;
  },

  appendTeacherMessage(textDe, textEn, corrections = null, retryPrompt = null, explanationText = null, explanationLang = null, boardActions = null) {
    const row = document.createElement('div');
    row.className = 'msg-row teacher';

    let correctionsHtml = '';
    if (corrections && corrections.length > 0) {
      correctionsHtml = `
        <div class="correction-card">
          <div class="correction-header">
            <span>🔍 Mira's Sprachanalyse:</span>
            <span style="font-size:0.75rem; color:var(--text-muted);">${this.correctionMode.toUpperCase()}</span>
          </div>
          ${corrections.map((c, index) => `
            <div class="correction-practice" data-fix-index="${index}"></div>
            <button class="btn-exam-action btn-exam-secondary" type="button" data-tafel-correction="${index}" style="margin-top:0.55rem;" hidden>📋 Satz an der Tafel ansehen</button>
          `).join('')}
        </div>
      `;
    }

    let explanationHtml = '';
    if (explanationText) {
      let langLabel = "Grammar Explanation (English)";
      if (explanationLang === 'de') {
        langLabel = "Grammatik-Vertiefung (Deutsch)";
      } else if (explanationLang !== 'en') {
        const option = this.explanationLanguageOptions.find(item => item.code === explanationLang);
        const language = option ? option.label.replace(/\s*\(Muttersprache\)$/, '') : explanationLang;
        langLabel = `Grammatik-Brücke · ${language}`;
      }

      explanationHtml = `
        <div class="multilingual-card">
          <div class="ml-header">
            <span>💡 ${this.escapeHtml(langLabel)}</span>
          </div>
          <div class="ml-content">${this.formatMarkdown(explanationText)}</div>
        </div>
      `;
    }

    let boardActionHtml = '';
    if (boardActions && boardActions.length > 0) {
      boardActionHtml = `
        <div>
          <button class="board-action-indicator" onclick="window.miraApp.switchTab('whiteboard')" title="Zur Tafel wechseln">
            <span>📋 Mira hat ${boardActions.length} Notiz(en) auf die Tafel geschrieben →</span>
          </button>
        </div>
      `;
    }

    row.innerHTML = `
      <span class="msg-sender">Mira • Lehrerin</span>
      <div class="msg-bubble">
        ${this.escapeHtml(textDe)}
        ${textEn ? `<div class="msg-translation">${this.escapeHtml(textEn)}</div>` : ''}
        ${correctionsHtml}
        ${explanationHtml}
        ${boardActionHtml}
        <div class="msg-audio-actions">
          <button class="btn-msg-audio btn-listen-normal" data-text="${this.escapeHtml(textDe)}" title="Satz mit Mira anhören">
            <span>🔊</span> Anhören
          </button>
          <button class="btn-msg-audio btn-listen-slow" data-text="${this.escapeHtml(textDe)}" title="Satz langsam (0.75x) anhören für Aussprache-Training">
            <span>🐢</span> Langsam (0.75x)
          </button>
        </div>
      </div>
    `;
    this.chatHistoryEl.appendChild(row);
    // The learner fixes each mistake first (hint ladder, then Mira's fix); the Tafel
    // view of the sentence is offered once the fix is known.
    row.querySelectorAll('.correction-practice').forEach(mount => {
      const index = Number(mount.dataset.fixIndex);
      const correction = corrections[index];
      mountFixPractice(mount, taskFromChatCorrection(correction, correction.sentence || ''), {
        speak: text => this.speech.speakTextDirect(text, 0.85),
        canDictate: () => !this.live?.active && !this.live?.connecting,
        onChange: result => {
          if (result.done) row.querySelector(`[data-tafel-correction="${index}"]`)?.removeAttribute('hidden');
        }
      });
    });
    row.querySelectorAll('[data-tafel-correction]').forEach(button => {
      button.addEventListener('click', () => {
        const correction = corrections?.[Number(button.dataset.tafelCorrection)];
        if (!correction) return;
        this.showCorrectionOnTafel({
          original_text: correction.original,
          corrected_text: correction.corrected,
          explanation: correction.reason || correction.explanation || '',
          category: correction.category || 'Korrektur',
          source: 'Gespräch'
        });
      });
    });
    this.scrollToBottom();
  },

  appendSavedChatMessage(role, content) {
    const row = document.createElement('div');
    row.className = `msg-row ${role === 'user' ? 'user' : 'teacher'}`;
    const sender = document.createElement('span');
    sender.className = 'msg-sender';
    sender.textContent = role === 'user' ? (this.learnerName || 'Du') : 'Mira';
    const bubble = document.createElement('div');
    bubble.className = 'msg-bubble';
    bubble.textContent = content;
    row.append(sender, bubble);
    this.chatHistoryEl?.appendChild(row);
    this.scrollToBottom();
  },

  appendWelcomeMessage() {
    this.appendSavedChatMessage(
      'assistant',
      `Hallo${this.learnerName ? ` ${this.learnerName}` : ''}! Ich bin da. Starte unser Gespräch und erzähl mir, wie dein Tag war.`
    );
  },

  /* New messages are followed only while the learner is at the end: whoever scrolled up
     to read an earlier correction stays there and gets a button back down. */
  bindChatScroll() {
    const history = this.chatHistoryEl;
    const jump = document.getElementById('btn-chat-jump');
    history?.addEventListener('scroll', () => {
      this.chatFollows = history.scrollHeight - history.scrollTop - history.clientHeight < 80;
      if (this.chatFollows && jump) jump.hidden = true;
    });
    jump?.addEventListener('click', () => this.scrollToBottom({ force: true }));
  },

  scrollToBottom({ force = false } = {}) {
    if (force) this.chatFollows = true;
    const jump = document.getElementById('btn-chat-jump');
    if (jump) jump.hidden = this.chatFollows !== false;
    if (this.chatFollows !== false) this.chatHistoryEl.scrollTop = this.chatHistoryEl.scrollHeight;
  },

  formatMarkdown(text) {
    if (!text) return '';
    let escaped = this.escapeHtml(text);
    // Bold
    escaped = escaped.replace(/\*\*(.*?)\*\*/g, '<strong style="color:#ffffff; font-weight:700;">$1</strong>');
    // Italic
    escaped = escaped.replace(/\*([^\*]+)\*/g, '<em style="color:#cbd5e1;">$1</em>');
    // Inline code
    escaped = escaped.replace(/`([^`]+)`/g, '<code style="background:rgba(255,255,255,0.1); padding:2px 5px; border-radius:4px; color:#67e8f9; font-family:monospace;">$1</code>');
    // Headers ## and ###
    escaped = escaped.replace(/^### (.*$)/gim, '<div style="font-weight:700; color:#67e8f9; margin-top:0.8rem; margin-bottom:0.3rem; font-size:0.95rem; border-bottom:1px solid rgba(103,232,249,0.2); padding-bottom:2px;">$1</div>');
    escaped = escaped.replace(/^## (.*$)/gim, '<div style="font-weight:700; color:#38bdf8; margin-top:0.9rem; margin-bottom:0.4rem; font-size:1.02rem; border-bottom:1px solid rgba(56,189,248,0.25); padding-bottom:3px;">$1</div>');
    return escaped;
  },
};
