/* Pure logic of sentences as bricks: a sentence's plates ("plates" from the server), which
   brick is placed where in the swapping game, and the loose bricks beside it. A brick's place
   is its index in the sentence. No DOM, no network. */

const SENTENCE_END = /[.!?…]/;

const capitalised = text => text.charAt(0).toLocaleUpperCase('de-DE') + text.slice(1);

/** A brick opens a sentence at the very start and after a full stop. */
export const opensSentence = (plates, index) => index === 0 || SENTENCE_END.test(plates.bricks[index - 1].tail);

/** The text a place shows: capitalised where it opens a sentence. */
export const shownText = (plates, index, text) => (opensSentence(plates, index) ? capitalised(text) : text);

/** BrickProps of the brick in a place, with ``text`` swapped in. */
export function brickAt(plates, index, text = plates.bricks[index].text, extra = {}) {
  const { family, fills, needs, order } = plates.bricks[index];
  return {
    text: shownText(plates, index, text), family, needs, fills: fills || undefined, order: order || undefined, ...extra
  };
}

/** Where a brick can be swapped: its own word first, then the proofread alternatives. */
export function choicesAt(plates, index) {
  const brick = plates.bricks[index];
  return brick.options.length ? [{ text: brick.text, gloss: '', original: true }, ...brick.options] : [];
}

export const swappable = plates => plates.bricks.map((_, index) => index).filter(index => choicesAt(plates, index).length);

/** The sentence with every swappable place on its own word. */
export const originalChoice = plates => Object.fromEntries(swappable(plates).map(index => [index, plates.bricks[index].text]));

/** Every swappable place empty: all of its bricks are loose. */
export const scattered = plates => Object.fromEntries(swappable(plates).map(index => [index, null]));

export const fits = (plates, index, text) => choicesAt(plates, index).some(choice => choice.text === text);

export const isComplete = chosen => Object.values(chosen).every(text => text !== null);

export const isOriginal = (plates, chosen) =>
  Object.entries(chosen).every(([index, text]) => text === plates.bricks[index].text);

/** The sentence as it stands; an empty place reads "…". */
export function compose(plates, chosen = {}) {
  return plates.bricks.map((brick, index) => {
    const text = index in chosen ? chosen[index] : brick.text;
    return `${text === null ? '…' : shownText(plates, index, text)}${brick.tail}`;
  }).join(' ');
}

// A small stable hash: loose bricks keep their order and tilt however often they are redrawn.
function hash(text) {
  let value = 2166136261;
  for (const letter of text) value = Math.imul(value ^ letter.codePointAt(0), 16777619);
  return value >>> 0;
}

/** The bricks that are not placed, strewn in a mixed order, each with its tilt in degrees
    and its drop in pixels. */
export function looseBricks(plates, chosen) {
  return swappable(plates)
    .flatMap(index => choicesAt(plates, index).map((choice, number) => ({ ...choice, index, key: `${index}-${number}` })))
    .filter(brick => chosen[brick.index] !== brick.text)
    .map(brick => {
      const seed = hash(`${brick.key}:${brick.text}`);
      return { ...brick, seed, tilt: (seed % 13) - 6, drop: (seed >>> 8) % 15 };
    })
    .sort((a, b) => a.seed - b.seed);
}

const KIND_LABELS = {
  main: 'Hauptsatz · Verb auf Position 2',
  sub: 'Nebensatz · Verb am Ende'
};

/** The plate's caption. A verb-first clause is a question only if its sentence ends with a
    question mark, which may come after a following Nebensatz. */
export function kindLabel(plates, clause) {
  if (clause.leads) return 'Hauptsatz · Vorfeld: der Nebensatz davor';
  if (KIND_LABELS[clause.kind]) return KIND_LABELS[clause.kind];
  const last = Math.max(...Object.values(clause.fields).flat());
  const ending = plates.bricks.slice(last).find(brick => SENTENCE_END.test(brick.tail));
  return ending?.tail.includes('?') ? 'Ja/Nein-Frage · Verb auf Position 1' : 'Verb auf Position 1';
}

/** What a sentence list shows, to repaint only when something changed. */
export const listSignature = list => JSON.stringify([
  list.pending, list.earlier,
  list.sentences.map(item => [item.id, item.said_at, item.plates?.checked ?? null, Boolean(item.plates)])
]);
