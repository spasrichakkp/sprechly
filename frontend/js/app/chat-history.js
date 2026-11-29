/* Saved Einfach Reden threads: the history dialog, opening one and starting a new one. */

export const chatHistory = {
  async initializeMiraHistory() {
    await this.refreshMiraHistory();
    if (this.savedConversations.length) {
      await this.loadMiraConversation(this.savedConversations[0].id, { closeDialog: false });
    }
  },

  async refreshMiraHistory() {
    try {
      const response = await fetch('/api/mira/conversations');
      if (!response.ok) throw new Error(`Conversation history returned HTTP ${response.status}`);
      this.savedConversations = await response.json();
      this.renderMiraHistoryList();
      return this.savedConversations;
    } catch (error) {
      console.warn('[MiraApp] Could not load conversation history:', error);
      this.savedConversations = [];
      this.renderMiraHistoryList('Gesprächsverlauf konnte nicht geladen werden.');
      return [];
    }
  },

  async openMiraHistory() {
    const dialog = document.getElementById('mira-history-dialog');
    if (dialog && !dialog.open) dialog.showModal();
    const [contextResponse] = await Promise.allSettled([
      fetch('/api/mira/learning-context'),
      this.refreshMiraHistory(),
    ]);
    if (contextResponse.status !== 'fulfilled' || !contextResponse.value.ok) {
      const level = document.getElementById('mira-context-level');
      if (level) level.textContent = 'Noch nicht verfügbar';
      return;
    }
    try {
      const context = await contextResponse.value.json();
      const level = document.getElementById('mira-context-level');
      const note = document.getElementById('mira-context-note');
      const focus = document.getElementById('mira-context-focus');
      const next = document.getElementById('mira-context-next');
      if (level) level.textContent = context.level || 'A2';
      if (note) note.textContent = context.level_note || '';
      const focusLabels = {
        case: 'Kasus', gender: 'Genus', word_order: 'Satzstellung',
        vocabulary: 'Wortschatz', preposition: 'Präpositionen', fluency: 'Sprechfluss',
      };
      if (focus) focus.textContent = context.focus_areas?.length
        ? `Wiederkehrende Lernziele: ${context.focus_areas.map(area => focusLabels[area] || area).join(', ')}.`
        : 'Mira sammelt weiter Beispiele, um wiederkehrende Lernziele zu erkennen.';
      if (next) next.textContent = context.next_step || '';
    } catch (error) {
      console.warn('[MiraApp] Could not render learner context:', error);
    }
  },

  renderMiraHistoryList(errorMessage = '') {
    const list = document.getElementById('mira-history-list');
    if (!list) return;
    list.replaceChildren();
    if (errorMessage || !this.savedConversations.length) {
      const empty = document.createElement('p');
      empty.className = 'mira-history-empty';
      empty.textContent = errorMessage || 'Noch keine gespeicherten Gespräche. Starte ein neues Gespräch mit Mira.';
      list.appendChild(empty);
      return;
    }
    for (const conversation of this.savedConversations) {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'mira-history-item';
      item.dataset.conversationId = String(conversation.id);
      const title = document.createElement('strong');
      title.textContent = conversation.title || 'Gespräch mit Mira';
      const meta = document.createElement('span');
      const date = conversation.updated_at ? new Date(conversation.updated_at).toLocaleString() : '';
      const channel = conversation.source === 'mira_voice' ? 'Live-Gespräch' : 'Textgespräch';
      meta.textContent = `${channel} · ${conversation.message_count} Beiträge${date ? ` · ${date}` : ''}`;
      const preview = document.createElement('small');
      preview.textContent = conversation.last_message || 'Noch keine Beiträge';
      item.append(title, meta, preview);
      list.appendChild(item);
    }
  },

  async loadMiraConversation(conversationId, { closeDialog = true } = {}) {
    if (this.live?.active || this.live?.connecting) this.live.stop();
    try {
      const response = await fetch(`/api/mira/conversations/${conversationId}`);
      if (!response.ok) throw new Error(`Conversation returned HTTP ${response.status}`);
      const conversation = await response.json();
      this.currentConversationId = conversation.id;
      this.chatHistory = (conversation.messages || []).map(message => ({
        role: message.role === 'user' ? 'user' : 'assistant',
        content: message.content || '',
      }));
      this.chatHistoryEl?.replaceChildren();
      for (const message of this.chatHistory) this.appendSavedChatMessage(message.role, message.content);
      if (!this.chatHistory.length) this.appendWelcomeMessage();
      this.scrollToBottom({ force: true });
      if (closeDialog) document.getElementById('mira-history-dialog')?.close();
    } catch (error) {
      console.error('[MiraApp] Could not open saved conversation:', error);
      const list = document.getElementById('mira-history-list');
      if (list) this.renderMiraHistoryList('Dieses Gespräch konnte nicht geöffnet werden.');
    }
  },

  startNewMiraConversation() {
    if (this.live?.active || this.live?.connecting) this.live.stop();
    this.currentConversationId = null;
    this.chatHistory = [];
    this.chatHistoryEl?.replaceChildren();
    this.appendWelcomeMessage();
    this.scrollToBottom({ force: true });
    document.getElementById('mira-history-dialog')?.close();
    this.chatInput?.focus();
  },
};
