/* The voice-tutor loop: up to five bricks become Mira's hidden goals for a live call. A brick
   fills its slot when the learner says it before Mira does; a wrong case shows the tab that
   does not fit the notch. Events come from the server (brick_hit, brick_misfit, brick_prompted). */
import { button, german, h, snap } from './dom.js';
import { brickProps, maskText } from './model.js';

const STATUS = {
  connecting: 'Connecting', listening: 'Mira is listening. Start talking.', thinking: 'Mira is thinking',
  speaking: 'Mira is speaking', error: 'The call was interrupted. Open the conversation for details.'
};
// The last turn's credit is saved just after the call closes; the summary waits for it.
export const SUMMARY_DELAY_MS = 1500;

/* The learner's words without a preposition the chunk's own brick already shows; a fused
   one ("am") stays, because it carries the case. */
export function nounPhrase(phrase, chunk) {
  const [first, ...rest] = phrase.split(' ');
  const shown = chunk.text.toLocaleLowerCase('de-DE').split(' ').includes(first.toLocaleLowerCase('de-DE'));
  return shown && rest.length ? rest.join(' ') : phrase;
}

export const voice = {
  startVoice(goals) {
    const live = this.app.live;
    if (!live) return;
    if ((live.active || live.connecting) && !globalThis.confirm('A call is running. End it and start a call with these bricks?')) return;
    // A fresh conversation: what Mira said in an earlier one must not count as a prompt.
    this.app.startNewMiraConversation();
    const ids = goals.filter(id => this.chunk(id)).slice(0, this.data.goal_limit);
    this.call = {
      ended: false, status: STATUS.connecting,
      slots: ids.map(id => ({ id, before: this.chunk(id).state.mastery, hits: 0, misfit: null, prompted: false, landed: false }))
    };
    this.view = 'voice';
    this.render();
    void live.start({ brickGoals: ids });
    if (!live.active && !live.connecting) {
      // The call never began (no microphone access or no OpenRouter key).
      this.call.ended = true;
      this.call.status = live.detail?.textContent || 'The call could not start.';
      this.render();
    }
  },

  handleLiveEvent(event) {
    const slot = this.call?.slots.find(item => item.id === event.chunk_id);
    if (!slot) return;
    if (event.type === 'brick_hit') {
      slot.hits += 1;
      slot.misfit = null;
      slot.landed = true;
    } else if (event.type === 'brick_misfit') {
      slot.misfit = { produced: event.produced, phrase: event.phrase };
    } else if (event.type === 'brick_prompted') {
      slot.prompted = true;
    }
    if (this.view === 'voice') this.render();
    if (this.call) for (const item of this.call.slots) item.landed = false;
  },

  liveStatus(state) {
    if (!this.call || !STATUS[state]) return;
    // An error status arrives just after its call ended and still belongs on the page.
    if (this.call.ended && (state !== 'error' || this.call.refreshed)) return;
    this.call.status = STATUS[state];
    if (this.view === 'voice') this.render();
  },

  liveStopped() {
    const call = this.call;
    if (!call || call.ended) return;
    call.ended = true;
    call.status = 'Call ended.';
    if (this.view === 'voice') this.render();
    this.summaryTimer = setTimeout(() => void this.refreshAfterCall(call), SUMMARY_DELAY_MS);
  },

  async refreshAfterCall(call) {
    if (!await this.load()) return;
    if (this.call === call) call.refreshed = true;
    if (this.view === 'voice' || this.view === 'home') this.render();
  },

  renderSlot(slot) {
    const chunk = this.chunk(slot.id);
    if (!chunk) return null;
    let body;
    if (slot.hits) {
      // The brick lands in its slot with the fill it really has; it clicks again if that changed.
      body = window.Bausteine.Brick(brickProps(chunk));
      if (slot.landed || (this.call.refreshed && chunk.state.mastery !== slot.before)) snap(body);
    } else if (slot.misfit) {
      // BrickRow couples them only if the tab fits; here it does not.
      body = window.Bausteine.BrickRow([
        brickProps(chunk, { needs: [chunk.needs[0]] }),
        { text: nounPhrase(slot.misfit.phrase, chunk), family: 'nomen', fills: slot.misfit.produced }
      ]);
    } else {
      body = h('span', { class: 'bst-empty', lang: 'de', 'aria-label': 'Not said yet' }, maskText(chunk.text));
    }
    return h('li', { class: 'bst-goal' },
      body,
      h('p', { class: 'bst-gloss' }, chunk.gloss),
      slot.hits ? h('p', { class: 'bst-muted' }, `Said before Mira did: ${slot.hits}×`) : null,
      slot.misfit && !slot.hits ? h('p', { class: 'bst-muted' }, ['The tab does not fit the notch: ', german(slot.misfit.phrase)]) : null,
      slot.prompted && !slot.hits ? h('p', { class: 'bst-muted' }, 'Mira said it first, so it does not count in this call.') : null);
  },

  renderVoice() {
    const { slots, ended, status } = this.call;
    const filled = slots.filter(slot => slot.hits).length;
    return [
      h('div', { class: 'bst-actions' },
        h('h2', { class: 'bst-title' }, ended ? 'After the call' : 'Talk with Mira'),
        h('span', { class: 'bst-count' }, `${filled} / ${slots.length}`)),
      h('p', { class: 'bst-task', role: 'status' }, status),
      h('p', { class: 'bst-muted' }, 'Say these out loud before Mira does and each brick lands in its slot. Typed turns do not count.'),
      h('p', { class: 'bst-muted' }, ['Speech recognition cannot tell a final -m from -n (', german('den / dem'), '), so calls do not judge that ending. Rounds do.']),
      h('ul', { class: 'bst-goals' }, slots.map(slot => this.renderSlot(slot))),
      h('div', { class: 'bst-actions' }, ended
        ? button('Back to set', () => { this.call = null; this.showHome(); }, { primary: true, 'data-focus': '' })
        : button('End call', () => this.app.live.stop(), { primary: true, 'data-key': 'end' }),
        button('Show conversation', () => this.app.switchTab('conversation'), { 'data-key': 'conversation' }))
    ];
  }
};
