/* Home page hero: a scripted, looping sample call with Mira (no audio, no network).
   Shows the voice orb states, the transcript and a Tafel correction card. */

export const SCRIPT = Object.freeze([
  { state: 'speaking', who: 'mira', text: 'Hallo! Was hast du am Wochenende gemacht?', wait: 2600 },
  { state: 'listening', who: 'you', html: 'Ich <span class="mark">habe</span> ins Kino gegangen.', wait: 2400 },
  { state: 'thinking', typing: true, wait: 1100 },
  { state: 'speaking', who: 'mira', text: 'Oh, schön! Welchen Film hast du gesehen?', card: true, wait: 4200 },
  { state: 'listening', who: 'you', text: 'Einen Krimi. Er war wirklich spannend!', hideCard: true, wait: 2400 },
  { state: 'thinking', typing: true, wait: 1000 },
  { state: 'speaking', who: 'mira', text: 'Klingt super! Mit wem warst du im Kino?', wait: 3600 },
]);

const STATE_LABEL = Object.freeze({
  idle: 'bereit',
  listening: 'hört zu …',
  thinking: 'denkt nach …',
  speaking: 'spricht …',
});

export function stateLabel(state) {
  return STATE_LABEL[state] ?? STATE_LABEL.idle;
}

function bubble(doc, step) {
  const node = doc.createElement('div');
  node.className = `bubble ${step.typing ? 'mira' : step.who}`;
  if (step.typing) node.innerHTML = '<span class="typing" aria-label="Mira denkt nach"><i></i><i></i><i></i></span>';
  else if (step.html) node.innerHTML = step.html;
  else node.textContent = step.text;
  return node;
}

export function mountHeroCall(root, win = window) {
  const doc = root.ownerDocument;
  const orb = root.querySelector('.orb');
  const status = root.querySelector('[data-call-status]');
  const feed = root.querySelector('[data-call-feed]');
  const card = root.querySelector('.tafel-card');
  const timer = root.querySelector('[data-call-timer]');
  const bars = [...root.querySelectorAll('.wave i')];
  const reduced = win.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  const setState = state => {
    orb.dataset.state = state;
    status.textContent = stateLabel(state);
  };

  if (reduced) {
    SCRIPT.filter(step => !step.typing).slice(0, 4).forEach(step => feed.append(bubble(doc, step)));
    card.classList.add('show');
    setState('speaking');
    return;
  }

  let seconds = 74;
  win.setInterval(() => {
    seconds += 1;
    timer.textContent = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
  }, 1000);
  win.setInterval(() => {
    const active = orb.dataset.state === 'speaking' || orb.dataset.state === 'listening';
    bars.forEach((bar, i) => {
      bar.style.height = active ? `${18 + Math.abs(Math.sin(Date.now() / 160 + i * 0.9)) * 70 * Math.random() + 10}%` : '14%';
    });
  }, 120);

  let index = 0;
  let typing = null;
  const run = () => {
    if (doc.hidden) {
      win.setTimeout(run, 800);
      return;
    }
    if (index >= SCRIPT.length) {
      index = 0;
      card.classList.remove('show');
      feed.querySelectorAll('.bubble').forEach(node => node.animate?.([{ opacity: 1 }, { opacity: 0 }], { duration: 400, fill: 'forwards' }));
      setState('idle');
      win.setTimeout(() => { feed.replaceChildren(); run(); }, 900);
      return;
    }
    const step = SCRIPT[index++];
    typing?.remove();
    typing = null;
    setState(step.state);
    const node = bubble(doc, step);
    if (step.typing) typing = node;
    feed.append(node);
    while (feed.children.length > 6) feed.firstElementChild.remove();
    if (step.card) win.setTimeout(() => card.classList.add('show'), 700);
    if (step.hideCard) card.classList.remove('show');
    win.setTimeout(run, step.wait);
  };
  win.setTimeout(run, 600);
}

/** Small orb in the feature grid that cycles through Mira's four states. */
export function mountOrbStates(root, win = window) {
  const orb = root.querySelector('.orb');
  const chips = [...root.querySelectorAll('[data-state-chip]')];
  const order = ['idle', 'listening', 'thinking', 'speaking'];
  let i = 0;
  const tick = () => {
    const state = order[i++ % order.length];
    orb.dataset.state = state;
    chips.forEach(chip => chip.classList.toggle('on', chip.dataset.stateChip === state));
  };
  tick();
  if (!win.matchMedia?.('(prefers-reduced-motion: reduce)').matches) win.setInterval(tick, 1800);
}

if (typeof document !== 'undefined') {
  const hero = document.querySelector('[data-hero-call]');
  if (hero) mountHeroCall(hero);
  const states = document.querySelector('[data-orb-states]');
  if (states) mountOrbStates(states);
}
