"""B1 Teil 2 'Über ein Thema sprechen': the topics with their two text cards.

As in telc B1 each partner gets a different short text: one person's view of the topic.
The learner holds card A, Mira card B. The cards were taken from Sahil's collection of
recent exam topics (gurmeets.pdf, 2026-10-20), corrected and lightly shortened; where the
collection had only one person, the second view was written to match.
"""

from typing import Any

# Areas in the order the topic picker shows them.
AREAS = (
    "Wohnen & Zusammenleben",
    "Familie, Freunde & Feste",
    "Arbeit, Geld & Lernen",
    "Freizeit, Sport & Urlaub",
    "Medien & Technik",
    "Essen, Einkaufen & Mode",
    "Verkehr & Mobilität",
)

CARD_SUBPOINTS = (
    "Erzähl Mira, was {name} auf deiner Karte meint.",
    "Hör zu, was Miras Person sagt, und reagiere darauf.",
    "Erzähl von deinen eigenen Erfahrungen – auch aus deinem Heimatland.",
    "Sag deine Meinung, begründe sie und frag Mira nach ihrer.",
)


def _card(person: str, text: str) -> dict[str, str]:
    return {"person": person, "name": person.split(",")[0], "text": text}


def _theme(topic_id: str, area: str, title: str, a: tuple[str, str], b: tuple[str, str]) -> dict[str, Any]:
    learner_card = _card(*a)
    return {
        "id": topic_id,
        "area": area,
        "title": title,
        "learner_card": learner_card,
        "partner_card": _card(*b),
        "subpoints": [point.format(name=learner_card["name"]) for point in CARD_SUBPOINTS],
    }


_W, _F, _A, _Z, _M, _E, _V = AREAS

CARD_THEMES = (
    # Wohnen & Zusammenleben
    _theme("b1t2_schoener_wohnen", _W, "Schöner Wohnen",
           ("Bernd Rischer, 46 Jahre, Architekt", "Ich liebe schöne Möbel und Bilder! In meiner Wohnung habe ich sogar ein paar Antiquitäten und moderne Designermöbel. Außerdem ist meine Wohnung immer aufgeräumt, und alles hat seinen festen Platz. So fühle ich mich einfach wohl!"),
           ("Julia Lochner, 23 Jahre, Friseurin", "Für mich spielt es keine Rolle, wie meine Einrichtung aussieht. Wichtig ist, dass die Möbel bequem und praktisch sind. Auch die Qualität spielt eine Rolle. Denn wenn man Geld ausgibt, will man ja auch etwas davon haben.")),
    _theme("b1t2_haus_mieten", _W, "Ein Haus kaufen oder mieten?",
           ("Andrea Wegmann, 35 Jahre, Taxifahrerin", "Vor sechs Jahren haben mein Mann und ich ein eigenes Haus gekauft. Natürlich mussten wir dafür sehr viel Geld ausgeben. Aber eine Miete ist jeden Monat auch sehr teuer. Außerdem sind ein Garten und viel Platz zum Spielen für unsere Kinder sehr wichtig."),
           ("Lina Müller, 23 Jahre, Reiseführerin", "Ein Haus besitzen? Nein, das ist mir nicht wichtig. Ich lebe allein und brauche nur eine kleine Wohnung. Ich weiß auch noch nicht, ob ich in den nächsten Jahren aus beruflichen Gründen ins Ausland ziehen muss.")),
    _theme("b1t2_wg", _W, "Leben in einer Wohngemeinschaft",
           ("Frank Hollmann, 34 Jahre, Friseur", "Früher habe ich mit Freunden in einer WG gewohnt. Wir hatten aber viele Meinungsverschiedenheiten, zum Beispiel über die Hausarbeit, den Müll und die Lebensmittel. Jetzt wohne ich allein und genieße meine Unabhängigkeit."),
           ("Clara Reppenhagen, 28 Jahre, Bürokauffrau", "Ich lebe gern in einer WG. Wir können viele Dinge teilen und uns gegenseitig helfen, wenn jemand ein Problem hat. Wenn ich später einmal heirate, denke ich vielleicht anders darüber.")),
    _theme("b1t2_ausziehen", _W, "Ausziehen oder bei den Eltern wohnen?",
           ("Carsten Daubner, 18 Jahre, Auszubildender", "Pünktlich zu meinem 18. Geburtstag bin ich ausgezogen. Meine Wohnung hat nur ein Zimmer, eine kleine Küche und ein Bad, aber zum Glück ist sie nicht so teuer. Meine Eltern wollten, dass ich zuerst meine Ausbildung beende. Aber ich brauche meine Freiheit und möchte auf eigenen Beinen stehen. Jetzt geben sie mir sogar ein bisschen Geld für die Miete."),
           ("Jenny Groh, 21 Jahre, Studentin", "Meine Eltern hätten nichts dagegen, wenn ich ausziehe. Sie würden mir sogar die Miete bezahlen. Aber was soll ich allein in einer kleinen Wohnung? Bei meinen Eltern habe ich nicht nur mein eigenes Zimmer, sondern auch den Garten. Klar, bis zur Uni brauche ich lange, aber meine Mutter leiht mir ihr Auto.")),
    _theme("b1t2_allein_wohnen", _W, "Allein wohnen",
           ("Eva Dorn, 35 Jahre, Kosmetikerin", "Ich lebe gern allein. So kann ich tun und lassen, was ich will. Niemand mischt sich in meine Angelegenheiten ein. Wenn ich mich mal einsam fühle, treffe ich mich mit Freunden oder besuche meine Eltern."),
           ("Bernd Mannsfeldt, 42 Jahre, Malermeister", "Ich kann mir nicht vorstellen, allein zu leben. Das wäre mir zu langweilig! Ich lebe mit meiner Frau, unseren drei Kindern und meinem Schwiegervater zusammen. Bei uns ist immer etwas los, aber das ist auch gut so.")),
    _theme("b1t2_nachbarn", _W, "Nachbarn",
           ("Enna Streif, 24 Jahre, Büroangestellte", "In unserem Haus wohnen so viele Leute, dass ich gar nicht alle Nachbarn kennen kann. Außerdem bin ich erst vor ein paar Wochen eingezogen und kenne hier noch niemanden. Unter Nachbarn gibt es leider oft Streit, deshalb bin ich froh, wenn ich meine Ruhe habe."),
           ("Chris Gebhardt, 21 Jahre, Büroangestellter", "Ich verstehe mich sehr gut mit meinen Nachbarn. Sie sind ungefähr so alt wie ich. Manchmal machen wir kleine Partys und besuchen uns gegenseitig. Ein Nachbar hat mir auch schon oft geholfen, denn er ist Handwerker und kann viel reparieren.")),
    _theme("b1t2_umzug", _W, "Oft umziehen?",
           ("Hassan al-Amiri, 38 Jahre, Maler", "Ich bin sehr oft umgezogen, meistens alle vier bis fünf Jahre. Immer eine neue Umgebung mit neuen Nachbarn – das hat mir immer gutgetan. Ich halte es einfach nicht lange an einem Ort aus, denn ich brauche die Veränderung."),
           ("Sabine Igel, 45 Jahre, Floristin", "Mein Mann und ich haben vor Kurzem ein Haus gekauft. Wir wollten nicht mehr Mieter sein und hatten keine Lust mehr auf Umzüge. Wir wohnen jetzt auf dem Land und fühlen uns dort sehr wohl. Mit unseren Nachbarn sind wir befreundet. Wahrscheinlich ziehen wir nie wieder um.")),
    _theme("b1t2_gemeinschaftsgarten", _W, "Ein Gemeinschaftsgarten",
           ("Lisa Feldmann, 43 Jahre, Kamerafrau", "Wir haben seit einem Jahr ein Beet in einem Gemeinschaftsgarten. Dort bauen wir Gemüse und Kräuter an. So wissen wir, wo unser Essen herkommt, und können sicher sein, dass es wirklich bio ist. Außerdem macht uns die Arbeit im Freien viel Freude."),
           ("Harald Dauber, 29 Jahre, Kaufmann", "Meine Eltern haben ein Beet in einem Gemeinschaftsgarten. Da gibt es oft Stress, zum Beispiel wenn es lange nicht regnet und die teuren Pflanzen vertrocknen. Und wenn sie in Urlaub fahren wollen, muss jemand für sie gießen. Ich kaufe mein Gemüse lieber im Laden.")),
    _theme("b1t2_gaeste", _W, "Gäste zu Hause",
           ("Karin Ferbeck, 34 Jahre, Lehrerin", "Ich bin nicht gern allein, deshalb freue ich mich über jeden Gast. Ich habe extra ein Gästezimmer eingerichtet, damit Freunde und Verwandte bei mir übernachten können."),
           ("Niklas Weber, 34 Jahre, Informatiker", "Ich lade eigentlich selten Gäste zu mir nach Hause ein. Kochen, sich um die Gäste kümmern und so weiter – das ist mir zu anstrengend! Und Überraschungsbesuche mag ich überhaupt nicht.")),
    # Familie, Freunde & Feste
    _theme("b1t2_beste_freunde", _F, "Beste Freunde",
           ("Ella Wegmann, 23 Jahre, Studentin", "Ich kenne meine beste Freundin schon seit meiner Kindheit. Sie wohnt zwar weit weg von mir, aber wir telefonieren ganz oft. Wir kennen uns sehr gut und erzählen uns alles. Streit gibt es zwischen uns überhaupt nicht."),
           ("Max Berger, 25 Jahre, Koch", "Ich habe keinen besten Freund. Aber durch meinen Sportverein kenne ich viele Leute. Wir haben das gleiche Hobby, deshalb treffen wir uns am Wochenende und trainieren zusammen. Danach gehen wir ab und zu in die Kneipe.")),
    _theme("b1t2_hochzeit", _F, "Heiraten und Hochzeit",
           ("Marie Ode, 28 Jahre, Sekretärin", "Ich habe mir schon immer eine große Hochzeitsfeier gewünscht, denn meine Hochzeit soll der schönste Tag in meinem Leben werden. Mein Verlobter und ich planen eine unvergessliche Feier mit mehr als 70 Gästen. Sie soll drei Tage dauern."),
           ("Martin Krause, 43 Jahre, Informatiker", "Ich wohne seit acht Jahren mit meiner Partnerin zusammen. Eine Hochzeitsfeier spielt für uns keine wichtige Rolle. Wir fühlen uns auch ohne Trauschein sehr wohl. Auch in Zukunft planen wir keine Hochzeit.")),
    _theme("b1t2_verwandtschaft", _F, "Verwandte und Familienfeste",
           ("Tobias Heinze, 26 Jahre, Büroangestellter", "Ich liebe Familienfeste! Einmal im Jahr trifft sich unsere ganze Verwandtschaft. Dann essen, lachen und feiern wir zusammen, manchmal wird sogar getanzt. Einige Verwandte wohnen sehr weit weg. Es ist schön, sich wiederzusehen und Erinnerungen auszutauschen."),
           ("Maria Ott, 28 Jahre, Sekretärin", "Ich habe nicht viel Kontakt zu meinen Verwandten. Die meiste Zeit verbringe ich mit meinen Freunden, besonders mit meinen engen Freunden, denn sie helfen mir in schwierigen Zeiten.")),
    _theme("b1t2_grosseltern", _F, "Großeltern",
           ("Melissa Junghans, 23 Jahre, Studentin", "Leider habe ich meine Großeltern nie kennengelernt. Ich hätte gern mit ihnen über ihre Kindheit und unsere Familiengeschichte gesprochen. Ich hätte ihnen so viele Fragen gestellt."),
           ("Michael Schmidt, 32 Jahre, Manager", "Ich sehe meine Großeltern nur selten. Sie sind schon alt und erzählen immer die gleichen Geschichten von früher. Das finde ich langweilig, aber so ist das eben. Manche Menschen in diesem Alter leben einfach in einer anderen Welt.")),
    _theme("b1t2_freizeitstress", _F, "Kinder im Freizeitstress",
           ("Marie Baumann, 37 Jahre, Hausfrau", "Wir haben unseren Sohn gefragt, ob er im Verein Sport machen möchte. Dazu hatte er keine Lust, aber er wollte unbedingt einen Malkurs machen. Jetzt besucht er schon seit drei Jahren Mal- und Zeichenkurse, und das macht ihm sehr viel Spaß. Für Sport interessiert er sich nicht."),
           ("Volker Diestel, 35 Jahre, Autohändler", "Wir wollten, dass unsere Tochter zwei Musikinstrumente lernt und auch Sport im Verein macht. Jetzt spielt sie Schlagzeug und macht Leichtathletik. Vielleicht fängt sie bald noch mit Gitarre an. Das würde uns sehr gefallen.")),
    _theme("b1t2_haustier", _F, "Haustiere für Kinder",
           ("Udo Franke, 39 Jahre, Betriebswirt", "Haustiere sind wichtig für Kinder. Ein Hund kann zum Beispiel ein guter Freund sein. Vor allem für Kinder, die sich oft allein fühlen oder schüchtern sind, ist das eine große Hilfe. Und mit Tieren lernen Kinder, sich um jemanden zu kümmern."),
           ("Saskia Vorbeck, 35 Jahre, Grafikerin", "Unser Sohn Timo wünscht sich einen Hund. Aber Timo ist erst sieben Jahre alt, und wir denken, dass er zu jung ist. Ein Hund macht viel Arbeit: Man muss ihn regelmäßig füttern und mit ihm spazieren gehen. Dafür fehlt Kindern meistens noch die Disziplin.")),
    _theme("b1t2_geburtstag", _F, "Geburtstag feiern",
           ("Niklas Lambert, 23 Jahre, Student", "Ich feiere meinen Geburtstag nicht besonders. Für mich ist der Geburtstag ein Tag wie jeder andere. Partys und Geschenke finde ich völlig überflüssig. Es gibt wichtigere Dinge im Leben."),
           ("Lena Reimer, 26 Jahre, Bürokauffrau", "Ich freue mich jedes Jahr wie ein kleines Kind auf meinen Geburtstag. An diesem Tag nehme ich mir immer frei und mache abends eine schöne Party. Meine Freunde und meine Familie kennen das schon. Eine Geburtstagsfeier gehört für mich einfach dazu.")),
    _theme("b1t2_grosse_feier", _F, "Eine große Familienfeier",
           ("Christina Berg, 41 Jahre, Mechatronikerin", "Unsere Großmutter feiert bald ihren 80. Geburtstag. Wir feiern bei uns im Garten, das passt gut für unsere große Familie, und die Kinder haben Platz zum Spielen. Seit Wochen überlegen wir, wer was kocht. Es gibt viel zu tun, aber es macht auch Spaß!"),
           ("Sybille Sauer, 43 Jahre, Designerin", "Gestern haben wir den 50. Hochzeitstag unserer Eltern in einem Restaurant gefeiert. So mussten wir uns nicht um die Vorbereitung kümmern, nur das Menü hatten wir vorher bestellt. Die Kinder haben sich ein bisschen gelangweilt, aber den Erwachsenen hat es gut gefallen.")),
    _theme("b1t2_klassentreffen", _F, "Klassentreffen",
           ("Steffi Arnold, 29 Jahre, Redakteurin", "Wir veranstalten jedes Jahr ein Klassentreffen, immer am selben Ort und zur selben Zeit. Natürlich haben wir auch eine WhatsApp-Gruppe, so wissen wir immer, wer kommt. Wir sitzen dann stundenlang zusammen, und es ist immer sehr lustig. Ich freue mich jedes Jahr auf das Wiedersehen."),
           ("Heike Bittner, 36 Jahre, Hausfrau", "An meine Schulzeit denke ich nicht gern zurück, an meine Mitschüler eigentlich auch nicht. Das alles ist so lange her, und ich habe damit abgeschlossen. Mich interessiert auch nicht, was aus den Leuten geworden ist.")),
    _theme("b1t2_mahlzeiten", _F, "Gemeinsame Mahlzeiten",
           ("Stefan Wilkens, 41 Jahre, Ingenieur", "Gemeinsame Mahlzeiten sind in unserer Familie sehr wichtig. Wir helfen alle beim Kochen. Mindestens einmal am Tag, meistens abends, sitzen wir alle an unserem großen Tisch, essen und erzählen uns, was am Tag los war. Beim Essen fällt das Erzählen leicht."),
           ("Heike Bittner, 36 Jahre, Hausfrau", "Mein Mann und ich arbeiten, und unser Sohn studiert. So hat jeder seinen eigenen Rhythmus, und wir sitzen fast nie zusammen an einem Tisch. Ich finde das in Ordnung. So ist das eben in unserer Zeit.")),
    # Arbeit, Geld & Lernen
    _theme("b1t2_arbeitszeiten", _A, "Arbeitszeiten",
           ("Herr Klausen, 55 Jahre, Geschäftsinhaber", "Ich bin mein eigener Chef, deshalb habe ich keine geregelten Arbeitszeiten. Zum Glück läuft mein Bekleidungsgeschäft gut. Obwohl ich nur sehr wenig Urlaub machen kann und immer abends und am Wochenende arbeiten muss, will ich nicht klagen."),
           ("Frau Haffner, 43 Jahre, Tierärztin", "Zurzeit arbeite ich Teilzeit, das heißt nur vormittags. Neben der Hausarbeit kümmere ich mich um unsere kleinen Kinder. In ein paar Jahren, wenn sie größer sind, möchte ich wieder ganztags arbeiten. Darüber habe ich schon mit meinem Mann gesprochen. Er wird mich dabei unterstützen.")),
    _theme("b1t2_geld", _A, "Geld sparen oder ausgeben?",
           ("Enrico Sammer, 34 Jahre, Optiker", "Ich bin ein sparsamer Mensch und überlege genau, was ich kaufe. Überflüssige und teure Dinge kaufe ich auf keinen Fall. Mir ist es wichtig, Geld zu sparen."),
           ("Nicole Streidel, 25 Jahre, Floristin", "Ich verdiene mein Geld, um shoppen zu gehen. Ich kaufe alles, was mir gefällt. Mir ist egal, ob ich diese Dinge wirklich brauche oder nicht. Man lebt ja nur einmal.")),
    _theme("b1t2_stress", _A, "Stress",
           ("Susi Kramer, 27 Jahre, Krankenpflegerin", "Ich bin sehr beschäftigt, und die Arbeit wächst mir langsam über den Kopf. Deshalb bin ich immer sehr erschöpft. Ich möchte mehr Zeit für meine eigenen Interessen und zum Entspannen haben. Auch mit meinem Mann und den Kindern möchte ich mehr unternehmen."),
           ("Dieter Hahn, 49 Jahre, Journalist", "Ich bin ein sehr lebhafter und neugieriger Mensch. Für mich ist Abwechslung im Leben wichtig. Ich habe keine Ahnung, was Stress bedeutet. Ich bin immer unterwegs, und das macht mir Spaß. Ich fühle mich wohl, wenn ich viel zu tun habe.")),
    _theme("b1t2_lebenslanges_lernen", _A, "Lebenslanges Lernen",
           ("Karsten Dressel, 26 Jahre, Student", "Nach dem Abitur habe ich mit dem Studium angefangen. Danach möchte ich auf keinen Fall weiterlernen – irgendwann reicht es. Dann möchte ich Geld verdienen und meine Freizeit genießen. Ich hätte auch gern Zeit für mich und meine Familie."),
           ("Lena Weise, 32 Jahre, Finanzbeamtin", "Aus meiner Sicht sollte man immer versuchen, etwas Neues zu lernen. Je mehr sich die Welt verändert, desto mehr sollten wir lernen. Man kann es sich einfach nicht leisten, „stehen zu bleiben“. Deshalb nehme ich oft an Kursen teil, um mein Wissen aufzufrischen.")),
    # Freizeit, Sport & Urlaub
    _theme("b1t2_sport", _Z, "Sport treiben",
           ("Manuel Gertz, 41 Jahre, Förster", "Ich treibe jeden Tag Sport. Mir ist egal, ob das Wetter schön oder schlecht ist. Ich jogge eine Stunde um den See, am liebsten, wenn die Sonne untergeht. Dann fühle ich mich wohl."),
           ("Patrizia Schröder, 28 Jahre, Metzgerin", "Sport ist mir zu stressig. Wenn ich mit der Arbeit fertig bin, ziehe ich mir bequeme Kleidung an und entspanne mich im Sessel. Dazu höre ich Jazz und lese Comics.")),
    _theme("b1t2_fitnessstudio", _Z, "Sport im Fitnessstudio",
           ("Rami Haddad, 33 Jahre, Maler", "Ich gehe regelmäßig ins Fitnessstudio. Dort gibt es tolle Geräte und vor allem eine sehr gute Beratung. Wenn man etwas wissen möchte, ist immer jemand da. Und das Gute ist: Wind und Wetter spielen keine Rolle."),
           ("Kurt Baumgart, 47 Jahre, IT-Systemelektroniker", "Das ist nichts für mich. Die Fahrt ins nächste Fitnessstudio dauert etwa 20 Minuten, und dann müsste ich dort auch noch mit Fremden trainieren. Darauf habe ich keine Lust. Ich habe mir zu Hause ein Sportzimmer eingerichtet. So kann ich trainieren, ohne das Haus zu verlassen.")),
    _theme("b1t2_tanzen", _Z, "Tanzen",
           ("Marie Müller, 20 Jahre, Studentin", "Ich bin ein musikalischer Mensch und tanze sehr gern. Beim Tanzen kann ich mich gut entspannen. Ich habe auch schon einige Tanzkurse gemacht. Am Wochenende gehe ich regelmäßig mit Freundinnen in die Disco und tanze, bis ich müde bin. Das macht mir viel Spaß."),
           ("Martin Berger, 40 Jahre, Verkäufer", "Ich höre gern Musik, aber Tanzen liegt mir nicht. Meine Frau wollte mich oft überreden, einen Tanzkurs zu machen. Aber das hat sie bis jetzt nicht geschafft. Ich will kein großer Tänzer werden.")),
    _theme("b1t2_sammeln", _Z, "Sammeln als Hobby",
           ("Carsten Martens, 23 Jahre, Angestellter", "Als Kind habe ich kleine Spielzeugautos gesammelt, aber jetzt sammle ich nichts mehr. Ich finde Sammeln anstrengend: Man muss immer nach Dingen suchen, die man noch nicht hat, und dafür auch noch ziemlich viel Geld ausgeben."),
           ("Silke Bauer, 21 Jahre, Studentin", "Sammeln ist immer noch mein Hobby. Vor allem sammle ich Figuren aus berühmten Filmen. Manche Leute sagen, das ist Zeitverschwendung. Das finde ich nicht. Immer wenn ich eine schöne Figur gefunden habe, fühle ich mich wohl und vergesse den Stress im Alltag.")),
    _theme("b1t2_wochenende", _Z, "Am Wochenende etwas unternehmen?",
           ("Nina Lorenz, 27 Jahre, Erzieherin", "Ich freue mich immer auf das Wochenende. Mit meinen Freundinnen und Freunden plane ich, was wir machen. Oft gehen wir ins Restaurant, ins Kino oder ins Konzert. Wenn wir überhaupt keine Idee haben, treffen wir uns bei mir und machen uns einen gemütlichen Abend."),
           ("Tom Becker, 38 Jahre, Krankenpfleger", "Unter der Woche arbeite ich sehr viel, deshalb bleibe ich am Wochenende am liebsten zu Hause. Ich schlafe lange, lese ein Buch oder koche etwas Schönes. Für Restaurants und Konzerte habe ich am Wochenende keine Energie.")),
    _theme("b1t2_urlaub_freunde", _Z, "Urlaub mit Freunden",
           ("Jens Mühle, 30 Jahre, Ingenieur", "Es wäre mir zu langweilig, den Urlaub allein zu verbringen. Deshalb mache ich immer mit meinen Freunden Urlaub. Wir unternehmen viel zusammen und organisieren gemeinsame Ausflüge."),
           ("Charlotte Reppenhagen, 28 Jahre, Bürokauffrau", "Mein Mann und ich fahren nie mit Bekannten in den Urlaub. Wir möchten Ruhe und Erholung, deshalb genießen wir diese Zeit lieber zu zweit. In einer Gruppe wäre das zu schwierig.")),
    _theme("b1t2_idealer_urlaub", _Z, "Der ideale Urlaub",
           ("Katrin Wolf, 35 Jahre, Chemikerin", "Im Urlaub möchte ich mich entspannen: stundenlang am Strand liegen, ein gutes Buch lesen, schön essen gehen oder einfach gar nichts tun. Meine Arbeit ist anstrengend genug. Da brauche ich im Urlaub viel Erholung."),
           ("Torsten Frankenberger, 40 Jahre, Busfahrer", "Im Urlaub will ich viel Sport machen, Ausflüge unternehmen und Neues entdecken. Für mich ist ein Abenteuerurlaub der ideale Urlaub. Langweilen kann ich mich, wenn ich wieder zu Hause bin.")),
    _theme("b1t2_abenteuer", _Z, "Abenteuer erleben",
           ("Markus Traut, 36 Jahre, Fotograf", "Ich habe schon einige echte Abenteuer erlebt. In Namibia haben wir zum Beispiel wilde Tiere aus nächster Nähe beobachtet. Das war unvergesslich. Auch beim Klettern ohne Seil und beim Tauchen mit Haien hatte ich diesen Adrenalinkick."),
           ("Sibel Ortaköy, 31 Jahre, Bankkauffrau", "Das Besondere finde ich meistens im Sommerurlaub an schönen Orten – am Meer, auf einem Berg oder in einem Tal. Dort bleibe ich dann viele Stunden und genieße die Aussicht. Mehr Abenteuer brauche ich nicht.")),
    _theme("b1t2_rapmusik", _Z, "Rapmusik",
           ("Oliver Schied, 44 Jahre, Elektriker", "Dieser schnelle Sprechgesang ist nichts für mich. Die Texte sind viel zu aggressiv und voller Beleidigungen. Die Hälfte versteht man nicht einmal. Da höre ich lieber ruhige Popmusik."),
           ("Sina May, 19 Jahre, Schülerin", "Ich liebe Rap. Die Musiker sprechen über interessante und wichtige Themen, es wird nie langweilig. Besonders gut gefällt mir, dass viele Rapper mit Sängern zusammenarbeiten und Rap und Pop mischen.")),
    # Medien & Technik
    _theme("b1t2_fernsehen", _M, "Fernsehen",
           ("Claudia Volke, 24 Jahre, Praktikantin", "Ich sehe gern fern, am liebsten Nachrichten und Dokumentationen. Auch Filme sehe ich gern, nur gibt es selten wirklich gute. Die vielen Shows, Quizsendungen und die Werbung interessieren mich nicht, aber die muss man ja nicht anschauen. Es gibt so viele Sender, dass jeder etwas Interessantes finden kann."),
           ("Ramona Weber, 26 Jahre, Rezeptionistin", "Früher habe ich sehr viel ferngesehen, oft nur aus Langeweile. Ich habe kaum noch gelesen, bin nicht mehr ins Kino oder Theater gegangen und wurde immer passiver und nervöser. Letzten Monat habe ich meinen Fernseher verkauft. Nachrichten höre ich jetzt im Radio, Filme sehe ich im Kino. Ohne Fernseher geht es mir besser.")),
    _theme("b1t2_serie_film", _M, "Serie oder Film?",
           ("Steffi Arnold, 29 Jahre, Redakteurin", "Ich bin richtig süchtig nach Serien! Am Wochenende streame ich manchmal stundenlang, eine Folge nach der anderen. Zwischendurch schreibe ich mit meinen Freundinnen, und wir diskutieren über die Geschichte oder über unsere Lieblingsschauspieler."),
           ("Heike Bittner, 36 Jahre, Hausfrau", "Serien interessieren mich überhaupt nicht. Mehrere Folgen hintereinander, das ist mir zu viel – so lange will ich nicht vor dem Bildschirm sitzen. Aber ich möchte auch nicht eine ganze Woche auf die nächste Folge warten. Ein Film mit einer abgeschlossenen Geschichte ist mir lieber.")),
    _theme("b1t2_buecher_hoeren", _M, "Bücher lesen oder hören?",
           ("Sabine Helbig, 26 Jahre, Rezeptionistin", "Ich lese gern. Das Lesen hilft mir, mich zu entspannen und Stress abzubauen. Ich verbringe viel Zeit mit Büchern."),
           ("Jens Schneider, 24 Jahre, Praktikant", "Hörbücher finde ich besser. Ich kann sie jederzeit und überall hören, zum Beispiel beim Kochen oder beim Sport. Lesen dauert mir einfach zu lange.")),
    _theme("b1t2_brief_email", _M, "Brief oder E-Mail?",
           ("Harald Haubner, 29 Jahre, Kaufmann", "Ich finde es schade, dass viele Menschen nicht mehr mit der Hand schreiben. Ich freue mich immer über einen handgeschriebenen Brief oder eine Karte, zum Beispiel zum Geburtstag. Das ist viel persönlicher als eine E-Mail oder eine Nachricht auf dem Handy."),
           ("Tina Klein, 35 Jahre, Pflegerin", "Briefe schreibe ich nie. Wozu auch? Es dauert viel zu lange, bis ein Brief ankommt. Eine E-Mail oder eine Nachricht ist sofort beim Empfänger, und da kann ich auch Emojis benutzen. Briefe finde ich altmodisch.")),
    _theme("b1t2_gefahren_internet", _M, "Gefahren im Internet",
           ("Matthias Schweiger, 31 Jahre, Bauingenieur", "Ich kaufe regelmäßig im Internet ein und erledige auch alle meine Bankgeschäfte online. Ich habe dabei keine Angst, dass etwas passiert. Falschgeld, Betrug und Diebstahl gab es früher auch schon."),
           ("Janina Groß, 21 Jahre, Verkäuferin", "Ich kaufe ganz selten im Internet. Ich gehe lieber in richtige Geschäfte und lasse mich dort beraten. Außerdem gehe ich immer persönlich zu meiner Bank. So ist es fast unmöglich, dass andere Personen an meine Daten kommen.")),
    _theme("b1t2_smartphone_schule", _M, "Das Smartphone in der Schule",
           ("Ann-Marie Hübner, 39 Jahre, Lehrerin", "Ich nutze das Smartphone oft. Es ist wirklich hilfreich, wenn man sofort eine Information im Internet findet. Meine Schüler dürfen es auch im Unterricht benutzen. Dann suchen sie zum Beispiel Filme, Bilder und Musik zu unserem Thema. Das macht ihnen Spaß."),
           ("Christin Bergner, 41 Jahre, Mechatronikerin", "Meine Kinder sind den ganzen Tag am Smartphone, und das nervt mich. In der Schule müssen sie nicht auch noch damit spielen. Außerdem kann man mit einem Smartphone sowieso nicht lernen: Sobald eine Nachricht kommt, konzentrieren sie sich nicht mehr auf den Unterricht.")),
    _theme("b1t2_handy_bahn", _M, "Das Handy in Bus und Bahn",
           ("Anna Beckmann, 20 Jahre, Studentin", "Auf meinem täglichen Weg mit Bus und Bahn ist mein Smartphone unverzichtbar. Ich schreibe Nachrichten, höre Musik und lerne mit Apps. So ist jede Fahrt nicht nur angenehmer, sondern auch sinnvoll genutzt."),
           ("Oliver Schneider, 75 Jahre, Rentner", "Früher bin ich sehr gern mit Bus und Bahn gefahren. Die ruhige Atmosphäre und die Gespräche mit anderen Fahrgästen waren etwas Besonderes. Heute höre ich überall laute Musik oder Telefonate, und die meisten Menschen starren nur auf ihr Handy. Das finde ich wirklich schade.")),
    _theme("b1t2_smartphone_kinder", _M, "Smartphones für kleine Kinder",
           ("Hanna Streblow, 46 Jahre, Trainerin", "Manche Kinder halten schon im Kinderwagen ein Smartphone in der Hand. Fachleute sagen aber, dass Kinder unter vier Jahren gar kein Handy benutzen sollen, und zwischen vier und sechs Jahren höchstens 20 bis 30 Minuten pro Tag. Das finde ich richtig."),
           ("Luigi Bellini, 39 Jahre, Musiker", "Das Smartphone gehört zu unserem Leben. Deshalb sollten Kinder so früh wie möglich lernen, damit umzugehen. Früher haben Kinder mit Holzspielzeug gespielt, heute spielen sie mit elektronischen Geräten. Was soll daran schlecht sein? Die Welt verändert sich eben.")),
    _theme("b1t2_handy_alltag", _M, "Das Handy im Alltag",
           ("Petra Schulz, 52 Jahre, Buchhändlerin", "Das Thema ist nicht neu, aber es nervt mich sehr. Überall sieht man Menschen, die nur auf ihr Handy schauen. Es kann doch nicht sein, dass ein kleines Gerät unser ganzes Leben bestimmt. Nicht einmal beim Autofahren können manche Leute die Finger davon lassen."),
           ("Lukas Meyer, 27 Jahre, Vertriebsmitarbeiter", "Mein Handy ist mein ständiger Begleiter. Ohne Geld und Schlüssel kann ich das Haus verlassen, aber nicht ohne mein Handy. Zum Telefonieren brauche ich es gar nicht so oft. Viel wichtiger sind mein Kalender und meine Apps.")),
    _theme("b1t2_immer_online", _M, "Immer online?",
           ("Lisa Hoffmann, 29 Jahre, Erzieherin", "Ich bin nur online, wenn ich etwas Bestimmtes erledigen muss, zum Beispiel E-Mails beantworten. Abends schalte ich mein Handy aus und treffe lieber Freunde oder gehe spazieren. So habe ich den Kopf frei."),
           ("Daniel Krüger, 31 Jahre, Programmierer", "Ich bin eigentlich immer online. Den ganzen Tag arbeite ich am Computer, und abends sitze ich wieder mit meinem Notebook auf dem Sofa, schaue Videos oder chatte mit Freunden. Manchmal merke ich, dass mir das nicht guttut: Ich schlafe schlecht und bin oft müde.")),
    _theme("b1t2_tiktok", _M, "TikTok",
           ("Mandy Heuser, 43 Jahre, Designerin", "Unsere Tochter postet regelmäßig Videos auf TikTok. Am Anfang habe ich mir Sorgen gemacht. Aber jetzt sehe ich, wie gut es ihr tut. Sie hat wirklich Talent als Schauspielerin und Sängerin, und das kann sie so mit anderen teilen. Ihre Videos haben viel Erfolg."),
           ("Kevin Brandt, 34 Jahre, Autohändler", "Manche Menschen verbringen Stunden mit TikTok-Videos. Das ist doch reine Zeitverschwendung. Warum sollen mir die Meinungen fremder Leute wichtig sein? Ich würde mir lieber ein schönes Hobby suchen. Es gibt so viele Möglichkeiten.")),
    # Essen, Einkaufen & Mode
    _theme("b1t2_mittagessen", _E, "Essen im Arbeitsalltag",
           ("Sabine Helbig, 26 Jahre, Rezeptionistin", "Weil ich so viel Arbeit habe, kann ich keine lange Mittagspause machen. Deshalb esse ich immer schnell etwas an einem kleinen Imbiss nebenan, je nach Jahreszeit einen frischen Salat oder nur Obst. Am Abend koche ich dann ein warmes Essen für meine Familie."),
           ("Jens Schneider, 24 Jahre, Auszubildender", "Wir Auszubildenden essen mittags immer zusammen in der Kantine. Dort gibt es eine große Auswahl an leckeren Gerichten, und ich esse gern mit netten Kollegen. Nach einem anstrengenden Arbeitstag muss ich dann nicht mehr selbst kochen, denn ich wohne allein.")),
    _theme("b1t2_selbst_kochen", _E, "Selbst kochen",
           ("Martina Jahn, 34 Jahre, Arzthelferin", "Kochen ist meine Leidenschaft! Ich probiere gern neue Rezepte aus und habe viele Kochbücher. Ich stehe stundenlang in der Küche und koche leckere Gerichte für meine Familie – und natürlich auch für mich!"),
           ("Julian Berger, 35 Jahre, Informatiker", "Ich koche selten. Ich lebe allein, da lohnt sich die Mühe nicht. Außerdem macht es mir nicht so viel Spaß, in der Küche zu stehen. Wenn ich mal richtig gut essen möchte, gehe ich in mein Lieblingsrestaurant.")),
    _theme("b1t2_bauernmarkt", _E, "Einkaufen auf dem Bauernmarkt",
           ("Eva Winter, 37 Jahre, Lehrerin", "Ich kaufe meistens samstags auf dem Bauernmarkt ein. Dort bekomme ich frisches Gemüse aus der Region, Brot und sogar Biofleisch. Im Supermarkt kommt alles aus der Fabrik und schmeckt nicht so gut. Außerdem unterstütze ich mit meinem Einkauf die kleinen Bauernhöfe."),
           ("Tobias Meier, 40 Jahre, Informatiker", "Ich gehe selten auf den Bauernmarkt. Ich habe nicht viel Zeit, deshalb kaufe ich lieber im Supermarkt ein. Dort finde ich alles an einem Ort, und es ist oft billiger. Natürlich ist Gemüse vom Bauernmarkt besser, aber der Supermarkt ist für mich einfach praktischer.")),
    _theme("b1t2_mode", _E, "Kleidung und Mode",
           ("Dino Backer, 25 Jahre, Kellner", "Ich bin ein sehr realistischer Mensch und ziehe nur an, was ich mir leisten kann und was bequem ist. Natürlich sehe ich gern Leute in modischer Kleidung, aber für so teure Sachen möchte ich nicht bezahlen. Ich gebe mein Geld lieber für etwas Nützliches aus."),
           ("Jana Schneider, 24 Jahre, Praktikantin", "Ich bin ein Fan von Mode. Zu Hause habe ich eine Menge Modezeitschriften. Kleidung, die ich vor einem Monat gekauft habe, ist für mich schon alt. Jeden Monat gebe ich einen Teil von meinem Gehalt für neue Kleidung aus. Aussehen ist heute sehr wichtig, im Leben und im Beruf.")),
    _theme("b1t2_kleidung_kaufen", _E, "Kleidung kaufen: Qualität oder schnell?",
           ("Monika Fuchs, 44 Jahre, Bankkauffrau", "Ich kaufe nicht so viel Kleidung, aber wenn ich etwas kaufe, achte ich immer auf die Qualität. Ich möchte die Sachen schließlich lange tragen und nicht nach kurzer Zeit wegwerfen."),
           ("Stefan Lang, 37 Jahre, Lagerarbeiter", "Ich habe nicht viel Zeit zum Shoppen. Hemden oder Hosen kaufe ich meistens schnell, wenn ich sowieso in der Stadt bin. Ich probiere sie nicht einmal an. Manchmal gefallen sie mir zu Hause nicht mehr, oder ich merke nach dem ersten Waschen, dass sie zu billig waren.")),
    _theme("b1t2_internet_bestellen", _E, "Kleidung im Internet bestellen",
           ("Heike Bittner, 36 Jahre, Hausfrau", "Am liebsten bestelle ich meine Kleidung im Internet. Die Auswahl ist viel größer als im Laden, und volle Geschäfte mag ich nicht. Ich suche zu Hause in Ruhe aus und probiere dann alles an. Was mir nicht gefällt, schicke ich einfach zurück."),
           ("Carlo Marchese, 33 Jahre, Malermeister", "Ich kaufe nicht oft Kleidung. Aber wenn ich etwas brauche, nehme ich mir Zeit und gehe in die Stadt. Im Internet bestelle ich nicht gern. Die Farben sind oft ganz anders als auf den Fotos, und der Stoff sieht auf den Bildern meistens besser aus.")),
    # Verkehr & Mobilität
    _theme("b1t2_arbeitsweg", _V, "Fahrrad, Bus oder Auto?",
           ("Carola Ahrenholz, 25 Jahre, Sekretärin", "Im Sommer fahre ich immer mit dem Fahrrad zur Arbeit. Dann komme ich morgens schon munter ins Büro, und abends kann ich mich beim Fahren wunderbar entspannen. Nur wenn es regnet, nehme ich den Bus. Im Winter fahre ich mit einer Kollegin im Auto und gebe ihr etwas Geld für das Benzin. So sparen wir beide und tun etwas für die Umwelt."),
           ("Bernd Kleinefeld, 45 Jahre, Elektrotechniker", "Ich brauche mein Auto jeden Tag: für den Weg zur Arbeit, am Wochenende für Ausflüge und unter der Woche für Kino oder Sport. Weil wir auf dem Land wohnen, muss ich auch ziemlich oft die Kinder irgendwohin bringen.")),
    _theme("b1t2_auto_ubahn", _V, "Auto oder U-Bahn?",
           ("Birgit Krah, 39 Jahre, Köchin", "Ich bin so froh, dass ich ein Auto habe. Das macht meinen Alltag leichter. Ich bin flexibel, kann meine Musik hören und komme schnell von A nach B. Auf dem Weg zur Arbeit muss ich auch keine lauten oder nervigen Menschen ertragen."),
           ("Amir Zaid, 29 Jahre, Sport- und Fitnesskaufmann", "Ich brauche kein Auto. Ich wohne in der Stadt und komme mit der U-Bahn schnell voran. Ich muss auch keinen Parkplatz suchen – Parken ist in den Städten richtig teuer geworden. So kann ich nach der Arbeit entspannt nach Hause fahren.")),
    _theme("b1t2_fuehrerschein", _V, "Einen Führerschein haben?",
           ("Yvonne Hector, 33 Jahre, Physiotherapeutin", "Ich bin so froh, dass ich einen Führerschein habe. Mit dem Auto zur Arbeit zu fahren, ist viel angenehmer: Ich muss keine lauten Menschen ertragen und habe meine Ruhe. Und wenn ich privat etwas unternehmen möchte, bin ich sehr flexibel."),
           ("Sebastian Hubrich, 26 Jahre, Student", "Ich brauche keinen Führerschein. Ich lebe in der Stadt und komme mit Straßenbahn und Bus sehr schnell voran. Manchmal nerven mich die anderen Fahrgäste, aber für unsere Umwelt sind öffentliche Verkehrsmittel auf jeden Fall die bessere Wahl.")),
    _theme("b1t2_auto_kaufen", _V, "Ein eigenes Auto kaufen?",
           ("Sabine Pfister, 38 Jahre, Industriekauffrau", "Ich möchte mir bald ein neues Auto kaufen. Ich habe schon lange dafür gespart und möchte mir jetzt diesen Traum erfüllen. Für mich ist ein Auto mehr als nur ein Fahrzeug. Es ist auch ein Stück Lebensstil."),
           ("Karl Wegmann, 40 Jahre, Verkäufer", "Zurzeit fährt meine Familie jeden Tag mit dem Motorrad. Ein Auto ist für uns zu teuer: Man muss jeden Monat viel Geld für Benzin, Versicherung und Reparaturen ausgeben. Wenn wir später mehr verdienen, denken wir noch einmal darüber nach.")),
)

# The first Teil 2 topics (before the cards): a discussion with points, no text cards.
DISCUSSION_TOPICS = (
    {
        "id": "wohnen_stadt_land",
        "area": _W,
        "title": "Wohnen in der Großstadt oder auf dem Land?",
        "subpoints": [
            "Persönliche Erfahrungen mit Stadt- oder Landleben schildern",
            "Situation in deinem Heimatland vergleichen",
            "Vor- und Nachteile (Miete, Verkehr, Ruhe, Kultur)",
            "Eigene Meinung begründen und die Partnerin nach ihrer Meinung fragen",
        ],
    },
    {
        "id": "verkehr_auto_bahn",
        "area": _V,
        "title": "Öffentliche Verkehrsmittel vs. eigenes Auto",
        "subpoints": [
            "Wie bist du täglich unterwegs (U-Bahn, Bus, Fahrrad, Auto)?",
            "Verkehrssituation im Heimatland im Vergleich zu Deutschland",
            "Vor- und Nachteile (Kosten, Umwelt, Pünktlichkeit, Flexibilität)",
            "Zukunft des Verkehrs & eigene Präferenz",
        ],
    },
    {
        "id": "online_shopping",
        "area": _E,
        "title": "Einkaufen im Internet oder im Geschäft vor Ort?",
        "subpoints": [
            "Was kaufst du am liebsten online und was im Laden?",
            "Erfahrungen mit Lieferzeiten, Qualität und Rücksendungen",
            "Vor- und Nachteile für Kunden und lokale Geschäfte",
            "Deine persönliche Empfehlung",
        ],
    },
    {
        "id": "medien_buecher_filme",
        "area": _M,
        "title": "Bücher lesen oder Filme und Serien streamen?",
        "subpoints": [
            "Welche Medien nutzt du in deiner Freizeit am liebsten?",
            "Unterschied zwischen Buch lesen und Verfilmung schauen",
            "Vorteile von Büchern für Sprache und Fantasie vs. Entspannung durch Filme",
            "Empfehlung eines guten Buches oder einer Serie",
        ],
    },
    {
        "id": "ernaehrung_fastfood",
        "area": _E,
        "title": "Gesunde Ernährung vs. Fast Food im Alltag",
        "subpoints": [
            "Kochst du selbst oder isst du oft unterwegs / in der Kantine?",
            "Bedeutung von traditionellem Essen in deiner Kultur",
            "Vor- und Nachteile von schnellem Essen bei wenig Zeit",
            "Tipps für gesunde Ernährung als Berufstätiger",
        ],
    },
)

# Every Teil 2 topic, grouped by area (the cards of an area first).
TEIL2_TOPICS = tuple(
    topic for area in AREAS for topic in (*CARD_THEMES, *DISCUSSION_TOPICS) if topic["area"] == area
)
