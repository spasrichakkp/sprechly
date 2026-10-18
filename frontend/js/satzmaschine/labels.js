/* German labels for the Satzmaschine reader: cases, word classes, TeKaMoLo, concepts and
   lenses. Pure data, no DOM. */

export const CASES = Object.freeze({
  NOM: { mark: 'N', name: 'Nominativ', question: 'Wer/Was?', line: 'durchgezogene Linie' },
  AKK: { mark: 'A', name: 'Akkusativ', question: 'Wen/Was?', line: 'doppelte Linie' },
  DAT: { mark: 'D', name: 'Dativ', question: 'Wem/Wo?', line: 'gepunktete Linie' },
  GEN: { mark: 'G', name: 'Genitiv', question: 'Wessen?', line: 'gestrichelte Linie' },
});

export const caseInfo = code => CASES[code] || null;

export const WORD_CLASSES = Object.freeze({
  VERB: 'Verb', NOUN: 'Nomen', PRON: 'Pronomen', ART: 'Artikelwort', ADJ: 'Adjektiv', ADV: 'Adverb',
  PREP: 'Präposition', KONJ: 'Konnektor', PART: 'Partikel', NUM: 'Zahlwort', OTHER: 'Wort',
});

export const wordClass = code => WORD_CLASSES[code] || WORD_CLASSES.OTHER;

export const TEKAMOLO = Object.freeze([
  ['T', 'Temporal', 'Wann? Wie oft?'],
  ['K', 'Kausal', 'Warum? Trotz was?'],
  ['M', 'Modal', 'Wie? Womit? Mit wem?'],
  ['L', 'Lokal', 'Wo? Wohin? Woher?'],
]);

export const CONCEPTS = Object.freeze({
  PERFEKT: 'Perfekt', PRAETERITUM: 'Präteritum', PLUSQUAM: 'Plusquamperfekt', FUTUR: 'Futur',
  KONJUNKTIV2: 'Konjunktiv II', PASSIV: 'Passiv', MODALVERB: 'Modalverben', TRENNBAR: 'Trennbare Verben',
  REFLEXIV: 'Reflexive Verben', NEBENSATZ: 'Nebensätze (weil, dass …)', RELATIV: 'Relativsätze',
  INFINITIV: 'zu + Infinitiv (um … zu)', INVERSION: 'Inversion (Verb vor Subjekt)', WECHSEL: 'Wechselpräpositionen',
  ADJ_DEKL: 'Adjektivendungen', N_DEKL: 'n-Deklination', GENITIV: 'Genitiv', PRAEP_VERB: 'Verben mit Präposition',
});

export const conceptLabel = code => CONCEPTS[code] || code;

export const LENSES = Object.freeze([
  ['clean', 'Lesemodus', 'Nur der Text'],
  ['cases', 'Fälle & Verben', 'Nominativ, Akkusativ, Dativ, Genitiv und Verben markieren'],
  ['tekamolo', 'TeKaMoLo', 'Zeit, Grund, Art und Ort markieren'],
  ['verbs', 'Satzklammer', 'Verben und Konnektoren hervorheben'],
]);
