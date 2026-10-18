/* Home page demo of Mira's hint ladder: a wrong answer earns a small clue, then a
   sentence frame, then the worked example. Never the answer straight away. */

export const QUESTIONS = Object.freeze([
  Object.freeze({
    before: 'Ich warte',
    after: 'den Bus.',
    options: Object.freeze(['für', 'auf', 'an', 'zu']),
    answer: 'auf',
    clues: Object.freeze([
      '„warten" always takes one fixed preposition, followed by the accusative.',
      'Frame: Ich warte a… den Bus. Like English „wait ___", but not „for".',
      'Ich warte auf den Bus. → warten auf + Akkusativ.',
    ]),
    praise: 'Genau! warten auf + Akkusativ: Ich warte auf den Bus.',
  }),
  Object.freeze({
    before: 'Gestern',
    after: 'ich nach Berlin gefahren.',
    options: Object.freeze(['habe', 'bin', 'war', 'wurde']),
    answer: 'bin',
    clues: Object.freeze([
      'This is the Perfekt. Verbs of movement pick a different helper verb.',
      'Frame: fahren, gehen, kommen → ich … gefahren / gegangen / gekommen.',
      'Gestern bin ich nach Berlin gefahren. → Bewegung: Perfekt mit „sein".',
    ]),
    praise: 'Richtig! Bewegung von A nach B: Perfekt mit „sein".',
  }),
  Object.freeze({
    before: 'Das ist',
    after: 'Tisch.',
    options: Object.freeze(['die', 'das', 'der', 'den']),
    answer: 'der',
    clues: Object.freeze([
      'After „Das ist …" you need the nominative, so no case change.',
      'Frame: Plural „die Tische" (-e), like „der Stuhl, die Stühle". Masculine or neuter?',
      'Das ist der Tisch. → der Tisch, die Tische. Learn the article with the noun.',
    ]),
    praise: 'Super! der Tisch, die Tische. Article and plural, learned together.',
  }),
]);

/** One question's state: each wrong option climbs one rung; the third shows the example. */
export function createLadder(question) {
  let wrong = 0;
  let solved = false;
  return {
    get rung() { return wrong; },
    get solved() { return solved; },
    attempt(option) {
      if (solved) return { result: 'done' };
      if (option === question.answer) {
        solved = true;
        return { result: 'correct', message: question.praise };
      }
      wrong = Math.min(wrong + 1, question.clues.length);
      const reveal = wrong >= question.clues.length;
      if (reveal) solved = true;
      return { result: reveal ? 'reveal' : 'hint', rung: wrong, message: question.clues[wrong - 1] };
    },
  };
}

const RUNG_NAMES = ['Clue 1 · small hint', 'Clue 2 · sentence frame', 'Clue 3 · worked example'];

export function mountHintLadder(root) {
  const doc = root.ownerDocument;
  const q = root.querySelector('[data-ladder-q]');
  const options = root.querySelector('[data-ladder-options]');
  const rungs = root.querySelector('[data-ladder-rungs]');
  const say = root.querySelector('[data-ladder-say]');
  const next = root.querySelector('[data-ladder-next]');
  let index = 0;

  function speak(tag, text) {
    const bubble = doc.createElement('p');
    if (tag) {
      const small = doc.createElement('small');
      small.textContent = tag;
      bubble.append(small);
    }
    bubble.append(text);
    say.querySelector('p')?.remove();
    say.append(bubble);
  }

  function show() {
    const question = QUESTIONS[index];
    const ladder = createLadder(question);
    q.replaceChildren(`${question.before} `, Object.assign(doc.createElement('span'), { className: 'gap', textContent: '___' }), ` ${question.after}`);
    rungs.className = 'ladder-rungs';
    rungs.querySelectorAll('span').forEach(span => span.classList.remove('on'));
    next.hidden = true;
    speak('', 'Which word fits? Take a guess. A wrong answer only gets you a hint.');
    options.replaceChildren(...question.options.map(option => {
      const button = doc.createElement('button');
      button.type = 'button';
      button.textContent = option;
      button.addEventListener('click', () => {
        const outcome = ladder.attempt(option);
        if (outcome.result === 'done') return;
        if (outcome.result === 'correct' || outcome.result === 'reveal') {
          q.querySelector('.gap').textContent = question.answer;
          options.querySelectorAll('button').forEach(other => {
            other.disabled = true;
            if (other.textContent === question.answer) other.classList.add('right');
          });
          next.hidden = false;
        }
        if (outcome.result === 'correct') {
          rungs.classList.add('done');
          speak('', outcome.message);
          return;
        }
        button.classList.add('wrong');
        button.disabled = true;
        rungs.querySelectorAll('span')[outcome.rung - 1]?.classList.add('on');
        speak(RUNG_NAMES[outcome.rung - 1], outcome.message);
      });
      return button;
    }));
  }

  next.addEventListener('click', () => {
    index = (index + 1) % QUESTIONS.length;
    show();
  });
  show();
}

if (typeof document !== 'undefined') {
  const root = document.querySelector('[data-hint-ladder]');
  if (root) mountHintLadder(root);
}
