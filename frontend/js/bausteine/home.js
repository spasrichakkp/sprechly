/* A set as a box of bricks (BrickTray), the couplings legend, and one brick's card. */
import { button, german, h } from './dom.js';
import { cardChunk, modelFields, plainExample, plateFields, roundCounts } from './model.js';

// The five couplings are shown together the first time; afterwards the legend stays folded.
const LEGEND_KEY = 'bausteine_legend_seen';

function firstVisit() {
  try {
    const seen = globalThis.localStorage?.getItem(LEGEND_KEY);
    globalThis.localStorage?.setItem(LEGEND_KEY, '1');
    return !seen;
  } catch (error) {
    console.warn('[Bausteine] The legend setting cannot be stored:', error);
    return true;
  }
}

// One example chunk in all four fills.
const FILL_EXAMPLE = 'warten auf';
const FILLS = [
  ['new', 'New, dashed outline: not reviewed yet.'],
  ['learning', 'Learning, tint: reviewed, next review within a week.'],
  ['known', 'Known, solid: it holds for a week or longer. That takes reviews on different days.'],
  ['automatic', 'Automatic, shine: known, and said 3 times in 2 calls before Mira said it.']
];

export const home = {
  /** The tab's title and the switch between its two areas. */
  pageHead() {
    const area = (label, current, show) => button(label, show, { 'aria-pressed': String(current), 'data-key': `area-${label}` });
    const inSentences = this.view === 'sentences';
    return [
      h('header', { class: 'bst-head' },
        h('h2', { class: 'bst-display', lang: 'de' }, 'Bausteine'),
        h('p', { class: 'bst-muted' }, 'German in chunks, built like bricks.')),
      h('div', { class: 'bst-sets', role: 'group', 'aria-label': 'Area' },
        area('Sets', !inSentences, () => this.showHome()),
        area('Sentences', inSentences, () => this.showSentences()))
    ];
  },

  renderHome() {
    const set = this.currentSet();
    const { due, fresh, size } = roundCounts(set);
    if (this.legendOpen === undefined) this.legendOpen = firstVisit();
    const counts = due || fresh ? `${due} due · ${fresh} new` : 'Nothing due. A free round will not move bricks ahead.';
    return [
      ...this.pageHead(),
      h('div', { class: 'bst-sets', role: 'group', 'aria-label': 'Chunk sets' },
        this.data.sets.map(item => button(german(item.title), () => this.chooseSet(item.id), {
          'aria-pressed': String(item.id === set.id)
        }))),
      h('div', { class: 'bst-actions' },
        button(size ? `Start round · ${size} bricks` : 'Free round', () => this.startRound(), { primary: true, 'data-focus': '' }),
        button('Talk with Mira', () => this.startVoice(set.goals)),
        h('span', { class: 'bst-muted' }, counts)),
      window.Bausteine.BrickTray({
        title: set.title, subtitle: set.subtitle,
        chunks: set.chunks.map(chunk => cardChunk(chunk, set, this.data.level, this.data.date)),
        onSelect: chunk => this.showCard(chunk.id)
      }),
      this.renderLegend()
    ];
  },

  renderLegend() {
    const legend = h('details', { class: 'bst-legend' },
      h('summary', {}, 'How to read a brick'),
      h('p', { class: 'bst-muted' }, 'The notch is the case a brick demands; only the matching tab fits it. One stud per word.'),
      h('div', { class: 'bst-couplings' }, ['A', 'D', 'G', 'N', 'S'].map(kase => window.Bausteine.Coupling({ kase }))),
      h('ul', { class: 'bst-fills' }, FILLS.map(([mastery, text]) => h('li', {},
        window.Bausteine.Brick({ text: FILL_EXAMPLE, family: 'verb', needs: ['A'], mastery, size: 'sm' }),
        h('span', { class: 'bst-muted' }, text)))));
    legend.open = this.legendOpen;
    legend.addEventListener('toggle', () => { this.legendOpen = legend.open; });
    return legend;
  },

  chunkCard(chunk, set = this.currentSet()) {
    return window.Bausteine.ChunkCard({
      chunk: cardChunk(chunk, set, this.data.level, this.data.date),
      onSpeak: () => this.startVoice([chunk.id, ...set.goals.filter(id => id !== chunk.id)].slice(0, this.data.goal_limit)),
      onListen: () => this.app.speech.speakGerman(plainExample(chunk.example))
    });
  },

  renderCard() {
    const set = this.currentSet();
    const chunk = this.chunk(this.cardId);
    const sentences = set.sentences.filter(sentence => sentence.chunk_id === chunk.id);
    return [
      h('div', { class: 'bst-actions' }, button('Back to set', () => this.showHome(), { 'data-focus': '' })),
      this.chunkCard(chunk, set),
      chunk.verified_by ? null : h('p', { class: 'bst-muted' }, 'Case and preposition not yet checked against a dictionary.'),
      sentences.length ? h('h3', { class: 'bst-title' }, 'Word order') : null,
      sentences.map(sentence => window.Bausteine.Baseplate({
        kind: sentence.kind, sentence: sentence.sentence, gloss: sentence.gloss,
        fields: plateFields(sentence, modelFields(sentence))
      }))
    ];
  }
};
