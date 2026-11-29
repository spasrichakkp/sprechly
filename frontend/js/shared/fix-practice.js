/* "Wie ist es richtig?": the learner fixes their own mistake before seeing Mira's fix.
   One widget for the chat corrections, the Tafel cards, the B1/B2 report and the review
   cards. It follows the hint ladder: 1 the rule, 2 a sentence frame, 3 the solution. The
   check is a comparison with Mira's fix (shared/answer-check.js), so after a "no" the
   learner can compare and keep their own wording. The end of each practice is logged for
   the "Heute" plan (shared/practice-log.js); review cards log their rating instead. */
import { escapeHTML } from './html.js';
import { answerTokens, checkAnswer, diffTokens, practiceHints } from './answer-check.js';
import { locatePhrase } from './practice-tasks.js';
import { dictationSupported, startDictation } from './dictation.js';
import { logPracticeResult, newPracticeId } from './practice-log.js';

let widgetCount = 0;

/** The sentence with one phrase wrapped in <mark>, everything escaped. */
export function markPhrase(sentence, phrase, className) {
  const text = String(sentence ?? '');
  const span = phrase ? locatePhrase(text, phrase) : null;
  if (!span) return escapeHTML(text);
  return `${escapeHTML(text.slice(0, span.start))}<mark class="${className}">${escapeHTML(text.slice(span.start, span.end))}</mark>${escapeHTML(text.slice(span.end))}`;
}

const tokensHtml = (tokens, className) => tokens
  .map(token => (token.changed ? `<span class="${className}">${escapeHTML(token.text)}</span>` : escapeHTML(token.text)))
  .join(' ');

function feedbackText(result, task, hintsLeft) {
  const more = hintsLeft ? ' oder nimm einen Tipp' : ' oder sieh dir die Lösung an';
  if (result.verdict === 'empty') return 'Schreib oder sprich zuerst deine Korrektur.';
  if (result.verdict === 'close') {
    if (result.reason === 'case') {
      return /^\p{Lu}/u.test(result.token || '')
        ? 'Fast! Achte auf Groß- und Kleinschreibung: Nomen schreibt man groß.'
        : 'Fast! Achte auf Groß- und Kleinschreibung.';
    }
    if (result.reason === 'umlaut') return `Fast! In „${result.token}“ fehlt ein Umlaut (ä, ö, ü).`;
    // One letter off in a word the fix did not touch: a typo, or a valid variant (gerne/gern).
    return `Fast! Nur „${result.token}“ ist anders als bei Mira – vertippt? Sonst vergleiche mit der Lösung.`;
  }
  if (result.reason === 'unchanged') return 'Das ist noch die ursprüngliche Form. Was muss sich ändern?';
  return task.kind === 'sentence'
    ? `Das ist anders als Miras Formulierung. Versuch es noch einmal${more}.`
    : `Noch nicht. Versuch es noch einmal${more}.`;
}

function successText(result, hintsUsed, attempts) {
  const base = hintsUsed ? '✓ Richtig – mit Tipp.' : attempts > 1 ? '✓ Richtig – im zweiten Anlauf.' : '✓ Richtig!';
  if (result.reason === 'umlaut') return `${base} Mit Umlaut: „${result.token}“.`;
  if (result.reason === 'comma') return `${base} Achte noch auf das Komma.`;
  return base;
}

/**
 * Renders the practice into container and returns { reveal({ quiet }), destroy() }.
 * options: showPrompt (the learner's sentence above the input), showSolution (Mira's fix,
 * its sentence and example once done; the review card shows its own back instead),
 * finalOnWrong (a review card: one try, a near miss may be corrected), autofocus,
 * onChange(result) with { outcome, done, hintsUsed, attempts, answer }, speak(text),
 * canDictate() (false while a live call holds the microphone), log (send the result to
 * the server; false for review cards, whose rating is saved instead).
 */
export function mountFixPractice(container, task, options = {}) {
  const {
    showPrompt = true,
    showSolution = true,
    finalOnWrong = false,
    autofocus = false,
    onChange = () => {},
    speak = text => window.miraApp?.speech?.speakTextDirect?.(text, 0.85),
    canDictate = () => !window.miraApp?.speech?.isLiveSession,
    log = true
  } = options;
  const id = `fx-${++widgetCount}`;
  const practiceId = newPracticeId();
  const hints = practiceHints(task);
  const isSentence = task.kind === 'sentence';
  const state = { done: false, outcome: 'open', hintsUsed: 0, attempts: 0, answer: '', dictated: null, listening: null };

  const prompt = !showPrompt ? '' : isSentence
    ? `<p class="fx-prompt"><span class="fx-prompt-label">So wurde es erkannt</span>${escapeHTML(task.sentence)}</p>`
    : `<p class="fx-prompt"><span class="fx-prompt-label">Dein Satz</span>${task.sentence ? markPhrase(task.sentence, task.wrong, 'fx-wrong') : `<mark class="fx-wrong">${escapeHTML(task.wrong)}</mark>`}</p>`;
  container.innerHTML = `
    <div class="fx" data-state="open">
      ${prompt}
      <form class="fx-form" novalidate>
        <label class="fx-label" for="${id}">${isSentence ? 'Wie klingt der Satz richtig?' : `Wie ist „${escapeHTML(task.wrong)}“ richtig?`}</label>
        <div class="fx-row">
          <input class="fx-input" id="${id}" type="text" lang="de" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="${isSentence ? 'Dein verbesserter Satz …' : 'Deine Korrektur …'}">
          <button class="fx-mic" type="button" aria-label="Antwort sprechen" title="Antwort sprechen (du kannst den erkannten Text danach bearbeiten)" ${dictationSupported() ? '' : 'hidden'}>🎙️</button>
          <button class="fx-check" type="submit">Prüfen</button>
        </div>
      </form>
      <ol class="fx-hints" hidden></ol>
      <div class="fx-tools">
        <button class="fx-hint" type="button">💡 Tipp 1 von ${hints.length}</button>
        <button class="fx-reveal" type="button">Lösung zeigen</button>
      </div>
      <p class="fx-feedback" role="status" aria-live="polite"></p>
      <div class="fx-result" hidden></div>
    </div>`;

  const root = container.querySelector('.fx');
  const input = root.querySelector('.fx-input');
  const mic = root.querySelector('.fx-mic');
  const hintButton = root.querySelector('.fx-hint');
  const hintList = root.querySelector('.fx-hints');
  const feedback = root.querySelector('.fx-feedback');
  const resultBox = root.querySelector('.fx-result');

  const say = (text, tone = 'info') => {
    feedback.textContent = text;
    feedback.dataset.tone = tone;
  };
  const report = () => {
    // A turned-over review card ("flipped") is no practice result of its own.
    if (log && state.done && state.outcome !== 'flipped') logPracticeResult(practiceId, state, task);
    onChange({ outcome: state.outcome, done: state.done, hintsUsed: state.hintsUsed, attempts: state.attempts, answer: state.answer });
  };

  function stopListening() {
    state.listening?.stop();
    state.listening = null;
    mic.classList.remove('is-listening');
  }

  function renderResult() {
    const solutionSentence = (task.sentences || [])[0];
    const given = answerTokens(state.answer);
    const compare = state.answer && state.outcome !== 'correct' && state.outcome !== 'accepted';
    const diff = compare ? diffTokens(given, answerTokens(task.right)) : null;
    const listenText = solutionSentence || task.right;
    const listen = '<button class="fx-listen" type="button" aria-label="Lösung anhören" title="Anhören">🔊</button>';
    // After a different answer, Mira's fix is shown once, word by word beside the learner's.
    resultBox.innerHTML = `
      ${diff ? `
        <div class="fx-compare">
          <p><span class="fx-prompt-label">Deine Antwort</span>${tokensHtml(diff.given, 'fx-diff-given')}</p>
          <p><span class="fx-prompt-label">Miras Lösung</span>${tokensHtml(diff.right, 'fx-diff-right')}${showSolution ? listen : ''}</p>
          <p class="fx-compare-note">Miras Lösung ist eine richtige Form, nicht immer die einzige.</p>
          <button class="fx-accept" type="button">Meine Antwort passt auch</button>
        </div>` : showSolution ? `
        <p class="fx-solution"><span class="fx-prompt-label">Miras Lösung</span><strong>${escapeHTML(task.right)}</strong>${listen}</p>` : ''}
      ${showSolution && !isSentence && solutionSentence ? `<p class="fx-solution-sentence">${markPhrase(solutionSentence, task.right, 'fx-right')}</p>` : ''}
      ${showSolution && task.example ? `<p class="fx-example"><span aria-hidden="true">✓</span> ${escapeHTML(task.example)}</p>` : ''}
      ${showSolution && task.followUp ? `<p class="fx-follow-up"><span class="fx-prompt-label">Weiterüben</span>${escapeHTML(task.followUp)}</p>` : ''}`;
    resultBox.hidden = !resultBox.innerHTML.trim();
    resultBox.querySelector('.fx-listen')?.addEventListener('click', () => speak(listenText));
    resultBox.querySelector('.fx-accept')?.addEventListener('click', event => {
      state.outcome = 'accepted';
      event.currentTarget.closest('.fx-compare')?.classList.add('is-accepted');
      event.currentTarget.remove();
      say('Gut – du hast deine Antwort selbst als richtig gewertet.', 'success');
      root.dataset.state = 'accepted';
      report();
    });
  }

  function finish(outcome) {
    stopListening();
    state.done = true;
    state.outcome = outcome;
    root.dataset.state = outcome;
    input.disabled = true;
    root.querySelectorAll('.fx-check, .fx-mic, .fx-hint, .fx-reveal').forEach(button => { button.disabled = true; });
    root.querySelector('.fx-tools').hidden = true;
    renderResult();
    report();
  }

  function check() {
    if (state.done) return;
    stopListening();
    const value = input.value.trim();
    const result = checkAnswer(value, task, { spoken: state.dictated !== null && value === state.dictated });
    if (result.verdict === 'empty') { say(feedbackText(result, task, true)); input.focus(); return; }
    state.attempts += 1;
    state.answer = value;
    if (result.verdict === 'correct') {
      say(successText(result, state.hintsUsed, state.attempts), 'success');
      finish('correct');
      return;
    }
    if (result.verdict === 'wrong' && finalOnWrong) {
      say(result.reason === 'unchanged'
        ? 'Das ist noch die ursprüngliche Form – vergleiche mit Miras Lösung.'
        : 'Noch nicht – vergleiche mit Miras Lösung.', 'error');
      finish('wrong');
      return;
    }
    say(feedbackText(result, task, state.hintsUsed < hints.length), result.verdict === 'close' ? 'close' : 'error');
    input.focus();
    input.select();
    report();
  }

  function nextHint() {
    const hint = hints[state.hintsUsed];
    if (!hint || state.done) return;
    state.hintsUsed += 1;
    const item = document.createElement('li');
    item.className = `fx-hint-step is-${hint.kind}`;
    item.innerHTML = `<span class="fx-prompt-label">Tipp ${state.hintsUsed} · ${escapeHTML(hint.title)}</span>${escapeHTML(hint.text)}`;
    hintList.append(item);
    hintList.hidden = false;
    if (state.hintsUsed < hints.length) hintButton.textContent = `💡 Tipp ${state.hintsUsed + 1} von ${hints.length}`;
    else hintButton.hidden = true;
    input.focus();
    report();
  }

  root.querySelector('.fx-form').addEventListener('submit', event => { event.preventDefault(); check(); });
  hintButton.addEventListener('click', nextHint);
  root.querySelector('.fx-reveal').addEventListener('click', () => {
    if (input.value.trim() && !state.answer) state.answer = input.value.trim();
    say(state.hintsUsed || state.attempts ? 'Hier ist Miras Lösung.' : 'Hier ist Miras Lösung. Schreib sie dir einmal ab – so bleibt sie hängen.');
    finish('revealed');
  });
  mic.addEventListener('click', () => {
    if (state.listening) { stopListening(); return; }
    if (!canDictate()) { say('Während eines Live-Gesprächs ist das Mikrofon belegt. Schreib deine Antwort bitte.'); return; }
    mic.classList.add('is-listening');
    say('Ich höre zu …');
    state.listening = startDictation({
      onText: text => { input.value = text; },
      onError: message => say(message, 'error'),
      onEnd: text => {
        mic.classList.remove('is-listening');
        state.listening = null;
        if (!text) return;
        state.dictated = text;
        input.value = text;
        say('Prüf den erkannten Text, korrigiere ihn bei Bedarf und drück dann „Prüfen“.');
        input.focus();
      }
    });
  });
  if (autofocus) setTimeout(() => input.focus(), 30);

  return {
    reveal({ quiet = false } = {}) {
      if (state.done) return;
      if (input.value.trim() && !state.answer) state.answer = input.value.trim();
      finish(quiet ? 'flipped' : 'revealed');
    },
    destroy() {
      stopListening();
      container.innerHTML = '';
    }
  };
}
