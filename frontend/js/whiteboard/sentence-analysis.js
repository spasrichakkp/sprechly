/* A sentence as tokens: what changed in a correction and its verb frame (Satzklammer). */
import { escapeHTML as escapeHtml } from '../shared/html.js';

export function splitSentenceTokens(sentence) {
  return String(sentence || '').trim().split(/\s+/).filter(Boolean);
}

export function normalizeSentenceToken(token) {
  return String(token || '').replace(/^["'„“”([{]+|["'„“”.,!?;:)}\]]+$/g, '').toLocaleLowerCase('de-DE');
}

export function findChangedSentenceTokens(originalTokens, correctedTokens) {
  const left = originalTokens.map(normalizeSentenceToken);
  const right = correctedTokens.map(normalizeSentenceToken);
  let prefixLength = 0;
  while (
    prefixLength < left.length &&
    prefixLength < right.length &&
    left[prefixLength] && left[prefixLength] === right[prefixLength]
  ) prefixLength++;

  let suffixLength = 0;
  while (
    suffixLength < left.length - prefixLength &&
    suffixLength < right.length - prefixLength &&
    left[left.length - 1 - suffixLength] &&
    left[left.length - 1 - suffixLength] === right[right.length - 1 - suffixLength]
  ) suffixLength++;

  return {
    original: new Set(originalTokens.map((_, index) => index).filter(
      index => index >= prefixLength && index < left.length - suffixLength
    )),
    corrected: new Set(correctedTokens.map((_, index) => index).filter(
      index => index >= prefixLength && index < right.length - suffixLength
    ))
  };
}

export function renderDiffTokens(tokens, changedTokens, className) {
  if (!tokens.length) return '<span class="wb-focus-empty">Kein Satz übermittelt</span>';
  return tokens.map((token, index) => `
    <span class="wb-diff-token ${changedTokens.has(index) ? className : ''}">${escapeHtml(token)}</span>
  `).join(' ');
}

export function identifyVerbFrame(sentence) {
  const tokens = splitSentenceTokens(sentence);
  const clean = tokens.map(token => normalizeSentenceToken(token));
  const last = clean.at(-1) || '';
  const modalVerbs = new Set([
    'kann', 'kannst', 'können', 'könnt', 'konnte', 'konnten',
    'muss', 'musst', 'müssen', 'müsst', 'musste', 'mussten',
    'will', 'willst', 'wollen', 'wollt', 'wollte', 'wollten',
    'soll', 'sollst', 'sollen', 'sollt', 'sollte', 'sollten',
    'darf', 'darfst', 'dürfen', 'dürft', 'durfte', 'durften',
    'mag', 'mögen', 'möchte', 'möchtest', 'möchten', 'möchtet'
  ]);
  const auxiliaries = new Set([
    'habe', 'hast', 'hat', 'haben', 'habt', 'hatte', 'hatten',
    'bin', 'bist', 'ist', 'sind', 'seid', 'war', 'waren'
  ]);
  const subordinateMarkers = new Set(['weil', 'dass', 'wenn', 'obwohl', 'damit', 'nachdem', 'bevor']);
  const irregularPrefixedParticiples = new Set([
    'besucht', 'bestellt', 'bezahlt', 'benutzt', 'bekommen', 'erklärt', 'erzählt',
    'erledigt', 'erfahren', 'verkauft', 'verdient', 'verstanden', 'verloren',
    'verbracht', 'versucht', 'entschieden', 'empfohlen', 'erlaubt'
  ]);

  if (tokens.length >= 3 && subordinateMarkers.has(clean[0])) {
    return {
      leftLabel: 'Nebensatz-Einleitung',
      left: tokens[0],
      middleLabel: 'Satzinhalt',
      middle: tokens.slice(1, -1).join(' '),
      rightLabel: 'Finites Verb am Ende',
      right: tokens.at(-1),
      caption: 'Die Einleitung öffnet den Nebensatz; das finite Verb steht am Schluss.'
    };
  }

  const modalIndex = clean.findIndex((word, index) => modalVerbs.has(word) && index < clean.length - 1);
  if (
    modalIndex >= 0 &&
    tokens.length >= modalIndex + 2 &&
    /(?:en|sein|tun)[.!?;:]?$/.test(last)
  ) {
    const right = clean.at(-2) === 'zu' ? tokens.slice(-2).join(' ') : tokens.at(-1);
    const middleEnd = clean.at(-2) === 'zu' ? -2 : -1;
    return {
      leftLabel: 'Modalverb · Klammer auf',
      left: tokens[modalIndex],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(modalIndex + 1, middleEnd).join(' '),
      rightLabel: 'Infinitiv · Klammer zu',
      right,
      caption: 'Das finite Modalverb steht früh; der Infinitiv schließt die Verbklammer am Satzende.'
    };
  }

  const auxiliaryIndex = clean.findIndex((word, index) => auxiliaries.has(word) && index < clean.length - 1);
  const hasParticipleEnding =
    /^(?:ge\w+|[a-zäöüß]+ge\w+)(?:t|en)$/i.test(last) ||
    /iert$/i.test(last) ||
    irregularPrefixedParticiples.has(last);
  if (
    auxiliaryIndex >= 0 &&
    tokens.length >= auxiliaryIndex + 2 &&
    hasParticipleEnding
  ) {
    return {
      leftLabel: 'Hilfsverb · Klammer auf',
      left: tokens[auxiliaryIndex],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(auxiliaryIndex + 1, -1).join(' '),
      rightLabel: 'Partizip II · Klammer zu',
      right: tokens.at(-1),
      caption: 'Das finite Hilfsverb steht links; das Partizip II schließt die Verbklammer.'
    };
  }

  const separablePrefixes = new Set(['ab', 'an', 'auf', 'aus', 'ein', 'mit', 'nach', 'vor', 'zu', 'zurück', 'zusammen', 'vorbei']);
  if (tokens.length >= 4 && separablePrefixes.has(last.replace(/[.!?;:]$/, ''))) {
    return {
      leftLabel: 'Finites Verb · Klammer auf',
      left: tokens[1],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(2, -1).join(' '),
      rightLabel: 'Trennbares Präfix · Klammer zu',
      right: tokens.at(-1),
      caption: 'Bei diesem trennbaren Verb steht das Präfix am Satzende.'
    };
  }

  return null;
}
