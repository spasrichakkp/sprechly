const EXERCISES_PER_SESSION = 5;

/* ── Helpers ──────────────────────────────────────────────── */
function masteryGain(m) { return m < 40 ? 15 : m < 70 ? 10 : 5; }
function masteryClass(m) { return m >= 80 ? 'mastered' : m >= 40 ? 'progress' : 'fresh'; }
function ringDash(m) { const c = 2 * Math.PI * 14; return `${(m / 100) * c} ${c}`; }

const LEVEL_META = {
  A1: { cls: 'a1', emoji: '🌱' },
  A2: { cls: 'a2', emoji: '📘' },
  B1: { cls: 'b1', emoji: '🎯' },
  B2: { cls: 'b2', emoji: '🔥' },
};
const TYPE_META = {
  mc:        { icon: '◉', label: 'Auswahl' },
  gap:       { icon: '✎', label: 'Lücke' },
  error:     { icon: '⚑', label: 'Fehler finden' },
  transform: { icon: '⇄', label: 'Umformen' },
};
const MC_LETTERS = ['A', 'B', 'C', 'D'];

/* ── Topics ───────────────────────────────────────────────── */
const TOPICS = [
  /* A1 */
  {
    id: 'sein-haben', name: 'sein, haben & werden', level: 'A1',
    shortDesc: 'Konjugation der Hilfsverben im Präsens',
    explanation: `<h4>sein · haben · werden – Präsens</h4>
<table class="gm-table"><tr><th></th><th>sein</th><th>haben</th><th>werden</th></tr>
<tr><td>ich</td><td>bin</td><td>habe</td><td>werde</td></tr>
<tr><td>du</td><td>bist</td><td>hast</td><td>wirst</td></tr>
<tr><td>er/sie/es</td><td>ist</td><td>hat</td><td>wird</td></tr>
<tr><td>wir/sie/Sie</td><td>sind</td><td>haben</td><td>werden</td></tr>
<tr><td>ihr</td><td>seid</td><td>habt</td><td>werdet</td></tr></table>
<p>⚠️ Alter → <b>sein</b>: <em>Ich bin 25 Jahre alt.</em> (nicht „habe"!)</p>
<p>⚠️ Hunger/Durst → <b>haben</b>: <em>Ich habe Hunger.</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Ich ___ Student aus München.', hint: 'Identität → sein', options: ['habe', 'bin', 'werde', 'bist'], answer: 1, explain: '<b>bin</b> – 1. Ps. Sg. von „sein".' },
      { type: 'mc', prompt: 'Er ___ ein neues Fahrrad.', hint: 'Besitz → haben', options: ['ist', 'bin', 'hat', 'wird'], answer: 2, explain: '<b>hat</b> – 3. Ps. Sg. von „haben".' },
      { type: 'gap', prompt: 'Wir ___ heute sehr glücklich.', hint: '1. Ps. Pl. von sein', answer: 'sind', explain: '<b>sind</b> – 1. Ps. Pl. von „sein".' },
      { type: 'gap', prompt: 'Ihr ___ noch Hunger?', hint: '2. Ps. Pl. von haben', answer: 'habt', explain: '<b>habt</b> – 2. Ps. Pl. von „haben".' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich habe 25 Jahre alt.', answer: 'Ich bin 25 Jahre alt.', hint: 'Alter: sein oder haben?', explain: 'Alter → <b>bin</b>. Auf Deutsch: „Ich <b>bin</b> … Jahre alt."' },
      { type: 'mc', prompt: '___ du aus Österreich?', hint: '2. Ps. Sg. von sein', options: ['Hast', 'Ist', 'Bist', 'Habt'], answer: 2, explain: '<b>Bist</b> – 2. Ps. Sg. von „sein".' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Sie ist Hunger.', answer: 'Sie hat Hunger.', hint: 'Hunger → sein oder haben?', explain: 'Hunger → <b>hat</b>. „Hunger/Durst/Angst haben".' },
      { type: 'mc', prompt: 'Das Kind ___ krank.', hint: '3. Ps. Sg. von sein', options: ['ist', 'hat', 'wird', 'habt'], answer: 0, explain: '<b>ist</b> – 3. Ps. Sg. von „sein".' },
    ]
  },
  {
    id: 'negation', name: 'Negation: nicht / kein', level: 'A1',
    shortDesc: 'Sätze korrekt verneinen',
    explanation: `<h4>nicht vs. kein</h4>
<p><b>nicht</b> → verneit Verben, Adjektive, Adverbien, Eigennamen<br>
<em>Er schläft <u>nicht</u>. Das ist <u>nicht</u> schön.</em></p>
<p><b>kein/keine/keinen</b> → verneit Nomen (ersetzt un- oder keinen Artikel)<br>
<em>Ich habe <u>kein</u> Auto. Sie hat <u>keine</u> Zeit. Er hat <u>keinen</u> Hunger.</em></p>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td>Nom.</td><td>kein</td><td>keine</td><td>kein</td><td>keine</td></tr>
<tr><td>Akk.</td><td>keinen</td><td>keine</td><td>kein</td><td>keine</td></tr></table>`,
    exercises: [
      { type: 'mc', prompt: 'Ich trinke ___ Kaffee.', hint: 'Kaffee = Mask. Akk.', options: ['keinen', 'keine', 'nicht', 'kein'], answer: 0, explain: '<b>keinen</b> – Mask. Akk. → „kein" + -en.' },
      { type: 'mc', prompt: 'Er kommt ___ heute.', hint: 'Verneinung eines Adverbs', options: ['keinen', 'keine', 'kein', 'nicht'], answer: 3, explain: '<b>nicht</b> – Adverb/Verb → „nicht".' },
      { type: 'gap', prompt: 'Das ist ___ mein Fahrrad.', hint: 'Pronomen/Besitz → nicht oder kein?', answer: 'nicht', explain: '<b>nicht</b> – Verneinung vor Possessivpronomen.' },
      { type: 'gap', prompt: 'Sie hat ___ Zeit.', hint: 'Zeit = Fem. Akk.', answer: 'keine', explain: '<b>keine</b> – Fem. Akk. von „kein".' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich habe kein Hunger.', answer: 'Ich habe keinen Hunger.', hint: 'Hunger = Maskulinum, Akkusativ', explain: '<b>keinen</b> – Mask. Akk.: „kein" → „keinen".' },
      { type: 'mc', prompt: 'Das Essen schmeckt mir ___.', hint: 'Verneinung des Verbs', options: ['nicht', 'keinen', 'keine', 'kein'], answer: 0, explain: '<b>nicht</b> – Verneinung des Verbs.' },
      { type: 'mc', prompt: 'Er hat ___ Geschwister.', hint: 'Geschwister = Plural', options: ['keinen', 'kein', 'keine', 'nicht'], answer: 2, explain: '<b>keine</b> – Plural → „keine".' },
      { type: 'transform', instruction: 'Verneine den Satz mit „kein" oder „nicht":', s1: 'Er hat ein Auto.', s2: '→ Verneinung:', answer: 'Er hat kein Auto.', hint: '"ein Auto" → Nomen → kein/keine/keinen', explain: '<b>kein Auto</b> – Nomen → „kein" ersetzt den unbestimmten Artikel.' },
    ]
  },
  {
    id: 'akkusativ-basis', name: 'Akkusativ: Artikel & Pronomen', level: 'A1',
    shortDesc: 'Akkusativobjekt erkennen und bilden',
    explanation: `<h4>Nominativ → Akkusativ</h4>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td>bestimmt</td><td>der→<b>den</b></td><td>die</td><td>das</td><td>die</td></tr>
<tr><td>unbestimmt</td><td>ein→<b>einen</b></td><td>eine</td><td>ein</td><td>–</td></tr></table>
<p>⚠️ Nur Maskulinum ändert sich: <b>der/ein → den/einen</b></p>
<p>Frage: <b>Wen? / Was?</b> → Akkusativobjekt</p>`,
    exercises: [
      { type: 'mc', prompt: 'Ich sehe ___ Mann.', hint: 'Mann = Mask., bestimmter Artikel', options: ['der', 'die', 'den', 'das'], answer: 2, explain: '<b>den</b> – Mask. Akk.: der → den.' },
      { type: 'mc', prompt: 'Sie kauft ___ Buch.', hint: 'Buch = Neutr., unbestimmter Artikel', options: ['ein', 'eine', 'einen', 'der'], answer: 0, explain: '<b>ein</b> – Neutr. Akk.: bleibt „ein".' },
      { type: 'gap', prompt: 'Er bestellt ___ Kaffee.', hint: 'Kaffee = Mask., unbestimmter Artikel', answer: 'einen', explain: '<b>einen</b> – Mask. Akk.: ein → einen.' },
      { type: 'gap', prompt: 'Ich mag ___ Film sehr.', hint: 'Film = Mask., bestimmter Artikel', answer: 'den', explain: '<b>den</b> – Mask. Akk.: der → den.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich besuche der Freund.', answer: 'Ich besuche den Freund.', hint: 'Freund = Mask. Akk.', explain: '<b>den Freund</b> – Mask. Akk.: der → den.' },
      { type: 'mc', prompt: 'Hast du ___ Bleistift?', hint: 'Bleistift = Mask., unbestimmt', options: ['einen', 'eine', 'ein', 'den'], answer: 0, explain: '<b>einen</b> – Mask. Akk.: ein → einen.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Sie liebt ein Hund.', answer: 'Sie liebt einen Hund.', hint: 'Hund = Mask. Akk.', explain: '<b>einen Hund</b> – Mask. Akk.: ein → einen.' },
      { type: 'mc', prompt: 'Wir haben ___ Katze.', hint: 'Katze = Fem., unbestimmt', options: ['einen', 'ein', 'der', 'eine'], answer: 3, explain: '<b>eine</b> – Fem. Akk. bleibt „eine".' },
    ]
  },

  /* A2 */
  {
    id: 'modalverben', name: 'Modalverben', level: 'A2',
    shortDesc: 'können, müssen, dürfen, sollen, wollen, möchten',
    explanation: `<h4>Modalverben – Präsens</h4>
<table class="gm-table"><tr><th>Infinitiv</th><th>ich</th><th>du</th><th>er/sie</th><th>Bedeutung</th></tr>
<tr><td>können</td><td>kann</td><td>kannst</td><td>kann</td><td>Fähigkeit / Möglichkeit</td></tr>
<tr><td>müssen</td><td>muss</td><td>musst</td><td>muss</td><td>Notwendigkeit</td></tr>
<tr><td>dürfen</td><td>darf</td><td>darfst</td><td>darf</td><td>Erlaubnis / Verbot</td></tr>
<tr><td>sollen</td><td>soll</td><td>sollst</td><td>soll</td><td>Auftrag / Pflicht</td></tr>
<tr><td>wollen</td><td>will</td><td>willst</td><td>will</td><td>Wille / Plan</td></tr>
<tr><td>möchten</td><td>möchte</td><td>möchtest</td><td>möchte</td><td>Wunsch (höflich)</td></tr></table>
<p>⚠️ Verbklammer: Modalverb in Position 2, Infinitiv am <b>Satzende</b>.</p>`,
    exercises: [
      { type: 'mc', prompt: 'Er ___ sehr gut Gitarre spielen.', hint: 'Fähigkeit', options: ['kann', 'muss', 'soll', 'darf'], answer: 0, explain: '<b>kann</b> – Fähigkeit → können.' },
      { type: 'mc', prompt: 'Du ___ jetzt schlafen gehen. Es ist fast Mitternacht.', hint: 'Auftrag / Empfehlung', options: ['kannst', 'sollst', 'darfst', 'willst'], answer: 1, explain: '<b>sollst</b> – Auftrag/Empfehlung → sollen.' },
      { type: 'gap', prompt: '___ ich bitte das Fenster öffnen?', hint: 'Höfliche Bitte um Erlaubnis', answer: 'Darf', explain: '<b>Darf</b> – Erlaubnis → dürfen. Höfliche Bitte.' },
      { type: 'gap', prompt: 'Ich ___ morgen früh aufstehen.', hint: 'Notwendigkeit', answer: 'muss', explain: '<b>muss</b> – Notwendigkeit → müssen.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich kann schwimmen nicht.', answer: 'Ich kann nicht schwimmen.', hint: 'Verbklammer: Infinitiv ans Satzende', explain: 'Verbklammer: Infinitiv steht am <b>Satzende</b>: „Ich kann nicht <b>schwimmen</b>."' },
      { type: 'mc', prompt: 'Sie ___ gern reisen, aber sie hat keine Zeit.', hint: 'Wunsch (höflich)', options: ['will', 'möchte', 'muss', 'soll'], answer: 1, explain: '<b>möchte</b> – höflicher Wunsch → möchten.' },
      { type: 'mc', prompt: 'Hier ___ man nicht parken.', hint: 'Verbot', options: ['will', 'muss', 'soll', 'darf'], answer: 3, explain: '<b>darf</b> – Verbot → „dürfen" (negiert).' },
      { type: 'transform', instruction: 'Forme um (Modalverb):', s1: 'Es ist verboten, hier zu rauchen.', s2: '→ „Hier ___ man nicht ___."', answer: 'Hier darf man nicht rauchen.', hint: 'Verbot → dürfen (negiert)', explain: '<b>darf … rauchen</b> – Verbot: „Hier darf man nicht rauchen."' },
    ]
  },
  {
    id: 'perfekt-sein-haben', name: 'Perfekt: sein oder haben?', level: 'A2',
    shortDesc: 'Welches Hilfsverb braucht das Partizip II?',
    explanation: `<h4>Perfekt mit haben oder sein?</h4>
<p><b>haben</b> → die meisten Verben, transitive Verben (mit Akkusativobjekt)<br>
<em>Ich habe das Buch gelesen. Sie hat geschlafen.</em></p>
<p><b>sein</b> → Verben der Bewegung/Ortsveränderung oder Zustandsveränderung:<br>
<em>fahren, gehen, kommen, fliegen, laufen, aufstehen, einschlafen, sterben…</em><br>
<em>Er ist nach Berlin gefahren. Sie ist eingeschlafen.</em></p>
<p>⚠️ Ausnahmen: <em>liegen, sitzen, stehen</em> → <b>haben</b> (im Norden oft sein)</p>`,
    exercises: [
      { type: 'mc', prompt: 'Er ___ nach Berlin gefahren.', hint: 'fahren = Bewegung', options: ['ist', 'hat', 'sind', 'haben'], answer: 0, explain: '<b>ist</b> – fahren = Bewegung → sein.' },
      { type: 'mc', prompt: 'Wir ___ das Buch gelesen.', hint: 'lesen = transitiv (mit Objekt)', options: ['sind', 'haben', 'ist', 'hat'], answer: 1, explain: '<b>haben</b> – lesen = transitiv → haben.' },
      { type: 'gap', prompt: 'Sie ___ gestern angekommen.', hint: 'ankommen = Bewegung/Zustand', answer: 'ist', explain: '<b>ist</b> – ankommen = Ortsveränderung → sein.' },
      { type: 'gap', prompt: 'Ich ___ meinen Freund angerufen.', hint: 'anrufen = transitiv', answer: 'habe', explain: '<b>habe</b> – anrufen = transitiv → haben.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er hat nach Hause gegangen.', answer: 'Er ist nach Hause gegangen.', hint: 'gehen = Bewegungsverb', explain: '<b>ist gegangen</b> – gehen = Bewegung → sein.' },
      { type: 'mc', prompt: 'Das Kind ___ um 9 Uhr eingeschlafen.', hint: 'einschlafen = Zustandsveränderung', options: ['hat', 'haben', 'ist', 'sind'], answer: 2, explain: '<b>ist</b> – einschlafen = Zustandsveränderung → sein.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich bin das Licht ausgemacht.', answer: 'Ich habe das Licht ausgemacht.', hint: 'ausmachen hat ein Akkusativobjekt', explain: '<b>habe ausgemacht</b> – ausmachen = transitiv (das Licht = Akk.) → haben.' },
      { type: 'mc', prompt: 'Sie ___ in die USA ausgewandert.', hint: 'auswandern = Ortsveränderung', options: ['hat', 'haben', 'sind', 'ist'], answer: 3, explain: '<b>ist</b> – auswandern = Ortsveränderung → sein.' },
    ]
  },
  {
    id: 'trennbare-verben', name: 'Trennbare Verben', level: 'A2',
    shortDesc: 'Präfix ans Satzende – außer im Nebensatz',
    explanation: `<h4>Trennbare Verben</h4>
<p>Im Hauptsatz: Konjugiertes Verb in Position 2, <b>Präfix ans Ende</b>.<br>
<em>Er <u>steht</u> jeden Morgen früh <u>auf</u>.</em></p>
<p>Im Nebensatz: Verb ans Ende, Präfix <b>bleibt zusammen</b>.<br>
<em>Ich weiß, dass er früh <u>aufsteht</u>.</em></p>
<p>Im Perfekt: ge- zwischen Präfix und Stamm:<br>
<em>Er ist früh <u>aufgestanden</u>.</em></p>
<p>Häufige Präfixe: <b>auf-, ab-, an-, aus-, ein-, mit-, vor-, zu-</b></p>`,
    exercises: [
      { type: 'mc', prompt: 'Er steht jeden Morgen um 6 Uhr ___.', hint: 'aufstehen → Präfix ans Ende', options: ['auf', 'aus', 'ab', 'an'], answer: 0, explain: '<b>auf</b> – aufstehen: Präfix „auf" ans Ende.' },
      { type: 'mc', prompt: 'Ruf mich bitte ___!', hint: 'anrufen → Imperativ', options: ['ab', 'aus', 'an', 'auf'], answer: 2, explain: '<b>an</b> – anrufen: Imperativ „ruf … an".' },
      { type: 'gap', prompt: 'Das Licht geht um 20 Uhr ___.', hint: 'ausgehen → Präfix', answer: 'aus', explain: '<b>aus</b> – ausgehen: Präfix „aus" ans Ende.' },
      { type: 'gap', prompt: 'Ich kaufe heute ein Hemd ___.', hint: 'einkaufen → Präfix', answer: 'ein', explain: '<b>ein</b> – einkaufen: Präfix „ein" ans Ende.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er anruft mich jeden Tag.', answer: 'Er ruft mich jeden Tag an.', hint: 'Präfix muss ans Satzende', explain: '<b>ruft … an</b> – Präfix „an" gehört ans Ende: „Er ruft … an."' },
      { type: 'mc', prompt: 'Wann fährt der Zug ___?', hint: 'abfahren → Präfix', options: ['an', 'auf', 'ein', 'ab'], answer: 3, explain: '<b>ab</b> – abfahren: Präfix „ab" ans Ende.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Sie sieht fern jeden Abend.', answer: 'Sie sieht jeden Abend fern.', hint: 'Adverbiale stehen vor dem Präfix', explain: 'Reihenfolge: „sieht <b>jeden Abend</b> fern" – Präfix steht ganz am Ende.' },
      { type: 'gap', prompt: 'Ich weiß, dass er morgen früh ___.', hint: 'aufstehen im Nebensatz', answer: 'aufsteht', explain: '<b>aufsteht</b> – Im Nebensatz: Verb ans Ende, Präfix bleibt zusammen: „aufsteht".' },
    ]
  },
  {
    id: 'adjektiv-praedikativ', name: 'Adjektive prädikativ', level: 'A2',
    shortDesc: 'Nach sein/werden: keine Endung!',
    explanation: `<h4>Prädikative Adjektive – keine Endung</h4>
<p>Nach <b>sein, werden, bleiben, wirken</b> → Adjektiv ohne Endung:<br>
<em>Der Film ist <u>lang</u>. Die Suppe ist <u>heiß</u>. Das Kind wird <u>groß</u>.</em></p>
<p>⚠️ Vergleich:</p>
<ul>
<li><b>prädikativ</b> (nach sein): Das Wetter ist <u>schön</u>. → keine Endung</li>
<li><b>attributiv</b> (vor Nomen): das <u>schöne</u> Wetter → Endung nötig</li>
</ul>`,
    exercises: [
      { type: 'mc', prompt: 'Das Essen ist sehr ___.', hint: 'Nach „ist": prädikativ', options: ['gut', 'gute', 'gutem', 'guten'], answer: 0, explain: '<b>gut</b> – prädikatives Adjektiv → keine Endung.' },
      { type: 'mc', prompt: 'Der Mann ist sehr ___.', hint: 'Nach „ist": prädikativ', options: ['müden', 'müde', 'müder', 'müdem'], answer: 1, explain: '<b>müde</b> – prädikatives Adjektiv → keine Endung.' },
      { type: 'gap', prompt: 'Die Suppe wird ___. (kalt)', hint: 'Nach „wird": prädikativ', answer: 'kalt', explain: '<b>kalt</b> – prädikatives Adjektiv → keine Endung.' },
      { type: 'gap', prompt: 'Das Buch ist sehr ___. (interessant)', hint: 'Nach „ist": prädikativ', answer: 'interessant', explain: '<b>interessant</b> – prädikatives Adjektiv → keine Endung.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Film ist langweilige.', answer: 'Der Film ist langweilig.', hint: 'Prädikatives Adjektiv braucht keine Endung', explain: '<b>langweilig</b> – prädikatives Adjektiv: keine Endung!' },
      { type: 'mc', prompt: 'Das Wetter ist heute ___.', hint: 'Nach „ist": prädikativ', options: ['schön', 'schöne', 'schönem', 'schöner'], answer: 0, explain: '<b>schön</b> – prädikatives Adjektiv → keine Endung.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Sie ist sehr intelligente.', answer: 'Sie ist sehr intelligent.', hint: 'Prädikatives Adjektiv braucht keine Endung', explain: '<b>intelligent</b> – prädikativ → keine Endung!' },
      { type: 'transform', instruction: 'Erkenne prädikativ vs. attributiv:', s1: 'ein guter Mann', s2: '→ „Der Mann ist ___."', answer: 'Der Mann ist gut.', hint: 'Prädikativ: keine Endung!', explain: '<b>gut</b> – prädikativ (nach „ist"): keine Endung.' },
    ]
  },
  {
    id: 'praepositionen-wo-wohin', name: 'Wo? / Wohin? (Dativ/Akkusativ)', level: 'A2',
    shortDesc: 'Wechselpräpositionen: Dativ (Wo?) vs. Akkusativ (Wohin?)',
    explanation: `<h4>Wechselpräpositionen</h4>
<p><b>an, auf, hinter, in, neben, über, unter, vor, zwischen</b></p>
<table class="gm-table"><tr><th></th><th>Frage</th><th>Kasus</th><th>Beispiel</th></tr>
<tr><td>Lage / Ruhe</td><td><b>Wo?</b></td><td>Dativ</td><td>Das Buch liegt auf <u>dem</u> Tisch.</td></tr>
<tr><td>Richtung / Bewegung</td><td><b>Wohin?</b></td><td>Akkusativ</td><td>Ich lege das Buch auf <u>den</u> Tisch.</td></tr></table>
<p>Trick: <em>liegen/stehen/hängen</em> → Dativ; <em>legen/stellen/hängen</em> → Akkusativ</p>`,
    exercises: [
      { type: 'mc', prompt: 'Das Buch liegt auf ___ Tisch. (m)', hint: 'Wo? → Dativ m', options: ['dem', 'den', 'die', 'der'], answer: 0, explain: '<b>dem</b> – Wo? → Dativ. Mask.: dem.' },
      { type: 'mc', prompt: 'Ich lege das Buch auf ___ Tisch. (m)', hint: 'Wohin? → Akkusativ m', options: ['dem', 'der', 'den', 'die'], answer: 2, explain: '<b>den</b> – Wohin? → Akkusativ. Mask.: den.' },
      { type: 'gap', prompt: 'Die Katze sitzt unter ___ Stuhl. (m)', hint: 'Wo? → Dativ m', answer: 'dem', explain: '<b>dem</b> – Wo? → Dativ. Mask.: dem.' },
      { type: 'gap', prompt: 'Er geht in ___ Küche. (f)', hint: 'Wohin? → Akkusativ f', answer: 'die', explain: '<b>die</b> – Wohin? → Akkusativ. Fem.: die.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das Kind sitzt auf den Stuhl.', answer: 'Das Kind sitzt auf dem Stuhl.', hint: 'Sitzen = Ruhe → Wo? → Dativ', explain: '<b>auf dem Stuhl</b> – sitzen = Ruhe → Wo? → Dativ.' },
      { type: 'mc', prompt: 'Ich hänge das Bild an ___ Wand. (f)', hint: 'Wohin? → Akkusativ f', options: ['der', 'die', 'dem', 'den'], answer: 1, explain: '<b>die</b> – Wohin? → Akkusativ. Fem.: die.' },
      { type: 'mc', prompt: 'Das Bild hängt an ___ Wand. (f)', hint: 'Wo? → Dativ f', options: ['die', 'dem', 'der', 'den'], answer: 2, explain: '<b>der</b> – Wo? → Dativ. Fem.: der.' },
      { type: 'transform', instruction: 'Wohin legst du die Zeitung?', s1: '(auf · Schreibtisch m)', s2: '→ Vollständiger Satz:', answer: 'Ich lege die Zeitung auf den Schreibtisch.', hint: 'Wohin? → Akkusativ. Mask. def.: den', explain: '<b>auf den Schreibtisch</b> – Wohin? → Akkusativ. Mask.: den.' },
    ]
  },

  /* B1 */
  {
    id: 'reflexivverben', name: 'Reflexivverben', level: 'B1',
    shortDesc: 'sich (Akk./Dativ) – Reflexivpronomen korrekt einsetzen',
    explanation: `<h4>Reflexivverben</h4>
<table class="gm-table"><tr><th>Person</th><th>Akkusativ</th><th>Dativ</th></tr>
<tr><td>ich</td><td>mich</td><td>mir</td></tr>
<tr><td>du</td><td>dich</td><td>dir</td></tr>
<tr><td>er/sie/es</td><td>sich</td><td>sich</td></tr>
<tr><td>wir</td><td>uns</td><td>uns</td></tr>
<tr><td>ihr</td><td>euch</td><td>euch</td></tr>
<tr><td>sie/Sie</td><td>sich</td><td>sich</td></tr></table>
<p>⚠️ Dativ-Reflexiv: wenn es ein <b>weiteres Akkusativobjekt</b> gibt:<br>
<em>Ich wasche <u>mir</u> die Hände.</em> (die Hände = Akk.)</p>
<p>Häufige Verben: <em>sich freuen (über/auf), sich erinnern (an), sich bewerben (um), sich beschweren (über), sich entscheiden (für), sich erholen</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Ich wasche ___ die Hände.', hint: '"die Hände" ist Akkusativobjekt → Dativ-Reflexiv', options: ['mich', 'mir', 'sich', 'uns'], answer: 1, explain: '<b>mir</b> – Dativ-Reflexiv: „die Hände" = Akk., also Reflexiv im Dativ.' },
      { type: 'mc', prompt: 'Er freut ___ sehr auf den Urlaub.', hint: 'kein weiteres Akkusativobjekt', options: ['ihm', 'ihn', 'sich', 'er'], answer: 2, explain: '<b>sich</b> – 3. Ps. Sg., kein weiteres Akk.-Objekt → Akkusativ-Reflexiv.' },
      { type: 'gap', prompt: 'Wir müssen ___ beeilen.', hint: 'sich beeilen – 1. Ps. Pl.', answer: 'uns', explain: '<b>uns</b> – 1. Ps. Pl. Reflexivpronomen.' },
      { type: 'gap', prompt: 'Sie zieht ___ die Jacke an.', hint: '"die Jacke" ist Akkusativobjekt → Dativ-Reflexiv, 3. Ps. Sg.', answer: 'sich', explain: '<b>sich</b> – Dativ-Reflexiv: „die Jacke" = Akk. Bei er/sie/es: Dativ = sich.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er erinnert sich an dem Urlaub.', answer: 'Er erinnert sich an den Urlaub.', hint: 'sich erinnern an + Akkusativ', explain: '<b>an den Urlaub</b> – sich erinnern an + <b>Akkusativ</b>: Urlaub m → den.' },
      { type: 'mc', prompt: 'Du hast ___ sehr gut erholt.', hint: 'sich erholen – kein weiteres Akkusativobjekt, 2. Ps. Sg.', options: ['dich', 'dir', 'sich', 'euch'], answer: 0, explain: '<b>dich</b> – 2. Ps. Sg. Akkusativ-Reflexiv.' },
      { type: 'mc', prompt: 'Ich bewerbe ___ um die Stelle.', hint: 'sich bewerben – 1. Ps. Sg.', options: ['mir', 'mich', 'sich', 'uns'], answer: 1, explain: '<b>mich</b> – 1. Ps. Sg. Akkusativ-Reflexiv.' },
      { type: 'transform', instruction: 'Forme mit Reflexivverb um:', s1: 'Er macht eine Beschwerde.', s2: '→ Reflexivverb (sich beschweren):', answer: 'Er beschwert sich.', hint: 'sich beschweren (über + Akk.)', explain: '<b>beschwert sich</b> – sich beschweren: 3. Ps. Sg.' },
    ]
  },
  {
    id: 'kasus-genitiv', name: 'Kasus: Genitiv & Dativ', level: 'B1',
    shortDesc: 'Genitiv (Wessen?) und Dativ (Wem?) sicher beherrschen',
    explanation: `<h4>Genitiv und Dativ</h4>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td><b>Dativ</b></td><td>dem</td><td>der</td><td>dem</td><td>den (+n)</td></tr>
<tr><td><b>Genitiv</b></td><td>des (+s)</td><td>der</td><td>des (+s)</td><td>der</td></tr></table>
<p>Genitiv-Präpositionen: <b>wegen, trotz, während, aufgrund, statt, innerhalb, außerhalb</b></p>
<p>Dativ-Verben: <b>helfen, danken, gehören, gefallen, folgen, glauben, antworten</b></p>`,
    exercises: [
      { type: 'mc', prompt: 'Das ist das Auto ___ Vaters. (m)', hint: 'Genitiv Maskulinum', options: ['den', 'dem', 'des', 'der'], answer: 2, explain: '<b>des</b> – Genitiv Mask.: des (+ -s am Nomen).' },
      { type: 'mc', prompt: 'Das Haus ___ Lehrerin ist groß. (f)', hint: 'Genitiv Femininum', options: ['den', 'dem', 'der', 'die'], answer: 2, explain: '<b>der</b> – Genitiv Fem.: der.' },
      { type: 'gap', prompt: 'Trotz ___ schlechten Wetters sind wir geblieben. (n)', hint: 'trotz + Genitiv, Neutr.', answer: 'des', explain: '<b>des</b> – trotz + Genitiv. Neutr.: des.' },
      { type: 'gap', prompt: 'Ich helfe ___ alten Mann. (m)', hint: 'helfen + Dativ, Mask.', answer: 'dem', explain: '<b>dem</b> – helfen + Dativ. Mask. Dativ: dem.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er dankt den Lehrerin.', answer: 'Er dankt der Lehrerin.', hint: 'danken + Dativ, Femininum', explain: '<b>der Lehrerin</b> – danken + Dativ. Fem. Dativ: der.' },
      { type: 'mc', prompt: 'Wegen ___ Staus bin ich zu spät. (m)', hint: 'wegen + Genitiv, Mask.', options: ['den', 'dem', 'der', 'des'], answer: 3, explain: '<b>des</b> – wegen + Genitiv. Mask.: des.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das ist das Fahrrad von meines Vaters.', answer: 'Das ist das Fahrrad meines Vaters.', hint: 'Genitiv braucht kein „von" davor', explain: '<b>meines Vaters</b> – Genitiv steht allein: kein „von" + Genitiv.' },
      { type: 'transform', instruction: 'Forme in den Genitiv um:', s1: 'Das Auto gehört dem Bruder.', s2: '→ „Das ist das Auto ___."', answer: 'Das ist das Auto des Bruders.', hint: 'Genitiv Mask.: des + -s am Nomen', explain: '<b>des Bruders</b> – Genitiv Mask.: des (Bruder + -s).' },
    ]
  },
  {
    id: 'feste-praepositionen', name: 'Feste Präpositionen bei Verben', level: 'B1',
    shortDesc: 'Verben mit fester Präposition + richtiger Kasus',
    explanation: `<h4>Feste Präpositionen</h4>
<table class="gm-table"><tr><th>Verb</th><th>Präposition</th><th>Kasus</th></tr>
<tr><td>warten</td><td>auf</td><td>Akkusativ</td></tr>
<tr><td>sich freuen (Vorfreude)</td><td>auf</td><td>Akkusativ</td></tr>
<tr><td>sich freuen (Reaktion)</td><td>über</td><td>Akkusativ</td></tr>
<tr><td>denken / sich erinnern</td><td>an</td><td>Akkusativ</td></tr>
<tr><td>träumen / abhängen</td><td>von</td><td>Dativ</td></tr>
<tr><td>sich interessieren</td><td>für</td><td>Akkusativ</td></tr>
<tr><td>sich beschäftigen / sprechen</td><td>mit</td><td>Dativ</td></tr>
<tr><td>hängen (Zuneigung)</td><td>an</td><td>Dativ</td></tr></table>`,
    exercises: [
      { type: 'mc', prompt: 'Ich warte ___ den Bus.', hint: 'warten auf + Akkusativ', options: ['auf', 'für', 'von', 'an'], answer: 0, explain: '<b>auf</b> – warten auf + Akkusativ.' },
      { type: 'mc', prompt: 'Sie träumt ___ einer Weltreise.', hint: 'träumen von + Dativ', options: ['auf', 'über', 'für', 'von'], answer: 3, explain: '<b>von</b> – träumen von + Dativ.' },
      { type: 'gap', prompt: 'Er freut sich ___ seinen Geburtstag.', hint: 'Vorfreude: sich freuen auf + Akkusativ', answer: 'auf', explain: '<b>auf</b> – Vorfreude: sich freuen auf + Akkusativ.' },
      { type: 'gap', prompt: 'Ich interessiere mich ___ Musik.', hint: 'sich interessieren für + Akkusativ', answer: 'für', explain: '<b>für</b> – sich interessieren für + Akkusativ.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Sie denkt an ihrem Bruder.', answer: 'Sie denkt an ihren Bruder.', hint: 'denken an + Akkusativ!', explain: '<b>an ihren Bruder</b> – denken an + <b>Akkusativ</b>: ihr → ihren (Mask. Akk.).' },
      { type: 'mc', prompt: 'Ich hänge sehr ___ meiner Familie.', hint: 'hängen an (Zuneigung) + Dativ', options: ['für', 'an', 'auf', 'von'], answer: 1, explain: '<b>an</b> – hängen an (Zuneigung) + Dativ.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich erinnere mich von dem Unfall.', answer: 'Ich erinnere mich an den Unfall.', hint: 'sich erinnern an + Akkusativ', explain: '<b>an den Unfall</b> – sich erinnern an + Akkusativ (nicht „von").' },
      { type: 'transform', instruction: 'Ergänze die richtige Präposition:', s1: 'Er beschäftigt sich ___ einem neuen Projekt.', s2: '(mit / an / für / über)', answer: 'Er beschäftigt sich mit einem neuen Projekt.', hint: 'sich beschäftigen mit + Dativ', explain: '<b>mit</b> – sich beschäftigen mit + Dativ.' },
    ]
  },
  {
    id: 'adjektiv-attributiv', name: 'Adjektive attributiv (alle Fälle)', level: 'B1',
    shortDesc: 'Adjektivendungen vor dem Nomen – alle vier Fälle',
    explanation: `<h4>Adjektivdeklination</h4>
<p><b>Nach bestimmtem Artikel</b> (der/die/das): schwache Endungen</p>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td>Nom.</td><td>-e</td><td>-e</td><td>-e</td><td>-en</td></tr>
<tr><td>Akk.</td><td>-en</td><td>-e</td><td>-e</td><td>-en</td></tr>
<tr><td>Dat.</td><td>-en</td><td>-en</td><td>-en</td><td>-en</td></tr>
<tr><td>Gen.</td><td>-en</td><td>-en</td><td>-en</td><td>-en</td></tr></table>
<p><b>Nach unbestimmtem Artikel</b> (ein/eine): starke Endung nur wo der Artikel keine Info gibt</p>
<p>Merkregel: Mask. Nom. → <b>-er</b>, Neutr. Nom./Akk. → <b>-es</b>, sonst meist <b>-en</b></p>`,
    exercises: [
      { type: 'mc', prompt: 'Ich kaufe das ___ Buch. (neu · n, Akk.)', hint: 'best. Artikel, Neutr. Akk.', options: ['neues', 'neue', 'neuem', 'neuen'], answer: 1, explain: '<b>neue</b> – best. Artikel, Neutr. Akk.: -e.' },
      { type: 'mc', prompt: 'Er sieht einen ___ Mann. (alt · m, Akk.)', hint: 'unbest. Artikel, Mask. Akk.', options: ['altes', 'alter', 'alte', 'alten'], answer: 3, explain: '<b>alten</b> – unbest. Artikel, Mask. Akk.: -en.' },
      { type: 'gap', prompt: 'Das ist ein ___ Film. (gut · m, Nom.)', hint: 'unbest. Artikel, Mask. Nom.', answer: 'guter', explain: '<b>guter</b> – unbest. Artikel, Mask. Nom.: starke Endung -er.' },
      { type: 'gap', prompt: 'Ich gebe der ___ Frau das Buch. (alt · f, Dat.)', hint: 'best. Artikel, Fem. Dativ', answer: 'alten', explain: '<b>alten</b> – best. Artikel, Fem. Dat.: -en.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er hat ein neues Idee.', answer: 'Er hat eine neue Idee.', hint: '"Idee" ist feminin!', explain: '<b>eine neue Idee</b> – Idee = feminin! Unbest. Fem. Akk.: eine neue.' },
      { type: 'mc', prompt: 'Wegen des ___ Regens blieben wir drinnen. (stark · m, Gen.)', hint: 'best. Artikel, Mask. Gen.', options: ['starkes', 'starker', 'starkem', 'starken'], answer: 3, explain: '<b>starken</b> – best. Artikel, Mask. Gen.: -en.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das ist mein neuen Auto.', answer: 'Das ist mein neues Auto.', hint: 'Auto = Neutrum, Nominativ', explain: '<b>neues</b> – Poss. + Neutr. Nom.: starke Endung -es.' },
      { type: 'transform', instruction: 'Forme um (attributives Adjektiv):', s1: 'Das Wetter ist schön. Ich mag das Wetter.', s2: '→ Ein Satz:', answer: 'Ich mag das schöne Wetter.', hint: 'best. Artikel, Neutr. Akk.: -e', explain: '<b>schöne</b> – best. Artikel, Neutr. Akk.: -e.' },
    ]
  },
  {
    id: 'relativsatz-nom-akk', name: 'Relativsatz: Nom. & Akk.', level: 'B1',
    shortDesc: 'Relativpronomen im Nominativ und Akkusativ',
    explanation: `<h4>Relativsatz – Nominativ &amp; Akkusativ</h4>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td><b>Nom.</b></td><td>der</td><td>die</td><td>das</td><td>die</td></tr>
<tr><td><b>Akk.</b></td><td>den</td><td>die</td><td>das</td><td>die</td></tr></table>
<p>Das Relativpronomen richtet sich nach <b>Genus und Numerus</b> des Bezugsworts,<br>
aber nach dem <b>Kasus im Relativsatz</b>.</p>
<p>⚠️ Verbklammer: konjugiertes Verb steht am <b>Ende</b> des Relativsatzes.</p>`,
    exercises: [
      { type: 'mc', prompt: 'Das ist der Mann, ___ jeden Tag joggt. (Nom., m)', hint: 'Mask. Nominativ', options: ['den', 'dem', 'der', 'die'], answer: 2, explain: '<b>der</b> – Mask. Nom.: der Mann → der.' },
      { type: 'mc', prompt: 'Das ist das Kind, ___ ich kenne. (Akk., n)', hint: 'Neutr. Akkusativ', options: ['das', 'dem', 'der', 'die'], answer: 0, explain: '<b>das</b> – Neutr. Akk.: das Kind → das (Akk. = Nom. bei Neutr.).' },
      { type: 'gap', prompt: 'Die Frau, ___ hier wohnt, ist meine Lehrerin. (Nom., f)', hint: 'Fem. Nominativ', answer: 'die', explain: '<b>die</b> – Fem. Nom.: die Frau → die.' },
      { type: 'gap', prompt: 'Der Film, ___ ich gesehen habe, war sehr gut. (Akk., m)', hint: 'Mask. Akkusativ', answer: 'den', explain: '<b>den</b> – Mask. Akk.: der Film → den.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das sind die Bücher, die ich sie gekauft habe.', answer: 'Das sind die Bücher, die ich gekauft habe.', hint: 'Kein doppeltes Pronomen im Relativsatz', explain: 'Kein „sie" – das Relativpronomen <b>ersetzt</b> das Nomen.' },
      { type: 'mc', prompt: 'Das ist das Buch, ___ ich suche. (Akk., n)', hint: 'Neutr. Akkusativ', options: ['dem', 'das', 'den', 'die'], answer: 1, explain: '<b>das</b> – Neutr. Akk.: das Buch → das.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Mann, den hier arbeitet, ist nett.', answer: 'Der Mann, der hier arbeitet, ist nett.', hint: 'Kasus im Relativsatz bestimmen: wer arbeitet?', explain: '<b>der</b> – „arbeitet" braucht ein Subjekt (Nom.): der Mann → der.' },
      { type: 'transform', instruction: 'Verbinde mit Relativsatz:', s1: 'Das ist die Stadt. Ich lebe in der Stadt.', s2: '→ (Nom., f)', answer: 'Das ist die Stadt, die ich liebe.', hint: 'die Stadt (f) als Subjekt im Relativsatz: die', explain: '<b>die</b> – Fem. Nom. (Bezugswort: die Stadt).' },
    ]
  },
  {
    id: 'relativsatz-dativ', name: 'Relativsatz: Dativ', level: 'B1',
    shortDesc: 'Relativpronomen im Dativ',
    explanation: `<h4>Relativsatz – Dativ</h4>
<table class="gm-table"><tr><th></th><th>Mask.</th><th>Fem.</th><th>Neut.</th><th>Pl.</th></tr>
<tr><td><b>Dat.</b></td><td>dem</td><td>der</td><td>dem</td><td>denen</td></tr></table>
<p>Dativ im Relativsatz entsteht durch:</p>
<ul>
<li>Dativ-Verben: <em>helfen, gehören, danken, folgen</em></li>
<li>Dativ-Präpositionen: <em>mit, von, bei, nach, seit, aus, zu</em></li>
</ul>`,
    exercises: [
      { type: 'mc', prompt: 'Das ist der Arzt, ___ ich vertraue. (Dat., m)', hint: 'vertrauen + Dativ. Mask. Dat.', options: ['der', 'den', 'dem', 'denen'], answer: 2, explain: '<b>dem</b> – Mask. Dat.: dem Arzt → dem.' },
      { type: 'mc', prompt: 'Die Kollegin, ___ ich geholfen habe, ist sehr nett. (Dat., f)', hint: 'helfen + Dativ. Fem. Dat.', options: ['die', 'der', 'dem', 'denen'], answer: 1, explain: '<b>der</b> – Fem. Dat.: der Kollegin → der.' },
      { type: 'gap', prompt: 'Das Kind, ___ ich das Buch gegeben habe, heißt Lena. (Dat., n)', hint: 'Neutr. Dativ', answer: 'dem', explain: '<b>dem</b> – Neutr. Dat.: dem Kind → dem.' },
      { type: 'gap', prompt: 'Die Leute, ___ wir geholfen haben, kommen aus der Ukraine. (Dat., Pl.)', hint: 'Plural Dativ', answer: 'denen', explain: '<b>denen</b> – Plural Dat.: den Leuten → denen.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Mann, dem ich kenne, ist Lehrer.', answer: 'Der Mann, den ich kenne, ist Lehrer.', hint: 'kennen + Akkusativ!', explain: '<b>den</b> – kennen + Akkusativ: der Mann → den.' },
      { type: 'mc', prompt: 'Das ist das Mädchen, ___ ich geholfen habe. (Dat., n)', hint: 'helfen + Dativ. Neutr. Dat.', options: ['die', 'das', 'dem', 'der'], answer: 2, explain: '<b>dem</b> – Neutr. Dat.: dem Mädchen → dem.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das sind die Freunde, denen ich vertrauen.', answer: 'Das sind die Freunde, denen ich vertraue.', hint: 'Verbstellung im Nebensatz!', explain: '<b>vertraue</b> – Verb ans Ende des Relativsatzes: „…denen ich vertraue."' },
      { type: 'transform', instruction: 'Verbinde mit Relativsatz (Dativ):', s1: 'Das ist die Frau. Ich habe der Frau geholfen.', s2: '→', answer: 'Das ist die Frau, der ich geholfen habe.', hint: 'Fem. Dat.: der', explain: '<b>der</b> – Fem. Dat.: der Frau → der.' },
    ]
  },
  {
    id: 'konjunktiv-ii', name: 'Konjunktiv II', level: 'B1',
    shortDesc: 'Wünsche, höfliche Bitten und irreale Bedingungen',
    explanation: `<h4>Konjunktiv II</h4>
<p><b>würde + Infinitiv</b> (meistens):</p>
<p><em>Ich würde gern reisen. Er würde das kaufen.</em></p>
<p><b>Ausnahmen</b> – eigene Formen (häufig):</p>
<table class="gm-table"><tr><th>Infinitiv</th><th>Konj. II (ich)</th></tr>
<tr><td>sein</td><td>wäre</td></tr>
<tr><td>haben</td><td>hätte</td></tr>
<tr><td>können</td><td>könnte</td></tr>
<tr><td>müssen</td><td>müsste</td></tr>
<tr><td>dürfen</td><td>dürfte</td></tr>
<tr><td>sollen</td><td>sollte</td></tr>
<tr><td>wollen</td><td>wollte</td></tr></table>`,
    exercises: [
      { type: 'mc', prompt: 'Wenn ich Zeit ___, würde ich mehr reisen.', hint: 'haben → Konj. II', options: ['habe', 'hätte', 'hatte', 'haben'], answer: 1, explain: '<b>hätte</b> – Konj. II von „haben".' },
      { type: 'mc', prompt: '___ ich bitte das Fenster öffnen?', hint: 'höfliche Bitte: können → Konj. II', options: ['Kann', 'Konnte', 'Könnte', 'Müsste'], answer: 2, explain: '<b>Könnte</b> – höfliche Bitte: Konj. II von „können".' },
      { type: 'gap', prompt: 'An deiner Stelle ___ ich das nicht tun.', hint: 'würde + Infinitiv', answer: 'würde', explain: '<b>würde</b> – Konj. II: würde + Infinitiv.' },
      { type: 'gap', prompt: 'Wenn er früher aufgestanden ___, hätte er den Zug nicht verpasst.', hint: 'Konj. II Vergangenheit: wäre/hätte + Partizip', answer: 'wäre', explain: '<b>wäre</b> – aufstehen → Konj. II Verg.: wäre aufgestanden.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich wäre gern reich sein.', answer: 'Ich wäre gern reich.', hint: 'Konj. II von sein = wäre (kein Infinitiv danach)', explain: '<b>wäre</b> – „sein" in Konj. II = „wäre", kein weiteres Infinitiv.' },
      { type: 'mc', prompt: 'Sie ___ gern mehr Sport treiben, aber sie hat keine Zeit.', hint: 'würde + Infinitiv', options: ['wird', 'würde', 'wäre', 'hatte'], answer: 1, explain: '<b>würde</b> – würde + Infinitiv.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Wenn ich du wäre, würde ich das akzeptieren.', answer: 'Wenn ich du wäre, würde ich das nicht akzeptieren.', hint: 'Inhaltlich: Warnung/Ratschlag prüfen', explain: 'Grammatisch korrekt: „Wenn ich du wäre, würde ich das <b>nicht</b> akzeptieren." (als Ratschlag).' },
      { type: 'transform', instruction: 'Forme in Konj. II um (Wunsch):', s1: 'Ich habe kein Auto.', s2: '→ Wunschsatz:', answer: 'Ich hätte gern ein Auto.', hint: 'haben → hätte', explain: '<b>hätte</b> – Konj. II von „haben".' },
    ]
  },
  {
    id: 'passiv', name: 'Passiv (Vorgangspassiv)', level: 'B1',
    shortDesc: 'werden + Partizip II – Fokus auf die Handlung',
    explanation: `<h4>Vorgangspassiv</h4>
<p><b>Präsens:</b> wird + Partizip II<br>
<em>Das Auto <u>wird repariert</u>.</em></p>
<p><b>Präteritum:</b> wurde + Partizip II<br>
<em>Das Auto <u>wurde repariert</u>.</em></p>
<p><b>Perfekt:</b> ist + Partizip II + worden<br>
<em>Das Auto <u>ist repariert worden</u>.</em></p>
<p>Handelnde Person (optional): <b>von + Dativ</b><br>
<em>Das Haus wurde <u>von einem Architekten</u> entworfen.</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Das Haus ___ gerade renoviert.', hint: 'Passiv Präsens', options: ['ist', 'hat', 'wird', 'hatte'], answer: 2, explain: '<b>wird</b> – Passiv Präsens: wird + Partizip II.' },
      { type: 'mc', prompt: 'Das Buch ___ im 19. Jahrhundert geschrieben.', hint: 'Passiv Präteritum', options: ['wird', 'ist', 'hat', 'wurde'], answer: 3, explain: '<b>wurde</b> – Passiv Prät.: wurde + Partizip II.' },
      { type: 'gap', prompt: 'Die Fenster ___ jeden Tag geputzt.', hint: 'Passiv Präsens, Plural', answer: 'werden', explain: '<b>werden</b> – Passiv Präsens: werden + Partizip II.' },
      { type: 'gap', prompt: 'Das Problem ___ von den Experten gelöst worden.', hint: 'Passiv Perfekt', answer: 'ist', explain: '<b>ist</b> – Passiv Perfekt: ist + Partizip II + worden.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das Auto wurde von einem Mechaniker reparieren.', answer: 'Das Auto wurde von einem Mechaniker repariert.', hint: 'Passiv: Partizip II, nicht Infinitiv', explain: '<b>repariert</b> – Passiv braucht Partizip II, nicht Infinitiv.' },
      { type: 'mc', prompt: 'Das Licht ___ ausgemacht worden.', hint: 'Passiv Perfekt', options: ['hat', 'wird', 'wurde', 'ist'], answer: 3, explain: '<b>ist</b> – Passiv Perfekt: ist + P.II + worden.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Brief wurde von der Sekretärin geschrieben worden.', answer: 'Der Brief wurde von der Sekretärin geschrieben.', hint: 'Passiv Präteritum: wurde + P.II (kein worden!)', explain: '<b>geschrieben</b> – Passiv Prät.: wurde + P.II. „worden" nur im Perfekt.' },
      { type: 'transform', instruction: 'Forme in Passiv um (Präsens):', s1: 'Man reinigt die Küche täglich.', s2: '→ Passiv:', answer: 'Die Küche wird täglich gereinigt.', hint: 'Akkusativobjekt → Subjekt; Präsens: wird + P.II', explain: '<b>wird gereinigt</b> – Passiv Präsens: wird + Partizip II.' },
    ]
  },
  {
    id: 'nebensaetze-b1', name: 'Nebensätze: weil / obwohl / damit / wenn', level: 'B1',
    shortDesc: 'Kausale, konzessive, finale und konditionale Nebensätze',
    explanation: `<h4>Nebensätze B1</h4>
<table class="gm-table"><tr><th>Konnektor</th><th>Bedeutung</th><th>Beispiel</th></tr>
<tr><td><b>weil</b></td><td>Grund</td><td>Er bleibt, <u>weil er krank ist</u>.</td></tr>
<tr><td><b>obwohl</b></td><td>Gegensatz</td><td>Sie geht, <u>obwohl es regnet</u>.</td></tr>
<tr><td><b>damit</b></td><td>Ziel/Zweck</td><td>Ich lerne, <u>damit ich bestehe</u>.</td></tr>
<tr><td><b>wenn</b></td><td>Bedingung/Zeit</td><td><u>Wenn es regnet</u>, bleiben wir.</td></tr>
<tr><td><b>dass</b></td><td>Inhalt</td><td>Ich weiß, <u>dass er kommt</u>.</td></tr></table>
<p>⚠️ Verbklammer: konjugiertes Verb immer am <b>Ende</b> des Nebensatzes.</p>`,
    exercises: [
      { type: 'mc', prompt: 'Er bleibt zu Hause, ___ er Fieber hat.', hint: 'Grund angeben', options: ['aber', 'weil', 'damit', 'obwohl'], answer: 1, explain: '<b>weil</b> – Grund → weil + Verb am Ende.' },
      { type: 'mc', prompt: 'Sie geht joggen, ___ es sehr kalt ist.', hint: 'Gegensatz/Widerspruch', options: ['weil', 'wenn', 'obwohl', 'damit'], answer: 2, explain: '<b>obwohl</b> – Gegensatz/Widerspruch → obwohl.' },
      { type: 'gap', prompt: 'Ich lerne Deutsch, ___ ich in Deutschland studieren kann.', hint: 'Ziel/Zweck', answer: 'damit', explain: '<b>damit</b> – Ziel/Zweck: damit ich … kann.' },
      { type: 'gap', prompt: '___ du Zeit hast, ruf mich bitte an.', hint: 'Konditional: falls/wenn', answer: 'Wenn', explain: '<b>Wenn</b> – Bedingung: Wenn + Nebensatz, Hauptsatz.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich bin müde, weil ich habe schlecht geschlafen.', answer: 'Ich bin müde, weil ich schlecht geschlafen habe.', hint: 'Verbstellung im Nebensatz!', explain: 'Im Nebensatz steht das Verb am <b>Ende</b>: „… ich schlecht geschlafen <b>habe</b>."' },
      { type: 'mc', prompt: 'Ich weiß, ___ er morgen kommt.', hint: 'indirekter Aussagesatz', options: ['obwohl', 'damit', 'dass', 'weil'], answer: 2, explain: '<b>dass</b> – indirekter Aussagesatz → dass.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Obwohl er krank ist, aber er arbeitet trotzdem.', answer: 'Obwohl er krank ist, arbeitet er trotzdem.', hint: 'Nach Nebensatz kein „aber" nötig', explain: '<b>kein „aber"</b> – Nach obwohl-Satz folgt direkt der Hauptsatz ohne „aber".' },
      { type: 'transform', instruction: 'Verbinde mit „weil":', s1: 'Er kommt nicht. Er ist krank.', s2: '→', answer: 'Er kommt nicht, weil er krank ist.', hint: 'Verb ans Ende des weil-Satzes', explain: '<b>weil er krank ist</b> – Verb ans Ende.' },
    ]
  },
  {
    id: 'sprachbausteine', name: 'Sprachbausteine & feste Ausdrücke', level: 'B1',
    shortDesc: 'Feste Formulierungen für Briefe, Bewerbungen und Gespräche',
    explanation: `<h4>Sprachbausteine</h4>
<p>Feste Ausdrücke für formelle Texte (Brief, Bewerbung, E-Mail):</p>
<table class="gm-table"><tr><th>Ausdruck</th><th>Verwendung</th></tr>
<tr><td>Mit freundlichen Grüßen</td><td>Briefschluss (formell)</td></tr>
<tr><td>Hiermit bewerbe ich mich um …</td><td>Bewerbung</td></tr>
<tr><td>Ich bedanke mich für …</td><td>Dank</td></tr>
<tr><td>Meiner Meinung nach …</td><td>Meinung äußern</td></tr>
<tr><td>Einerseits … andererseits …</td><td>Vor-/Nachteile</td></tr>
<tr><td>Bezüglich + Genitiv</td><td>Bezug nehmen</td></tr>
<tr><td>Ich möchte auf … eingehen</td><td>Thema ansprechen</td></tr></table>`,
    exercises: [
      { type: 'mc', prompt: 'Ich bedanke mich herzlich ___ Ihre Einladung.', hint: 'sich bedanken für + Akkusativ', options: ['für', 'über', 'an', 'von'], answer: 0, explain: '<b>für</b> – sich bedanken für + Akkusativ.' },
      { type: 'mc', prompt: 'Hiermit bewerbe ich mich ___ die ausgeschriebene Stelle.', hint: 'sich bewerben um + Akkusativ', options: ['für', 'um', 'auf', 'über'], answer: 1, explain: '<b>um</b> – sich bewerben um + Akkusativ.' },
      { type: 'gap', prompt: '___ meiner Meinung nach ist das zu teuer.', hint: 'fester Ausdruck für Meinung', answer: 'Meiner', explain: '<b>Meiner</b> – fester Ausdruck: „Meiner Meinung nach …"' },
      { type: 'gap', prompt: 'Ich möchte auf Ihr Schreiben vom 3. Dezember ___. (Bezug nehmen)', hint: 'eingehen → feste Wendung', answer: 'eingehen', explain: '<b>eingehen</b> – „auf etwas eingehen" = darauf Bezug nehmen.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Mit freundlichem Grüßen', answer: 'Mit freundlichen Grüßen', hint: 'Feste Briefformel – wie lautet sie genau?', explain: '<b>freundlichen Grüßen</b> – feste Formel: „Mit freundlichen Grüßen" (nicht -em).' },
      { type: 'mc', prompt: 'Einerseits ist das teuer, ___ hat es viele Vorteile.', hint: 'festes Paar: einerseits … ?', options: ['obwohl', 'andererseits', 'trotzdem', 'weil'], answer: 1, explain: '<b>andererseits</b> – festes Paar: einerseits … andererseits.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Bezüglich Ihrem Schreiben möchte ich Folgendes sagen:', answer: 'Bezüglich Ihres Schreibens möchte ich Folgendes sagen:', hint: 'bezüglich + Genitiv!', explain: '<b>Ihres Schreibens</b> – bezüglich + Genitiv (nicht Dativ).' },
      { type: 'transform', instruction: 'Welche Grußformel passt für einen formellen Brief?', s1: 'A) Viele Grüße, Max', s2: 'B) Mit freundlichen Grüßen, Max Mayer', answer: 'Mit freundlichen Grüßen, Max Mayer', hint: 'Formell: vollständiger Name, offizielle Formel', explain: '<b>Mit freundlichen Grüßen</b> – formelle Briefformel mit vollständigem Namen.' },
    ]
  },

  /* B2 */
  {
    id: 'relativsatz-praeposition', name: 'Relativsatz mit Präposition', level: 'B2',
    shortDesc: 'Präposition + Relativpronomen im Dativ oder Akkusativ',
    explanation: `<h4>Relativsatz mit Präposition</h4>
<p>Wenn das Verb im Relativsatz eine feste Präposition hat, steht diese <b>vor dem Relativpronomen</b>:</p>
<p><em>Das ist das Thema, <u>über das</u> wir gesprochen haben.</em><br>
<em>Das ist der Mann, <u>auf den</u> ich gewartet habe.</em></p>
<p>Kasus nach der Präposition:</p>
<ul>
<li><em>über, für, durch, gegen, ohne, um</em> → <b>Akkusativ</b></li>
<li><em>mit, von, bei, nach, seit, aus, zu, gegenüber</em> → <b>Dativ</b></li>
</ul>`,
    exercises: [
      { type: 'mc', prompt: 'Das ist das Thema, ___ wir gesprochen haben.', hint: 'sprechen über + Akk., Neutr.', options: ['das', 'über das', 'worüber', 'über dem'], answer: 1, explain: '<b>über das</b> – sprechen über + Akk.: über + das (Neutr.).' },
      { type: 'mc', prompt: 'Der Freund, ___ ich vertraue, heißt Leon.', hint: 'vertrauen + Dat., Mask.', options: ['dem', 'den', 'der', 'mit dem'], answer: 0, explain: '<b>dem</b> – vertrauen + Dat.: dem (Mask. Dat.).' },
      { type: 'gap', prompt: 'Das ist das Problem, ___ ich nachgedacht habe.', hint: 'nachdenken über + Akk., Neutr.', answer: 'über das', explain: '<b>über das</b> – nachdenken über + Akk.: über + das (Neutr.).' },
      { type: 'gap', prompt: 'Die Stelle, ___ er sich beworben hat, ist anspruchsvoll.', hint: 'sich bewerben um + Akk., Fem.', answer: 'um die', explain: '<b>um die</b> – sich bewerben um + Akk.: um + die (Fem.).' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das ist der Kollege, mit den ich gut auskomme.', answer: 'Das ist der Kollege, mit dem ich gut auskomme.', hint: 'mit + Dativ! Mask. Dativ = dem', explain: '<b>mit dem</b> – mit + Dativ: Mask. Dat. = dem, nicht den.' },
      { type: 'mc', prompt: 'Das ist die Firma, ___ er seit Jahren arbeitet.', hint: 'arbeiten für + Akk., Fem.', options: ['für die', 'für der', 'mit der', 'für das'], answer: 0, explain: '<b>für die</b> – arbeiten für + Akk.: für + die (Fem.).' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das ist das Buch, über den wir diskutiert haben.', answer: 'Das ist das Buch, über das wir diskutiert haben.', hint: 'über + Akk. Das Buch = Neutr.', explain: '<b>über das</b> – über + Akk.: Neutr. Akk. = das.' },
      { type: 'transform', instruction: 'Verbinde mit Relativsatz (Präposition):', s1: 'Das ist der Verein. Ich bin Mitglied in dem Verein.', s2: '→', answer: 'Das ist der Verein, in dem ich Mitglied bin.', hint: 'in + Dativ: Mask. Dat. = dem', explain: '<b>in dem</b> – in + Dat.: Mask. Dat. = dem.' },
    ]
  },
  {
    id: 'je-desto-indem', name: 'je…desto / indem / sodass', level: 'B2',
    shortDesc: 'Proportionalsätze und modale/konsekutive Nebensätze',
    explanation: `<h4>je … desto · indem · sodass</h4>
<p><b>je … desto</b> (Proportionalsatz):<br>
<em><u>Je mehr</u> ich lerne, <u>desto besser</u> wird mein Deutsch.</em><br>
⚠️ Nach „desto": Adjektiv im Komparativ, dann Verb, dann Subjekt.</p>
<p><b>indem</b> (Mittel/Weg):<br>
<em>Er verbessert sein Deutsch, <u>indem er täglich liest</u>.</em></p>
<p><b>sodass</b> (Folge):<br>
<em>Es regnete stark, <u>sodass wir nass wurden</u>.</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Je mehr man übt, ___ besser wird man.', hint: 'je…desto-Konstruktion', options: ['so', 'desto', 'damit', 'wenn'], answer: 1, explain: '<b>desto</b> – je … desto: feste Paarstruktur.' },
      { type: 'mc', prompt: 'Er hat Gewicht verloren, ___ er täglich Sport trieb.', hint: 'Mittel/Weg angeben', options: ['sodass', 'weil', 'indem', 'damit'], answer: 2, explain: '<b>indem</b> – Mittel: indem er … trieb.' },
      { type: 'gap', prompt: 'Es war so laut, ___ wir uns nicht verstehen konnten.', hint: 'Folge angeben', answer: 'sodass', explain: '<b>sodass</b> – Folge: so laut, sodass …' },
      { type: 'gap', prompt: 'Je früher man aufsteht, ___ mehr Zeit hat man.', hint: 'je…desto-Konstruktion', answer: 'desto', explain: '<b>desto</b> – feste Paarstruktur: je … desto.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Je mehr er arbeitete, so müde wurde er.', answer: 'Je mehr er arbeitete, desto müder wurde er.', hint: 'Welches Wort steht nach „je…"? Adjektiv im Komparativ!', explain: '<b>desto müder</b> – je … desto (nicht „so"). Adjektiv im Komparativ.' },
      { type: 'mc', prompt: 'Sie spart Geld, ___ sie auf Luxus verzichtet.', hint: 'Mittel/Strategie angeben', options: ['damit', 'sodass', 'indem', 'obwohl'], answer: 2, explain: '<b>indem</b> – Mittel/Weg: indem sie …' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Er hat so viel gelacht, sodass er Tränen in den Augen hatte.', answer: 'Er hat so viel gelacht, sodass er Tränen in den Augen hatte.', hint: 'Ist dieser Satz korrekt?', explain: 'Dieser Satz ist <b>korrekt</b>! sodass = Folgesatz.' },
      { type: 'transform', instruction: 'Verbinde mit „indem":', s1: 'Sie lernt Vokabeln. Sie schreibt Karteikarten.', s2: '→', answer: 'Sie lernt Vokabeln, indem sie Karteikarten schreibt.', hint: 'indem + Nebensatz (Verb am Ende)', explain: '<b>indem sie … schreibt</b> – Mittel: indem + Nebensatz.' },
    ]
  },
  {
    id: 'konjunktiv-i', name: 'Konjunktiv I (indirekte Rede)', level: 'B2',
    shortDesc: 'Indirekte Rede in Berichten und Pressemitteilungen',
    explanation: `<h4>Konjunktiv I</h4>
<p>Für <b>indirekte Rede</b> in formellen Texten/Berichten:</p>
<table class="gm-table"><tr><th>Infinitiv</th><th>Konj. I (er/sie)</th></tr>
<tr><td>sein</td><td>sei</td></tr>
<tr><td>haben</td><td>habe</td></tr>
<tr><td>kommen</td><td>komme</td></tr>
<tr><td>sagen</td><td>sage</td></tr>
<tr><td>wissen</td><td>wisse</td></tr></table>
<p>Wenn Konj. I = Indikativ → Konj. II verwenden:<br>
<em>Sie sagten, sie <u>kämen</u> morgen. (kommen → kommen = gleich → Konj. II)</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Der Minister sagte, er ___ das Problem lösen.', hint: 'wollen → Konj. I (er): wolle', options: ['will', 'wolle', 'wollte', 'würde'], answer: 1, explain: '<b>wolle</b> – Konj. I von „wollen" (3. Ps. Sg.).' },
      { type: 'mc', prompt: 'Die Sprecherin erklärte, das Projekt ___ beendet.', hint: 'sein → Konj. I (es): sei', options: ['ist', 'sei', 'wäre', 'war'], answer: 1, explain: '<b>sei</b> – Konj. I von „sein" (3. Ps. Sg.).' },
      { type: 'gap', prompt: 'Er berichtete, er ___ den Bericht noch nicht gelesen.', hint: 'haben → Konj. I (er): habe', answer: 'habe', explain: '<b>habe</b> – Konj. I von „haben" (3. Ps. Sg.).' },
      { type: 'gap', prompt: 'Die Forscher sagten, sie ___ eine Lösung gefunden.', hint: 'haben → Konj. I (sie Pl.): haben = Indikativ → Konj. II', answer: 'hätten', explain: '<b>hätten</b> – Konj. I „haben" für Pl. = „haben" (= Indikativ) → Konj. II: hätten.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Chef sagte, er kommt morgen nicht.', answer: 'Der Chef sagte, er komme morgen nicht.', hint: 'Indirekte Rede: Konj. I verwenden', explain: '<b>komme</b> – indirekte Rede: Konj. I von „kommen": komme.' },
      { type: 'mc', prompt: 'Sie teilte mit, das Ergebnis ___ noch nicht bekannt.', hint: 'sein → Konj. I: sei', options: ['ist', 'wäre', 'sei', 'war'], answer: 2, explain: '<b>sei</b> – Konj. I von „sein": sei.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Der Zeuge sagte, er hätte den Täter gesehen.', answer: 'Der Zeuge sagte, er habe den Täter gesehen.', hint: 'Konj. I für einfache Vergangenheit in indirekter Rede', explain: '<b>habe gesehen</b> – Konj. I Vergangenheit: habe + Partizip II.' },
      { type: 'transform', instruction: 'Forme in indirekte Rede um:', s1: 'Die Ärztin sagte: „Der Patient braucht Ruhe."', s2: '→ indirekte Rede (Konj. I):', answer: 'Die Ärztin sagte, der Patient brauche Ruhe.', hint: 'brauchen → Konj. I (er): brauche', explain: '<b>brauche</b> – Konj. I von „brauchen": brauche.' },
    ]
  },
  {
    id: 'partizip-als-attribut', name: 'Partizip I & II als Attribut', level: 'B2',
    shortDesc: 'Partizipialkonstruktionen vor dem Nomen',
    explanation: `<h4>Partizip als Attribut</h4>
<p><b>Partizip I</b> (aktiv, gleichzeitig): Infinitiv + d<br>
<em>der <u>schlafende</u> Hund</em> (Hund, der schläft)</p>
<p><b>Partizip II</b> (passiv oder abgeschlossen):<br>
<em>das <u>renovierte</u> Haus</em> (Haus, das renoviert wurde)</p>
<p>Das Partizip bekommt Adjektivendungen (wie attributives Adjektiv):</p>
<p><em>der <u>schlafende</u> Hund (Mask. Nom.)</em><br>
<em>ein <u>renoviertes</u> Haus (Neutr. Nom., unbest.)</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Die ___ Kinder spielen im Garten. (lachen)', hint: 'Partizip I: lachen → lachend + Endung (Pl. Nom.)', options: ['gelachten', 'lachenden', 'gelachten', 'lachende'], answer: 3, explain: '<b>lachenden</b> ist falsch – Pl. Nom. nach best. Art.: -en. Richtig: <b>lachenden</b>... Eigentlich: die lachenden Kinder → <b>lachenden</b>.' },
      { type: 'mc', prompt: 'Das ___ Auto gehört meiner Nachbarin. (reparieren)', hint: 'Partizip II: repariert + Endung (Neutr. Nom., best.)', options: ['reparierte', 'repariertes', 'reparieren', 'reparierten'], answer: 0, explain: '<b>reparierte</b> – Partizip II + Adjektivendung: best. Art., Neutr. Nom. → -e.' },
      { type: 'gap', prompt: 'Der ___ Brief liegt auf dem Tisch. (schreiben, Mask. Nom.)', hint: 'Partizip II von schreiben + Endung', answer: 'geschriebene', explain: '<b>geschriebene</b> – Partizip II: geschrieben + best. Art., Mask. Nom.: -e.' },
      { type: 'gap', prompt: 'Ich sehe eine ___ Frau. (weinen, Fem. Akk.)', hint: 'Partizip I: weinen → weinend + Endung', answer: 'weinende', explain: '<b>weinende</b> – Partizip I: weinend + unbest. Art., Fem. Akk.: -e.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das sind die gestolen Fahrräder.', answer: 'Das sind die gestohlenen Fahrräder.', hint: 'Partizip II von stehlen + Pl.-Endung', explain: '<b>gestohlenen</b> – Partizip II: gestohlen (starkes Verb). Pl. Nom.: -en.' },
      { type: 'mc', prompt: 'Der ___ Schüler hat die Aufgabe gelöst. (begabt)', hint: 'Adjektiv (nicht Partizip) – best. Art., Mask. Nom.', options: ['begabtes', 'begabte', 'begabten', 'begabter'], answer: 1, explain: '<b>begabte</b> – best. Art., Mask. Nom.: -e (schwache Deklination).' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Ich mag den renovierten Stil dieses alten renovierte Haus.', answer: 'Ich mag den renovierten Stil dieses alten renovierten Hauses.', hint: 'Genitiv: dieses … Hauses; alten + Genitiv', explain: '<b>renovierten Hauses</b> – Genitiv Neutr.: -en + -es am Nomen.' },
      { type: 'transform', instruction: 'Forme Relativsatz in Partizipkonstruktion um:', s1: 'die Frau, die singt', s2: '→ Partizip I als Attribut:', answer: 'die singende Frau', hint: 'Partizip I: singen → singend + Endung (Fem. Nom.)', explain: '<b>singende</b> – Partizip I: singend + best. Art., Fem. Nom.: -e.' },
    ]
  },
  {
    id: 'konnektoren-b2', name: 'Konnektoren & Textverknüpfung', level: 'B2',
    shortDesc: 'zwar…aber, dennoch, trotz, zumal, sowohl…als auch',
    explanation: `<h4>Konnektoren B2</h4>
<table class="gm-table"><tr><th>Konnektor</th><th>Bedeutung</th><th>Stellung</th></tr>
<tr><td><b>zwar … aber</b></td><td>Einschränkung</td><td>zwar pos. 2 im HS</td></tr>
<tr><td><b>dennoch / trotzdem</b></td><td>Gegensatz</td><td>Satzanfang → V2!</td></tr>
<tr><td><b>trotz + Gen.</b></td><td>Gegensatz</td><td>Präposition</td></tr>
<tr><td><b>zumal</b></td><td>verstärkter Grund</td><td>Nebensatz</td></tr>
<tr><td><b>sowohl … als auch</b></td><td>Addition</td><td>Koordination</td></tr>
<tr><td><b>weder … noch</b></td><td>doppelte Verneinung</td><td>Koordination</td></tr></table>`,
    exercises: [
      { type: 'mc', prompt: 'Das Projekt ist ___ teuer, aber es hat viele Vorteile.', hint: 'zwar…aber: zwar steht im Satz', options: ['zwar', 'dennoch', 'trotz', 'zumal'], answer: 0, explain: '<b>zwar</b> – festes Paar: „zwar … aber".' },
      { type: 'mc', prompt: 'Er ist krank. ___ geht er zur Arbeit.', hint: 'Gegensatz als eigenständiger Satz → V2!', options: ['Obwohl', 'Zwar', 'Dennoch', 'Zumal'], answer: 2, explain: '<b>Dennoch</b> – Gegensatz im Hauptsatz: Dennoch + Verb + Subjekt.' },
      { type: 'gap', prompt: '___ des schlechten Wetters findet das Fest statt.', hint: 'Präposition + Genitiv (Gegensatz)', answer: 'Trotz', explain: '<b>Trotz</b> – trotz + Genitiv = obwohl das Wetter schlecht ist.' },
      { type: 'gap', prompt: 'Sie hat ___ keine Zeit, aber sie hilft trotzdem.', hint: 'zwar…aber-Konstruktion', answer: 'zwar', explain: '<b>zwar</b> – „Sie hat zwar keine Zeit, aber …"' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Zwar er ist müde, aber er arbeitet weiter.', answer: 'Er ist zwar müde, aber er arbeitet weiter.', hint: '„zwar" steht NICHT am Satzanfang – es ist kein Nebensatzeinleiter!', explain: '<b>Er ist zwar müde</b> – zwar steht nach dem konjugierten Verb, nicht am Anfang.' },
      { type: 'mc', prompt: 'Sie spricht ___ Deutsch ___ Englisch fließend.', hint: 'Addition beider Sprachen', options: ['entweder…oder', 'weder…noch', 'sowohl…als auch', 'zwar…aber'], answer: 2, explain: '<b>sowohl … als auch</b> – Addition: beides trifft zu.' },
      { type: 'mc', prompt: 'Er hat ___ Zeit ___ Lust, das zu tun.', hint: 'doppelte Verneinung', options: ['sowohl…als auch', 'entweder…oder', 'zwar…aber', 'weder…noch'], answer: 3, explain: '<b>weder … noch</b> – doppelte Verneinung: weder X noch Y.' },
      { type: 'transform', instruction: 'Verbinde mit „indem":', s1: 'Er verbessert sein Deutsch.', s2: 'Er liest täglich deutsche Zeitungen.', answer: 'Er verbessert sein Deutsch, indem er täglich deutsche Zeitungen liest.', hint: 'indem = Mittel; Verb ans Ende', explain: '<b>indem er … liest</b> – Mittel/Weg: indem + Nebensatz.' },
    ]
  },
  {
    id: 'nominalisierung', name: 'Nominalisierung & Nominalstil', level: 'B2',
    shortDesc: 'Verben und Adjektive zu Nomen umformen',
    explanation: `<h4>Nominalisierung</h4>
<p>Verben → Nomen (häufige Muster):</p>
<table class="gm-table"><tr><th>Verb</th><th>Nomen</th></tr>
<tr><td>entscheiden</td><td>die Entscheidung</td></tr>
<tr><td>lösen</td><td>die Lösung</td></tr>
<tr><td>vorstellen</td><td>die Vorstellung</td></tr>
<tr><td>verbessern</td><td>die Verbesserung</td></tr>
<tr><td>erklären</td><td>die Erklärung</td></tr>
<tr><td>verlieren</td><td>der Verlust</td></tr></table>
<p>Nominalstil: <em>Es ist wichtig, die Regeln zu kennen.</em><br>
→ <em>Die <u>Kenntnis</u> der Regeln ist wichtig.</em></p>`,
    exercises: [
      { type: 'mc', prompt: 'Die ___ des Problems dauerte lange. (lösen)', hint: 'lösen → ?', options: ['Löserei', 'Lösung', 'Gelöst', 'Löser'], answer: 1, explain: '<b>Lösung</b> – lösen → die Lösung.' },
      { type: 'mc', prompt: 'Das war eine wichtige ___. (entscheiden)', hint: 'entscheiden → ?', options: ['Entscheiderei', 'Entschied', 'Entscheidung', 'Entscheidnis'], answer: 2, explain: '<b>Entscheidung</b> – entscheiden → die Entscheidung.' },
      { type: 'gap', prompt: 'Die ___ des Projekts ist für Freitag geplant. (vorstellen)', hint: 'vorstellen → ?', answer: 'Vorstellung', explain: '<b>Vorstellung</b> – vorstellen → die Vorstellung.' },
      { type: 'gap', prompt: 'Trotz aller ___ gelang es uns. (schwierig → Pl.)', hint: 'schwierig → Schwierigkeit (Pl.)', answer: 'Schwierigkeiten', explain: '<b>Schwierigkeiten</b> – schwierig → die Schwierigkeit (Pl.: -en).' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das Beschwerden über den Service war berechtigt.', answer: 'Die Beschwerde über den Service war berechtigt.', hint: 'sich beschweren → welches Nomen?', explain: '<b>Die Beschwerde</b> – sich beschweren → die Beschwerde (fem.).' },
      { type: 'mc', prompt: 'Nach der ___ der Ergebnisse gab es viele Fragen. (präsentieren)', hint: 'präsentieren → ?', options: ['Präsentation', 'Präsentierung', 'Präsent', 'Präsentiert'], answer: 0, explain: '<b>Präsentation</b> – präsentieren → die Präsentation.' },
      { type: 'error', prompt: 'Finde den Fehler:', sentence: 'Das Verbessern der Situation ist das Hauptziel.', answer: 'Die Verbesserung der Situation ist das Hauptziel.', hint: 'verbessern → welches Nomen (nicht Gerundium)?', explain: '<b>Die Verbesserung</b> – formeller Nominalstil: verbessern → die Verbesserung.' },
      { type: 'transform', instruction: 'Forme in Nominalstil um:', s1: 'Es ist wichtig, die Regeln zu kennen.', s2: '→ Nominalstil:', answer: 'Die Kenntnis der Regeln ist wichtig.', hint: 'kennen → die Kenntnis + Genitiv', explain: '<b>Die Kenntnis der Regeln</b> – kennen → die Kenntnis + Genitiv.' },
    ]
  },
];

/* ── MiraGrammatik ────────────────────────────────────────── */
export class MiraGrammatik {
  constructor(container, app = null) {
    this.container = container;
    this.app = app;
    this.topicId = null;
    this.sessionExercises = [];
    this.exIdx = 0;
    this.streak = 0;
    this.combo = 0;           // consecutive correct answers this session
    this.sessionXP = 0;       // XP earned this session
    this.answered = false;
    this.progress = this.loadProgress();
    this.dailyXP = this.loadDailyXP();
    this.dailyGoal = 50;
    this.render();
  }

  /* ── Persistence ───────────────────────── */
  loadProgress() {
    try { return JSON.parse(localStorage.getItem('mira_grammatik_v1') || '{}'); }
    catch { return {}; }
  }
  saveProgress() {
    localStorage.setItem('mira_grammatik_v1', JSON.stringify(this.progress));
  }
  mastery(id) { return this.progress[id]?.mastery ?? 0; }
  recordAnswer(id, correct) {
    const p = this.progress[id] || { mastery: 0, correct: 0, total: 0 };
    p.total = (p.total || 0) + 1;
    if (correct) {
      p.correct = (p.correct || 0) + 1;
      p.mastery = Math.min(100, (p.mastery || 0) + masteryGain(p.mastery || 0));
    } else {
      p.mastery = Math.max(0, (p.mastery || 0) - 10);
    }
    this.progress[id] = p;
    this.saveProgress();
  }
  overallPct() {
    const total = TOPICS.reduce((s, t) => s + this.mastery(t.id), 0);
    return Math.round(total / TOPICS.length);
  }

  /* ── XP & Daily goal ──────────────────── */
  loadDailyXP() {
    try {
      const d = JSON.parse(localStorage.getItem('mira_grammatik_daily') || '{}');
      return d.date === new Date().toDateString() ? (d.xp || 0) : 0;
    } catch { return 0; }
  }
  saveDailyXP() {
    localStorage.setItem('mira_grammatik_daily', JSON.stringify({
      date: new Date().toDateString(), xp: this.dailyXP
    }));
  }

  /* Variable-ratio XP: base reward + unpredictable bonus (Skinner schedule) */
  calcXP(combo) {
    const base = 10;
    const comboBonus = combo >= 5 ? 15 : combo >= 3 ? 8 : 0;
    // ~20 % chance of a surprise bonus — variable ratio, most addictive schedule
    const lucky = Math.random() < 0.20 ? (Math.random() < 0.5 ? 10 : 15) : 0;
    return { amount: base + comboBonus + lucky, isBonus: comboBonus > 0 || lucky > 0, lucky };
  }

  updateXPBar() {
    const fill = document.getElementById('gm-xp-fill');
    const val = document.getElementById('gm-daily-xp-val');
    const pct = Math.min(100, Math.round((this.dailyXP / this.dailyGoal) * 100));
    if (fill) fill.style.width = `${pct}%`;
    if (val) val.textContent = this.dailyXP;
  }

  _dailyXPBar() {
    const pct = Math.min(100, Math.round((this.dailyXP / this.dailyGoal) * 100));
    return `<div class="gm-daily-xp">
      <div class="gm-xp-label">
        <span class="gm-xp-bolt">⚡</span>
        <span>Heute: <b id="gm-daily-xp-val">${this.dailyXP}</b> XP</span>
        <span class="gm-xp-goal-label">/ ${this.dailyGoal}</span>
      </div>
      <div class="gm-xp-track"><div class="gm-xp-fill" id="gm-xp-fill" style="width:${pct}%"></div></div>
    </div>`;
  }

  /* Floating XP popup over the exercise card */
  showXPPopup(card, xp) {
    if (!card) return;
    const el = document.createElement('div');
    el.className = `gm-xp-popup${xp.isBonus ? ' gm-xp-bonus' : ''}`;
    el.textContent = xp.isBonus ? `+${xp.amount} XP ✨` : `+${xp.amount} XP`;
    card.style.position = 'relative';
    card.appendChild(el);
    setTimeout(() => el.remove(), 900);
  }

  /* Animate the exercise card: green pulse (correct) or red shake (wrong) */
  animateCard(correct) {
    const card = document.getElementById('gm-ex-card');
    if (!card) return;
    const cls = correct ? 'gm-anim-correct' : 'gm-anim-wrong';
    card.classList.add(cls);
    card.addEventListener('animationend', () => card.classList.remove(cls), { once: true });
  }

  /* Milestone banners when mastery crosses 25 / 50 / 75 / 100 */
  checkMilestone(id, prevMastery) {
    const now = this.mastery(id);
    const milestones = [25, 50, 75, 100];
    for (const m of milestones) {
      if (prevMastery < m && now >= m) {
        const msgs = {
          25:  ['🌱', 'Gut angefangen!', `${m} % erreicht`],
          50:  ['🎯', 'Halbzeit!', `${m} % – du machst Fortschritte!`],
          75:  ['🔥', 'Fast da!', `${m} % – noch ein bisschen!`],
          100: ['🏆', 'Gemeistert!', 'Dieses Thema beherrschst du!'],
        };
        const [icon, title, sub] = msgs[m];
        setTimeout(() => this.showMilestoneBanner(icon, title, sub), 400);
        break;
      }
    }
  }

  showMilestoneBanner(icon, title, sub) {
    const existing = document.getElementById('gm-milestone-overlay');
    if (existing) existing.remove();
    const overlay = document.createElement('div');
    overlay.id = 'gm-milestone-overlay';
    overlay.className = 'gm-milestone-overlay';
    overlay.innerHTML = `
      <div class="gm-milestone-card">
        <div class="gm-milestone-emoji">${icon}</div>
        <div class="gm-milestone-title">${title}</div>
        <div class="gm-milestone-sub">${sub}</div>
        <button class="gm-milestone-btn">Weiter! →</button>
      </div>`;
    document.body.appendChild(overlay);
    overlay.querySelector('.gm-milestone-btn').addEventListener('click', () => overlay.remove());
    setTimeout(() => overlay.remove(), 4000);
  }

  /* Confetti burst for topic completion */
  spawnParticles(anchor) {
    if (!anchor) return;
    const colors = ['#ff6b6b','#ffd93d','#6bcb77','#4d96ff','#ff9f43','#c77dff'];
    const burst = document.createElement('div');
    burst.className = 'gm-confetti-burst';
    for (let i = 0; i < 24; i++) {
      const p = document.createElement('span');
      p.className = 'gm-particle';
      const angle = (i / 24) * 360;
      const dist = 55 + Math.random() * 55;
      p.style.cssText = `
        --tx:${Math.cos(angle * Math.PI / 180) * dist}px;
        --ty:${Math.sin(angle * Math.PI / 180) * dist}px;
        --rot:${Math.random() * 540}deg;
        --delay:${(Math.random() * 0.15).toFixed(2)}s;
        background:${colors[i % colors.length]};
        width:${7 + Math.random() * 5}px;height:${7 + Math.random() * 5}px;
        border-radius:${Math.random() > 0.5 ? '50%' : '2px'}`;
      burst.appendChild(p);
    }
    anchor.style.position = 'relative';
    anchor.appendChild(burst);
    setTimeout(() => burst.remove(), 1200);
  }

  /* ── Shuffle ───────────────────────────── */
  shufflePool(arr) {
    const a = [...arr];
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a.slice(0, Math.min(EXERCISES_PER_SESSION, a.length));
  }

  /* ── Render shell ──────────────────────── */
  open() { this.refreshSidebar(); this.updateXPBar(); }

  _levelGroups() {
    const levels = [...new Set(TOPICS.map(t => t.level))];
    return levels.map(lv => {
      const lm = LEVEL_META[lv] || {};
      const topics = TOPICS.filter(t => t.level === lv);
      return `<li class="gm-level-group" data-level="${lv}">
        <span class="gm-level-label gm-lv-${lm.cls}">${lm.emoji || ''} ${lv}</span>
        <ul class="gm-topic-list">
          ${topics.map(t => this._topicItem(t)).join('')}
        </ul>
      </li>`;
    }).join('');
  }

  render() {
    const masteredCount = TOPICS.filter(t => this.mastery(t.id) >= 80).length;
    const groups = this._levelGroups();

    this.container.innerHTML = `
      <div class="gm-shell">
        <aside class="gm-sidebar">
          <div class="gm-sidebar-hd">
            <span class="gm-sidebar-title">Grammatikthemen</span>
            <span class="gm-overall-pct" id="gm-overall-pct">${this.overallPct()}%</span>
          </div>
          ${this._dailyXPBar()}
          <div class="gm-topic-scroll">
            <ul class="gm-topic-groups" id="gm-topic-groups">${groups}</ul>
          </div>
        </aside>
        <main class="gm-main" id="gm-main">
          <div class="gm-welcome">
            <div class="gm-welcome-hero">
              <div class="gm-welcome-icon">🧠</div>
              <h2>Grammatik-Drill</h2>
              <p>24 Themen · A1 bis B2 · 192 Aufgaben</p>
            </div>
            <div class="gm-welcome-stats">
              <div class="gm-welcome-stat">
                <span class="gm-wstat-val">${masteredCount}</span>
                <span class="gm-wstat-label">🏆 Gemeistert</span>
              </div>
              <div class="gm-welcome-stat">
                <span class="gm-wstat-val">${this.overallPct()}%</span>
                <span class="gm-wstat-label">📊 Gesamt</span>
              </div>
              <div class="gm-welcome-stat">
                <span class="gm-wstat-val">${this.dailyXP}</span>
                <span class="gm-wstat-label">⚡ XP heute</span>
              </div>
            </div>
            <p class="gm-welcome-cta">← Wähle ein Thema aus der linken Liste</p>
          </div>
        </main>
      </div>`;

    this.container.querySelectorAll('.gm-topic-btn').forEach(btn => {
      btn.addEventListener('click', () => this.openTopic(btn.dataset.id));
    });
  }

  _topicItem(t) {
    const m = this.mastery(t.id);
    const c = ringDash(m);
    const cls = masteryClass(m);
    const lv = LEVEL_META[t.level] || { cls: 'a1' };
    return `<li>
      <button class="gm-topic-btn gm-mc-${cls} gm-lv-${lv.cls}" data-id="${t.id}">
        <svg class="gm-ring" viewBox="0 0 32 32" aria-hidden="true">
          <circle cx="16" cy="16" r="14" class="gm-ring-bg"/>
          <circle cx="16" cy="16" r="14" class="gm-ring-fg" stroke-dasharray="${c}"/>
        </svg>
        <span class="gm-topic-name">${t.name}</span>
        ${m > 0 ? `<span class="gm-topic-pct">${m}%</span>` : ''}
      </button>
    </li>`;
  }

  refreshSidebar() {
    const groups = document.getElementById('gm-topic-groups');
    if (!groups) return;
    groups.innerHTML = this._levelGroups();
    const pct = document.getElementById('gm-overall-pct');
    if (pct) pct.textContent = `${this.overallPct()}%`;
    this.container.querySelectorAll('.gm-topic-btn').forEach(btn => {
      btn.addEventListener('click', () => this.openTopic(btn.dataset.id));
    });
  }

  /* ── Open topic ────────────────────────── */
  openTopic(id) {
    this.topicId = id;
    const topic = TOPICS.find(t => t.id === id);
    this.sessionExercises = this.shufflePool(topic.exercises);
    this.exIdx = 0;
    this.streak = 0;
    this.answered = false;
    this.refreshSidebar();
    this.highlightActiveTopic(id);
    this.renderExplanation(topic);
  }

  highlightActiveTopic(id) {
    this.container.querySelectorAll('.gm-topic-btn').forEach(b => {
      b.classList.toggle('gm-active', b.dataset.id === id);
    });
  }

  renderExplanation(topic) {
    const main = document.getElementById('gm-main');
    if (!main) return;
    const lv = LEVEL_META[topic.level] || { cls: 'a1', emoji: '' };
    const m = this.mastery(topic.id);
    main.innerHTML = `
      <div class="gm-topic-hd gm-topic-hd--${lv.cls}">
        <div class="gm-topic-hd-left">
          <div class="gm-topic-hd-badges">
            <span class="gm-level-badge gm-level-badge--${lv.cls}">${lv.emoji} ${topic.level}</span>
            <span class="gm-topic-ex-count">${topic.exercises.length} Aufgaben</span>
          </div>
          <h2 class="gm-topic-title">${topic.name}</h2>
          <p class="gm-topic-short">${topic.shortDesc}</p>
        </div>
        <div class="gm-topic-hd-right">
          <svg viewBox="0 0 32 32" class="gm-ring gm-ring-lg" aria-hidden="true">
            <circle cx="16" cy="16" r="14" class="gm-ring-bg"/>
            <circle cx="16" cy="16" r="14" class="gm-ring-fg gm-ring-lv-${lv.cls}" stroke-dasharray="${ringDash(m)}"/>
          </svg>
          <span class="gm-topic-mastery-pct">${m}%</span>
        </div>
      </div>
      <details class="gm-explanation" open>
        <summary><span class="gm-explanation-toggle-label">📖 Grammatikregel anzeigen</span><span class="gm-explanation-chevron">▾</span></summary>
        <div class="gm-explanation-body">${topic.explanation}</div>
      </details>
      <div id="gm-exercise-area"></div>`;
    this.renderExercise();
  }

  /* ── Exercise rendering ────────────────── */
  renderExercise() {
    const area = document.getElementById('gm-exercise-area');
    if (!area) return;
    if (this.exIdx >= this.sessionExercises.length) {
      this.showSummary();
      return;
    }
    const ex = this.sessionExercises[this.exIdx];
    const topic = TOPICS.find(t => t.id === this.topicId);
    this.answered = false;
    const dots = Array.from({ length: this.sessionExercises.length }, (_, i) => {
      const cls = i < this.exIdx ? 'gm-dot gm-dot-done' : i === this.exIdx ? 'gm-dot gm-dot-active' : 'gm-dot';
      return `<span class="${cls}"></span>`;
    }).join('');
    const streakHot = this.streak >= 3 ? ' gm-streak-hot' : '';
    const streakHtml = this.streak > 0
      ? `<span class="gm-streak-num">${this.streak}</span><span class="gm-streak-fire">🔥</span>`
      : `<span class="gm-streak-idle">– –</span>`;
    const comboHtml = this.combo >= 3
      ? `<div class="gm-combo-badge" id="gm-combo-badge">${this.combo}× COMBO</div>` : '';
    const tm = TYPE_META[ex.type] || { icon: '◦', label: ex.type };
    area.innerHTML = `
      <div class="gm-exercise-card" id="gm-ex-card">
        <div class="gm-ex-header">
          <div class="gm-progress-dots">${dots}</div>
          <div class="gm-streak-pill${streakHot}" id="gm-streak-pill">${streakHtml}</div>
        </div>
        <div class="gm-ex-meta">
          <span class="gm-ex-type-badge gm-ex-type-${ex.type}">${tm.icon} ${tm.label}</span>
          <span class="gm-ex-counter">${this.exIdx + 1} / ${this.sessionExercises.length}</span>
        </div>
        ${comboHtml}
        <div class="gm-ex-body" id="gm-ex-body">
          ${this.renderExerciseContent(ex)}
        </div>
        <div class="gm-ex-actions" id="gm-ex-actions">
          <button class="gm-btn-check" id="gm-btn-check">Prüfen →</button>
        </div>
        <div class="gm-feedback" id="gm-feedback" hidden></div>
      </div>`;
    this.bindExerciseEvents(ex);
  }

  _hint(text) {
    return `<p class="gm-ex-hint"><span class="gm-hint-chip">💡</span>${text}</p>`;
  }

  renderExerciseContent(ex) {
    if (ex.type === 'mc') {
      const opts = ex.options.map((o, i) => `
        <label class="gm-mc-option">
          <input type="radio" name="gm-mc" value="${i}">
          <span class="gm-mc-letter">${MC_LETTERS[i]}</span>
          <span class="gm-mc-text">${o}</span>
        </label>`).join('');
      return `<p class="gm-ex-prompt">${ex.prompt}</p>
        ${this._hint(ex.hint)}
        <div class="gm-mc-options">${opts}</div>`;
    }
    if (ex.type === 'gap') {
      const [before, after] = ex.prompt.split('___');
      return `<p class="gm-ex-prompt">${before}<input class="gm-gap-input" id="gm-gap" autocomplete="off" spellcheck="false" placeholder="…"><span>${after || ''}</span></p>
        ${this._hint(ex.hint)}`;
    }
    if (ex.type === 'error') {
      return `<p class="gm-ex-prompt">${ex.prompt}</p>
        ${this._hint(ex.hint)}
        <div class="gm-error-box">
          <div class="gm-error-sentence" id="gm-error-orig">${ex.sentence}</div>
          <input class="gm-gap-input gm-error-input" id="gm-gap" autocomplete="off" spellcheck="false" placeholder="Korrigierter Satz …" value="${ex.sentence}">
        </div>`;
    }
    if (ex.type === 'transform') {
      return `<p class="gm-ex-prompt">${ex.instruction}</p>
        <div class="gm-transform-inputs">
          <div class="gm-transform-s1">${ex.s1}</div>
          <div class="gm-transform-s2">${ex.s2}</div>
          <textarea class="gm-transform-area" id="gm-transform" rows="2" placeholder="Deine Antwort …"></textarea>
        </div>
        ${this._hint(ex.hint)}`;
    }
    return '';
  }

  bindExerciseEvents(ex) {
    const btn = document.getElementById('gm-btn-check');
    if (!btn) return;
    btn.addEventListener('click', () => {
      if (this.answered) { this.advance(); return; }
      if (ex.type === 'transform') {
        this.showTransformModel(ex);
      } else {
        this.handleCheck(ex);
      }
    });
    const area = document.getElementById('gm-transform');
    if (area) area.addEventListener('keydown', e => { if (e.key === 'Enter' && e.ctrlKey) btn.click(); });
    const gap = document.getElementById('gm-gap');
    if (gap) gap.addEventListener('keydown', e => { if (e.key === 'Enter') btn.click(); });
  }

  handleCheck(ex) {
    let correct = false;
    let userAnswer = '';
    if (ex.type === 'mc') {
      const sel = document.querySelector('input[name="gm-mc"]:checked');
      if (!sel) return;
      correct = parseInt(sel.value, 10) === ex.answer;
      userAnswer = ex.options?.[parseInt(sel.value, 10)] ?? sel.value;
    } else if (ex.type === 'gap') {
      userAnswer = document.getElementById('gm-gap')?.value.trim() ?? '';
      correct = userAnswer.toLowerCase() === ex.answer.toLowerCase();
    } else if (ex.type === 'error') {
      userAnswer = document.getElementById('gm-gap')?.value.trim() ?? '';
      correct = userAnswer.toLowerCase() === ex.answer.toLowerCase();
    }
    this.showFeedback(ex, correct, userAnswer);
  }

  showFeedback(ex, correct, userAnswer = '') {
    this.answered = true;
    const prevMastery = this.mastery(this.topicId);

    if (correct) {
      this.streak++;
      this.combo++;
      this.recordAnswer(this.topicId, true);

      // Variable-ratio XP — the core Skinner mechanic
      const xp = this.calcXP(this.combo);
      this.sessionXP += xp.amount;
      this.dailyXP += xp.amount;
      this.saveDailyXP();
      this.updateXPBar();

      const card = document.getElementById('gm-ex-card');
      this.showXPPopup(card, xp);
      this.animateCard(true);
      this.checkMilestone(this.topicId, prevMastery);
    } else {
      this.streak = 0;
      this.combo = 0;
      this.recordAnswer(this.topicId, false);
      this.animateCard(false);
    }

    const fb = document.getElementById('gm-feedback');
    if (fb) {
      fb.hidden = false;
      fb.className = `gm-feedback ${correct ? 'gm-feedback-ok' : 'gm-feedback-err'}`;
      const correctMsg = ['Richtig!', 'Perfekt!', 'Ausgezeichnet!', 'Super!', 'Genau!'][Math.floor(Math.random() * 5)];
      fb.innerHTML = correct
        ? `<span class="gm-fb-icon">✓</span> <strong>${correctMsg}</strong> ${ex.explain}`
        : `<span class="gm-fb-icon">✗</span> <strong>Nicht ganz.</strong> Richtig: <em>${ex.answer}</em><br>${ex.explain}
           <div id="gm-explain-panel" class="gm-explain-panel">
             <div class="gm-explain-loading">Mira erklärt</div>
           </div>`;

      if (!correct) {
        this.fetchBilingualExplanation(ex, userAnswer);
      }
    }

    const btn = document.getElementById('gm-btn-check');
    if (btn) btn.textContent = 'Weiter →';

    // Update streak pill in-place
    const pill = document.getElementById('gm-streak-pill');
    if (pill) {
      pill.className = `gm-streak-pill${this.streak >= 3 ? ' gm-streak-hot' : ''}`;
      pill.innerHTML = this.streak > 0
        ? `<span class="gm-streak-num">${this.streak}</span><span class="gm-streak-fire">🔥</span>`
        : `<span class="gm-streak-idle">– –</span>`;
      if (correct && this.streak > 1) pill.classList.add('gm-streak-pop');
      pill.addEventListener('animationend', () => pill.classList.remove('gm-streak-pop'), { once: true });
    }

    // Update combo badge
    const existing = document.getElementById('gm-combo-badge');
    if (this.combo >= 3) {
      if (existing) { existing.textContent = `${this.combo}× COMBO`; existing.classList.add('gm-combo-pulse'); }
      else {
        const cb = document.createElement('div');
        cb.id = 'gm-combo-badge'; cb.className = 'gm-combo-badge gm-combo-pulse';
        cb.textContent = `${this.combo}× COMBO`;
        document.getElementById('gm-ex-card')?.insertBefore(cb, document.getElementById('gm-ex-body'));
      }
    } else if (existing) { existing.remove(); }

    this.refreshSidebar();
  }

  async fetchBilingualExplanation(ex, userAnswer) {
    const topic = TOPICS.find(t => t.id === this.topicId);
    if (!topic) return;
    try {
      const resp = await fetch('/api/mira/grammatik/explain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          topic_name: topic.name,
          topic_level: topic.level,
          exercise_type: ex.type,
          prompt: ex.prompt ?? ex.sentence ?? '',
          correct_answer: ex.answer,
          user_answer: userAnswer,
        }),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      this.showBilingualExplanation(data);
    } catch {
      // silent — the static explanation from ex.explain is already shown
    }
  }

  showBilingualExplanation(data) {
    const panel = document.getElementById('gm-explain-panel');
    if (!panel) return;
    const showNative = data.explanation_language !== 'de';
    const nativeLabel = data.native_language_name || 'English';
    panel.innerHTML = `
      <div class="gm-explain-block gm-explain-de">
        <div class="gm-explain-lang">🇩🇪 Deutsch</div>
        <div>${data.de}</div>
      </div>
      ${showNative ? `
      <div class="gm-explain-block gm-explain-native">
        <div class="gm-explain-lang">${nativeLabel}</div>
        <div>${data.native}</div>
      </div>` : ''}`;
  }

  showTransformModel(ex) {
    this.answered = true;
    const fb = document.getElementById('gm-feedback');
    if (fb) {
      fb.hidden = false;
      fb.className = 'gm-feedback gm-feedback-model';
      fb.innerHTML = `<strong>Musterlösung:</strong> <em>${ex.answer}</em><br>${ex.explain}
        <div class="gm-self-rate">
          <button class="gm-rate-btn gm-rate-ok" data-correct="true">✓ Richtig</button>
          <button class="gm-rate-btn gm-rate-almost" data-correct="false">≈ Fast</button>
          <button class="gm-rate-btn gm-rate-no" data-correct="false">✗ Nochmal</button>
        </div>`;
      fb.querySelectorAll('.gm-rate-btn').forEach(b => {
        b.addEventListener('click', () => {
          const correct = b.dataset.correct === 'true';
          const prevMastery = this.mastery(this.topicId);
          this.recordAnswer(this.topicId, correct);
          if (correct) {
            this.streak++; this.combo++;
            const xp = this.calcXP(this.combo);
            this.sessionXP += xp.amount;
            this.dailyXP += xp.amount;
            this.saveDailyXP();
            this.updateXPBar();
            this.showXPPopup(document.getElementById('gm-ex-card'), xp);
            this.checkMilestone(this.topicId, prevMastery);
          } else {
            this.streak = 0; this.combo = 0;
          }
          const btn = document.getElementById('gm-btn-check');
          if (btn) btn.textContent = 'Weiter →';
          this.refreshSidebar();
        });
      });
    }
    const btn = document.getElementById('gm-btn-check');
    if (btn) btn.textContent = 'Weiter →';
  }

  advance() {
    this.exIdx++;
    this.answered = false;
    this.renderExercise();
  }

  /* ── Summary ───────────────────────────── */
  showSummary() {
    const topic = TOPICS.find(t => t.id === this.topicId);
    const m = this.mastery(this.topicId);
    const area = document.getElementById('gm-exercise-area');
    if (!area) return;

    const xpEarned = this.sessionXP;
    this.sessionXP = 0; // reset for next topic

    const goalPct = Math.min(100, Math.round((this.dailyXP / this.dailyGoal) * 100));
    const goalDone = this.dailyXP >= this.dailyGoal;

    area.innerHTML = `
      <div class="gm-summary" id="gm-summary-card">
        <div class="gm-summary-icon">${m >= 80 ? '🏆' : m >= 50 ? '📈' : '💪'}</div>
        <h3>Runde abgeschlossen!</h3>
        <p><strong>${topic.name}</strong></p>
        <div class="gm-summary-mastery">
          <svg viewBox="0 0 32 32" class="gm-ring gm-ring-lg" aria-hidden="true">
            <circle cx="16" cy="16" r="14" class="gm-ring-bg"/>
            <circle cx="16" cy="16" r="14" class="gm-ring-fg" stroke-dasharray="${ringDash(m)}"/>
          </svg>
          <span class="gm-summary-pct">${m}%</span>
        </div>
        <div class="gm-summary-xp">
          <span class="gm-summary-xp-bolt">⚡</span>
          <span>+<b>${xpEarned}</b> XP in dieser Runde</span>
        </div>
        <div class="gm-summary-goal">
          <div class="gm-summary-goal-label">
            <span>Tagesziel: ${this.dailyXP} / ${this.dailyGoal} XP</span>
            ${goalDone ? '<span class="gm-goal-done">✓ Ziel erreicht!</span>' : ''}
          </div>
          <div class="gm-xp-track"><div class="gm-xp-fill" style="width:${goalPct}%"></div></div>
        </div>
        <p class="gm-summary-hint">${m >= 80 ? 'Ausgezeichnet! Weiter so!' : m >= 50 ? 'Gute Arbeit! Übe weiter.' : 'Noch etwas üben – du schaffst das!'}</p>
        <div class="gm-summary-actions">
          <button class="gm-btn-restart">🔄 Nochmal üben</button>
          <button class="gm-btn-next">Nächstes Thema →</button>
        </div>
      </div>`;

    // Confetti burst on good performance
    if (m >= 70 || xpEarned >= 60) {
      requestAnimationFrame(() => this.spawnParticles(document.getElementById('gm-summary-card')));
    }

    area.querySelector('.gm-btn-restart')?.addEventListener('click', () => this.openTopic(this.topicId));
    area.querySelector('.gm-btn-next')?.addEventListener('click', () => {
      const idx = TOPICS.findIndex(t => t.id === this.topicId);
      const next = TOPICS[idx + 1];
      if (next) this.openTopic(next.id);
    });
    this.refreshSidebar();
  }
}
