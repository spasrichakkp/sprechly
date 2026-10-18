/* Home page demo: click a sentence block to put it in front; the verb stays in position 2
   (V2) and the subject moves behind it. A tiny, fixed sentence; the real engine is the
   Satzmaschine inside the app. */

export const BLOCKS = Object.freeze([
  Object.freeze({ id: 'ich', role: 'subject', text: 'ich' }),
  Object.freeze({ id: 'gehe', role: 'verb', text: 'gehe' }),
  Object.freeze({ id: 'heute', role: 'time', text: 'heute' }),
  Object.freeze({ id: 'lena', role: 'manner', text: 'mit Lena' }),
  Object.freeze({ id: 'kino', role: 'place', text: 'ins Kino' }),
]);

const HINTS = Object.freeze({
  ich: '<b>Neutral order.</b> Subject first, verb second.',
  heute: '<b>Time in front.</b> The subject jumps behind the verb, which stays 2nd.',
  lena: '<b>Stress on „mit Lena".</b> Still correct: the verb holds position 2.',
  kino: '<b>Stress on „ins Kino".</b> Marked, but correct German.',
  gehe: '<b>Nope, the verb stays put.</b> In a main clause it is always in position 2.',
});

/** Block order with `frontId` in the Vorfeld: front, verb, subject, then the rest. */
export function arrangement(frontId) {
  const front = BLOCKS.find(block => block.id === frontId && block.role !== 'verb') ?? BLOCKS[0];
  const verb = BLOCKS.find(block => block.role === 'verb');
  const subject = BLOCKS.find(block => block.role === 'subject');
  const rest = BLOCKS.filter(block => block !== front && block !== verb && block !== subject);
  return [front, verb, ...(front === subject ? [] : [subject]), ...rest];
}

/** Text of the sentence as shown: first word capitalised, ending with a full stop. */
export function sentenceText(frontId) {
  const words = arrangement(frontId).map(block => block.text).join(' ');
  return `${words[0].toUpperCase()}${words.slice(1)}.`;
}

export function hintFor(id) {
  return HINTS[id] ?? HINTS.ich;
}

function label(block, index) {
  return index === 0 ? block.text[0].toUpperCase() + block.text.slice(1) : block.text;
}

export function mountWordOrder(root, win = window) {
  const line = root.querySelector('[data-wo-line]');
  const hint = root.querySelector('[data-wo-hint]');
  const reduced = win.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  const nodes = new Map(BLOCKS.map(block => {
    const button = root.ownerDocument.createElement('button');
    button.type = 'button';
    button.className = 'wo-block';
    button.dataset.role = block.role;
    button.dataset.id = block.id;
    button.innerHTML = '<span class="pos"></span><span class="txt"></span>';
    return [block.id, button];
  }));
  const period = root.ownerDocument.createElement('span');
  period.className = 'wo-period';
  period.textContent = '.';

  function render(frontId, animate) {
    const before = new Map([...nodes].map(([id, node]) => [id, node.getBoundingClientRect()]));
    arrangement(frontId).forEach((block, index) => {
      const node = nodes.get(block.id);
      node.querySelector('.pos').textContent = String(index + 1);
      node.querySelector('.txt').textContent = label(block, index);
      node.setAttribute('aria-label', block.role === 'verb'
        ? `${block.text}: verb, stays in position 2`
        : `Put „${block.text}" in front`);
      line.append(node);
    });
    line.append(period);
    hint.innerHTML = hintFor(frontId);
    if (!animate || reduced) return;
    nodes.forEach((node, id) => {
      const from = before.get(id);
      const to = node.getBoundingClientRect();
      const dx = from.left - to.left;
      const dy = from.top - to.top;
      if (dx || dy) {
        node.animate?.([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: 'none' }],
          { duration: 520, easing: 'cubic-bezier(.2,.8,.2,1)' });
      }
    });
  }

  line.addEventListener('click', event => {
    const node = event.target.closest('.wo-block');
    if (!node) return;
    if (node.dataset.role === 'verb') {
      node.classList.remove('shake');
      void node.offsetWidth;
      node.classList.add('shake');
      hint.innerHTML = hintFor('gehe');
      return;
    }
    render(node.dataset.id, true);
  });
  render('ich', false);
}

if (typeof document !== 'undefined') {
  const root = document.querySelector('[data-word-order]');
  if (root) mountWordOrder(root);
}
