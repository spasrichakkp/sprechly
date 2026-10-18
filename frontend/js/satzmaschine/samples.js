/* Built-in sample texts with ready-made readings (no model call needed), written in the
   same JSON shape /api/mira/satzmaschine/analyze returns. The view tests check that every
   token lies over its sentence text. */

const w = (text, translation, pos, extra = {}) => ({ text, translation, pos, case: 'NONE', lemma: '', note: '', ...extra });
const k = (role, translation, pos, tokens, extra = {}) => ({ role, translation, pos, case: 'NONE', tekamolo: '', note: '', tokens, ...extra });
const s = (paragraph, text, translation, structure, verbLogic, concepts, chunks) => ({
  id: '', paragraph, text, translation, structure, verb_logic: verbLogic, concepts, chunks, error: null,
});

const UMZUG = [
  s(1, 'Letzten Sommer ist meine Schwester mit ihrem Freund nach Berlin gezogen.',
    'Last summer my sister moved to Berlin with her boyfriend.',
    'Hauptsatz mit Inversion (Zeit auf Position 1)',
    '„Letzten Sommer“ steht auf Position 1, deshalb folgt das konjugierte Verb „ist“ direkt auf Position 2 und das Subjekt danach (Inversion). Das Partizip „gezogen“ steht am Ende: Satzklammer im Perfekt.',
    ['PERFEKT', 'INVERSION', 'ADJ_DEKL'], [
      k('Temporal (Wann?)', 'last summer', 'NOUN', [
        w('Letzten', 'last', 'ADJ', { case: 'AKK', lemma: 'letzt-', note: 'Adjektiv ohne Artikel: starke Endung -en (Akkusativ maskulin).' }),
        w('Sommer', 'summer', 'NOUN', { case: 'AKK', lemma: 'der Sommer, -' }),
      ], { case: 'AKK', tekamolo: 'T', note: 'Zeitangaben ohne Präposition stehen im Akkusativ: der Sommer → letzten Sommer.' }),
      k('Verb (Position 2)', 'has (auxiliary)', 'VERB', [
        w('ist', 'has (auxiliary)', 'VERB', { lemma: 'sein, war, ist gewesen' }),
      ], { note: 'Hilfsverb „sein“ im Perfekt: Verben der Ortsveränderung wie „ziehen“ bilden das Perfekt mit „sein“.' }),
      k('Subjekt (Wer?)', 'my sister', 'NOUN', [
        w('meine', 'my', 'ART', { case: 'NOM', lemma: 'mein' }),
        w('Schwester', 'sister', 'NOUN', { case: 'NOM', lemma: 'die Schwester, -n' }),
      ], { case: 'NOM', note: 'Das Subjekt steht hinter dem Verb, weil die Zeitangabe Position 1 besetzt.' }),
      k('Modal (Mit wem?)', 'with her boyfriend', 'PREP', [
        w('mit', 'with', 'PREP', { note: '„mit“ verlangt immer den Dativ.' }),
        w('ihrem', 'her', 'ART', { case: 'DAT', lemma: 'ihr' }),
        w('Freund', 'boyfriend', 'NOUN', { case: 'DAT', lemma: 'der Freund, -e' }),
      ], { case: 'DAT', tekamolo: 'M', note: '„mit“ + Dativ: der Freund → ihrem Freund (Dativ maskulin -em).' }),
      k('Lokal (Wohin?)', 'to Berlin', 'PREP', [
        w('nach', 'to', 'PREP', { note: '„nach“ + Dativ, bei Städten und Ländern ohne Artikel.' }),
        w('Berlin', 'Berlin', 'NOUN', { case: 'DAT', lemma: 'Berlin (Stadt, ohne Artikel)' }),
      ], { case: 'DAT', tekamolo: 'L', note: 'Wohin? Bei Städten ohne Artikel steht „nach“: nach Berlin.' }),
      k('Satzklammer-Ende (Partizip II)', 'moved', 'VERB', [
        w('gezogen', 'moved', 'VERB', { lemma: 'ziehen, zog, ist gezogen' }),
      ], { note: 'Das Partizip II steht am Satzende und schließt die Verbklammer: ist … gezogen.' }),
    ]),
  s(1, 'Weil die Mieten dort sehr hoch sind, wohnen sie in einer kleinen Wohnung.',
    'Because the rents there are very high, they live in a small flat.',
    'weil-Nebensatz + Hauptsatz',
    'Im weil-Satz steht das konjugierte Verb „sind“ am Ende. Weil der ganze Nebensatz Position 1 besetzt, steht „wohnen“ direkt danach auf Position 2 (Verb, Verb).',
    ['NEBENSATZ', 'INVERSION', 'WECHSEL', 'ADJ_DEKL'], [
      k('Subjunktion (Verb ans Ende)', 'because', 'KONJ', [
        w('Weil', 'because', 'KONJ'),
      ], { note: '„weil“ schickt das konjugierte Verb ans Ende des Nebensatzes.' }),
      k('Subjekt (Wer?)', 'the rents', 'NOUN', [
        w('die', 'the', 'ART', { case: 'NOM' }),
        w('Mieten', 'rents', 'NOUN', { case: 'NOM', lemma: 'die Miete, -n' }),
      ], { case: 'NOM', note: 'Subjekt im Plural: die Miete → die Mieten, darum „sind“ (3. Person Plural).' }),
      k('Lokal (Wo?)', 'there', 'ADV', [w('dort', 'there', 'ADV')], { tekamolo: 'L' }),
      k('Prädikativ (Wie?)', 'very high', 'ADJ', [
        w('sehr', 'very', 'ADV'),
        w('hoch', 'high', 'ADJ', { lemma: 'hoch (höher, am höchsten)' }),
      ], { note: 'Nach „sein“ steht das Adjektiv ohne Endung (prädikativ).' }),
      k('Verb (Nebensatz-Ende)', 'are', 'VERB', [
        w('sind', 'are', 'VERB', { lemma: 'sein, war, ist gewesen' }),
      ], { note: 'Im Nebensatz steht das konjugierte Verb ganz am Ende.' }),
      k('Verb (Position 2)', 'live', 'VERB', [
        w('wohnen', 'live', 'VERB', { lemma: 'wohnen, wohnte, hat gewohnt' }),
      ], { note: 'Der Nebensatz zählt als Position 1, darum folgt sofort das Verb.' }),
      k('Subjekt (Wer?)', 'they', 'PRON', [w('sie', 'they', 'PRON', { case: 'NOM' })], { case: 'NOM' }),
      k('Lokal (Wo?)', 'in a small flat', 'PREP', [
        w('in', 'in', 'PREP', { note: 'Wechselpräposition: Wo? → Dativ, Wohin? → Akkusativ.' }),
        w('einer', 'a', 'ART', { case: 'DAT', lemma: 'ein' }),
        w('kleinen', 'small', 'ADJ', { case: 'DAT', lemma: 'klein', note: 'Nach „einer“ (Dativ feminin) endet das Adjektiv auf -en.' }),
        w('Wohnung', 'flat', 'NOUN', { case: 'DAT', lemma: 'die Wohnung, -en' }),
      ], { case: 'DAT', tekamolo: 'L', note: '„in“ ist eine Wechselpräposition. Wo wohnen sie? → Dativ: in einer kleinen Wohnung.' }),
    ]),
  s(2, 'Am Wochenende rufe ich sie oft an, um von ihrem neuen Leben zu hören.',
    'At the weekend I often call her to hear about her new life.',
    'Hauptsatz + um-zu-Satz',
    '„rufe“ steht auf Position 2, die Vorsilbe „an“ am Ende des Hauptsatzes (Satzklammer beim trennbaren Verb „anrufen“). Im um-zu-Satz steht „zu hören“ ganz am Ende.',
    ['TRENNBAR', 'INFINITIV', 'INVERSION', 'ADJ_DEKL', 'PRAEP_VERB'], [
      k('Temporal (Wann?)', 'at the weekend', 'PREP', [
        w('Am', 'at the', 'PREP', { case: 'DAT', note: '„am“ = „an dem“.' }),
        w('Wochenende', 'weekend', 'NOUN', { case: 'DAT', lemma: 'das Wochenende, -n' }),
      ], { case: 'DAT', tekamolo: 'T', note: 'Zeitpunkt mit „an“ + Dativ: am Wochenende, am Montag.' }),
      k('Verb (Position 2)', 'call', 'VERB', [
        w('rufe', 'call', 'VERB', { lemma: 'anrufen, rief an, hat angerufen', note: 'Trennbares Verb: rufe … an.' }),
      ], { note: 'Bei trennbaren Verben steht nur der Stamm auf Position 2.' }),
      k('Subjekt (Wer?)', 'I', 'PRON', [w('ich', 'I', 'PRON', { case: 'NOM' })], { case: 'NOM' }),
      k('Akkusativobjekt (Wen?)', 'her', 'PRON', [w('sie', 'her', 'PRON', { case: 'AKK', lemma: 'sie (Akkusativ: sie)' })],
        { case: 'AKK', note: '„anrufen“ verlangt den Akkusativ: Ich rufe sie an (nicht: ihr).' }),
      k('Temporal (Wie oft?)', 'often', 'ADV', [w('oft', 'often', 'ADV', { lemma: 'oft (öfter)' })], { tekamolo: 'T' }),
      k('Satzklammer-Ende (Vorsilbe)', '(prefix of anrufen)', 'VERB', [
        w('an', '(prefix of anrufen)', 'VERB'),
      ], { note: 'Die trennbare Vorsilbe steht am Ende des Hauptsatzes.' }),
      k('Konnektor (um … zu)', 'in order to', 'KONJ', [w('um', 'in order to', 'KONJ')],
        { note: '„um … zu“ + Infinitiv nennt ein Ziel (Wozu?).' }),
      k('Präpositionalobjekt (Wovon?)', 'about her new life', 'PREP', [
        w('von', 'about, from', 'PREP', { note: '„von“ verlangt immer den Dativ.' }),
        w('ihrem', 'her', 'ART', { case: 'DAT', lemma: 'ihr' }),
        w('neuen', 'new', 'ADJ', { case: 'DAT', lemma: 'neu', note: 'Nach „ihrem“ (Dativ) endet das Adjektiv auf -en.' }),
        w('Leben', 'life', 'NOUN', { case: 'DAT', lemma: 'das Leben, -' }),
      ], { case: 'DAT', note: '„hören von“ + Dativ: das Leben → von ihrem neuen Leben.' }),
      k('Infinitiv mit zu (Ende)', 'to hear', 'VERB', [
        w('zu', 'to', 'PART'),
        w('hören', 'hear', 'VERB', { lemma: 'hören, hörte, hat gehört' }),
      ], { note: 'Im um-zu-Satz steht „zu“ + Infinitiv ganz am Ende.' }),
    ]),
];

const BUERO = [
  s(1, 'Der Kollege, der neben mir sitzt, hat mir gestern einen guten Tipp gegeben.',
    'The colleague who sits next to me gave me a good tip yesterday.',
    'Hauptsatz + Relativsatz',
    'Im Relativsatz steht „sitzt“ am Ende. Der Relativsatz gehört zum Subjekt auf Position 1; danach steht „hat“ auf Position 2 und „gegeben“ am Ende (Perfekt-Klammer).',
    ['RELATIV', 'PERFEKT', 'WECHSEL', 'ADJ_DEKL', 'N_DEKL'], [
      k('Subjekt (Wer?)', 'the colleague', 'NOUN', [
        w('Der', 'the', 'ART', { case: 'NOM' }),
        w('Kollege', 'colleague', 'NOUN', { case: 'NOM', lemma: 'der Kollege, -n', note: 'n-Deklination: den / dem / des Kollegen.' }),
      ], { case: 'NOM' }),
      k('Relativpronomen (Wer?)', 'who', 'PRON', [w('der', 'who', 'PRON', { case: 'NOM' })],
        { case: 'NOM', note: 'Maskulin wie „der Kollege“ und Nominativ, weil es im Relativsatz das Subjekt ist.' }),
      k('Lokal (Wo?)', 'next to me', 'PREP', [
        w('neben', 'next to', 'PREP', { note: 'Wechselpräposition: Wo? → Dativ.' }),
        w('mir', 'me', 'PRON', { case: 'DAT', lemma: 'ich (Dativ: mir)' }),
      ], { case: 'DAT', tekamolo: 'L', note: 'Wo sitzt er? → Dativ: neben mir.' }),
      k('Verb (Relativsatz-Ende)', 'sits', 'VERB', [w('sitzt', 'sits', 'VERB', { lemma: 'sitzen, saß, hat gesessen' })],
        { note: 'Im Relativsatz steht das konjugierte Verb am Ende.' }),
      k('Verb (Position 2)', 'has', 'VERB', [w('hat', 'has', 'VERB', { lemma: 'haben, hatte, hat gehabt' })],
        { note: 'Hilfsverb „haben“ im Perfekt auf Position 2.' }),
      k('Dativobjekt (Wem?)', 'me', 'PRON', [w('mir', 'me', 'PRON', { case: 'DAT', lemma: 'ich (Dativ: mir)' })],
        { case: 'DAT', note: 'Wem gibt er den Tipp? → mir (Dativ). Die Person steht im Dativ, die Sache im Akkusativ.' }),
      k('Temporal (Wann?)', 'yesterday', 'ADV', [w('gestern', 'yesterday', 'ADV')], { tekamolo: 'T' }),
      k('Akkusativobjekt (Wen/Was?)', 'a good tip', 'NOUN', [
        w('einen', 'a', 'ART', { case: 'AKK', lemma: 'ein' }),
        w('guten', 'good', 'ADJ', { case: 'AKK', lemma: 'gut (besser, am besten)', note: 'Nach „einen“ (Akkusativ maskulin) endet das Adjektiv auf -en.' }),
        w('Tipp', 'tip', 'NOUN', { case: 'AKK', lemma: 'der Tipp, -s' }),
      ], { case: 'AKK', note: 'Was hat er gegeben? → Akkusativ: der Tipp → einen guten Tipp.' }),
      k('Satzklammer-Ende (Partizip II)', 'given', 'VERB', [w('gegeben', 'given', 'VERB', { lemma: 'geben, gab, hat gegeben' })],
        { note: 'Das Partizip II schließt die Verbklammer: hat … gegeben.' }),
    ]),
  s(1, 'Ich soll meine Präsentation früher an die Chefin schicken.',
    'I am supposed to send my presentation to the boss earlier.',
    'Hauptsatz mit Modalverb (Satzklammer)',
    'Das Modalverb „soll“ steht auf Position 2, der Infinitiv „schicken“ am Satzende: Modalverb-Klammer.',
    ['MODALVERB'], [
      k('Subjekt (Wer?)', 'I', 'PRON', [w('Ich', 'I', 'PRON', { case: 'NOM' })], { case: 'NOM' }),
      k('Modalverb (Position 2)', 'am supposed to', 'VERB', [
        w('soll', 'am supposed to', 'VERB', { lemma: 'sollen, sollte, hat gesollt' }),
      ], { note: '„sollen“: jemand anderes will es so (hier die Chefin).' }),
      k('Akkusativobjekt (Wen/Was?)', 'my presentation', 'NOUN', [
        w('meine', 'my', 'ART', { case: 'AKK', lemma: 'mein' }),
        w('Präsentation', 'presentation', 'NOUN', { case: 'AKK', lemma: 'die Präsentation, -en' }),
      ], { case: 'AKK', note: 'Was schicke ich? → Akkusativ. Feminin: die/meine bleibt im Akkusativ gleich.' }),
      k('Temporal (Wann?)', 'earlier', 'ADV', [w('früher', 'earlier', 'ADV', { lemma: 'früh (früher, am frühesten)' })], { tekamolo: 'T' }),
      k('Richtung (An wen?)', 'to the boss', 'PREP', [
        w('an', 'to', 'PREP', { note: 'Wechselpräposition mit Richtung → Akkusativ.' }),
        w('die', 'the', 'ART', { case: 'AKK' }),
        w('Chefin', 'boss (female)', 'NOUN', { case: 'AKK', lemma: 'die Chefin, -nen' }),
      ], { case: 'AKK', note: '„schicken an“ + Akkusativ: An wen? → an die Chefin.' }),
      k('Satzklammer-Ende (Infinitiv)', 'send', 'VERB', [w('schicken', 'send', 'VERB', { lemma: 'schicken, schickte, hat geschickt' })],
        { note: 'Nach einem Modalverb steht der Infinitiv ohne „zu“ am Ende.' }),
    ]),
  s(1, 'Trotz des Stresses freue ich mich auf das neue Projekt.',
    'Despite the stress, I am looking forward to the new project.',
    'Hauptsatz mit Inversion (Gegengrund auf Position 1)',
    '„Trotz des Stresses“ besetzt Position 1, darum steht „freue“ auf Position 2 vor dem Subjekt „ich“.',
    ['GENITIV', 'REFLEXIV', 'PRAEP_VERB', 'INVERSION', 'ADJ_DEKL'], [
      k('Kausal (Trotz was?)', 'despite the stress', 'PREP', [
        w('Trotz', 'despite', 'PREP', { note: '„trotz“ + Genitiv (gesprochen oft auch Dativ).' }),
        w('des', 'the', 'ART', { case: 'GEN' }),
        w('Stresses', 'stress', 'NOUN', { case: 'GEN', lemma: 'der Stress (nur Singular)', note: 'Genitiv maskulin: -es.' }),
      ], { case: 'GEN', tekamolo: 'K', note: '„trotz“ verlangt den Genitiv: der Stress → des Stresses.' }),
      k('Verb (Position 2)', 'look forward', 'VERB', [
        w('freue', 'look forward', 'VERB', { lemma: 'sich freuen, freute sich, hat sich gefreut' }),
      ], { note: 'Konjugiertes Verb auf Position 2, auch wenn Position 1 kein Subjekt ist.' }),
      k('Subjekt (Wer?)', 'I', 'PRON', [w('ich', 'I', 'PRON', { case: 'NOM' })], { case: 'NOM' }),
      k('Reflexivpronomen', 'myself', 'PRON', [w('mich', 'myself', 'PRON', { case: 'AKK', lemma: 'sich (ich → mich)' })],
        { case: 'AKK', note: '„sich freuen“ ist reflexiv: ich freue mich, du freust dich.' }),
      k('Präpositionalobjekt (Worauf?)', 'to the new project', 'PREP', [
        w('auf', 'to, on', 'PREP'),
        w('das', 'the', 'ART', { case: 'AKK' }),
        w('neue', 'new', 'ADJ', { case: 'AKK', lemma: 'neu', note: 'Nach „das“ endet das Adjektiv auf -e.' }),
        w('Projekt', 'project', 'NOUN', { case: 'AKK', lemma: 'das Projekt, -e' }),
      ], { case: 'AKK', note: '„sich freuen auf“ + Akkusativ (etwas in der Zukunft). „sich freuen über“ + Akkusativ = etwas ist schon da.' }),
    ]),
];

const sample = (id, title, sentences) => {
  const numbered = sentences.map((sentence, index) => ({ ...sentence, id: `s${index + 1}` }));
  const paragraphs = new Map();
  for (const sentence of numbered) paragraphs.set(sentence.paragraph, [...(paragraphs.get(sentence.paragraph) || []), sentence.text]);
  const text = [...paragraphs.values()].map(list => list.join(' ')).join('\n\n');
  return Object.freeze({ id, title, text, analysis: { text, sentences: numbered, cached_sentences: 0 } });
};

export const SAMPLE_PARAGRAPHS = Object.freeze([
  sample('umzug', 'Umzug nach Berlin', UMZUG),
  sample('buero', 'Im Büro', BUERO),
]);
