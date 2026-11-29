/* Help to start and to keep a conversation: topic starters before a call, useful phrases during it. */

// [chip label, the learner's first message]
export const TALK_STARTERS = Object.freeze({
  B1: [
    ['Mein Tag', 'Lass uns über meinen Tag sprechen.'],
    ['Essen und Kochen', 'Ich möchte über Essen und Kochen sprechen.'],
    ['Reisen', 'Lass uns über das Reisen sprechen.']
  ],
  B2: [
    ['Homeoffice', 'Lass uns über die Vor- und Nachteile von Homeoffice diskutieren.'],
    ['Gesund bleiben', 'Ich möchte darüber sprechen, wie man im Alltag gesund bleibt.'],
    ['Soziale Medien', 'Lass uns über den Einfluss sozialer Medien diskutieren.']
  ]
});

export const TALK_PHRASES = Object.freeze({
  B1: ['Ich finde, dass …', 'Zum Beispiel …', 'Das ist mir wichtig, weil …', 'Und was meinst du?'],
  B2: [
    'Meiner Meinung nach …',
    'Das hängt davon ab, ob …',
    'Einerseits …, andererseits …',
    'Das sehe ich ähnlich, allerdings …',
    'Wie siehst du das?'
  ]
});

export const talkHelp = {
  bindTalkHelp() {
    document.getElementById('live-starters')?.addEventListener('click', event => {
      const starter = event.target.closest('[data-opener]');
      if (starter) this.startTalking(starter.dataset.opener);
    });
  },

  renderTalkHelp() {
    const level = this.examLevel === 'B2' ? 'B2' : 'B1';
    const starters = document.getElementById('live-starters');
    if (starters) {
      starters.innerHTML = TALK_STARTERS[level].map(([label, opener]) =>
        `<button type="button" class="starter" data-opener="${this.escapeHtml(opener)}">${this.escapeHtml(label)}</button>`
      ).join('');
    }
    const phrases = document.getElementById('live-phrases');
    if (phrases) {
      phrases.innerHTML = TALK_PHRASES[level].map(phrase => `<li>${this.escapeHtml(phrase)}</li>`).join('');
    }
  },

  /* A starter opens a free conversation: the call begins and the sentence is its first turn. */
  startTalking(opener) {
    if (!this.live || this.live.active || this.live.connecting) return;
    this.setScenarioTopic(false);
    void this.live.start({ opener });
  }
};
