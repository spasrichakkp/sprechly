"""Place names of Germany, Austria and Switzerland, for the Modelltest's anti-copy checks.

A Lesen 1 headline that names the place of its text can be matched by spotting the word
(seen: München, Berlin, Stuttgart, Freiburg). The list holds the three countries, the
German and Austrian Länder, the Swiss Kantone and the cities of about 50,000 inhabitants
or more. A name that is also an everyday word is left out (Essen, Halle, Hof, Zug, Jura),
since a headline about food or a hall is not a giveaway.

``PLACE_FORMS`` maps every form, the name and the "-er" form of its people and adjective
(Berliner, Münchner, Zürcher), to the place's name. It is built once at import.
"""

from collections.abc import Mapping

from app.core.immutable import freeze

COUNTRIES = ("Deutschland", "Österreich", "Schweiz")

LAENDER = (
    "Baden-Württemberg", "Bayern", "Brandenburg", "Bremen", "Hamburg", "Hessen", "Mecklenburg-Vorpommern",
    "Niedersachsen", "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen", "Sachsen-Anhalt",
    "Schleswig-Holstein", "Thüringen",
    "Burgenland", "Kärnten", "Niederösterreich", "Oberösterreich", "Salzburg", "Steiermark", "Tirol",
    "Vorarlberg", "Wien",
)

KANTONE = (
    "Aargau", "Appenzell", "Basel-Landschaft", "Basel-Stadt", "Bern", "Freiburg", "Genf", "Glarus",
    "Graubünden", "Luzern", "Neuenburg", "Nidwalden", "Obwalden", "Schaffhausen", "Schwyz", "Solothurn",
    "St. Gallen", "Sankt Gallen", "Tessin", "Thurgau", "Uri", "Waadt", "Wallis", "Zürich",
)

CITIES = (
    # Germany
    "Aachen", "Aalen", "Ahlen", "Arnsberg", "Aschaffenburg", "Augsburg", "Bad Homburg", "Bad Kreuznach",
    "Bad Salzuflen", "Baden-Baden", "Bamberg", "Bayreuth", "Bergheim", "Bergisch Gladbach", "Berlin",
    "Bielefeld", "Bocholt", "Bochum", "Bonn", "Bottrop", "Brandenburg an der Havel", "Braunschweig",
    "Bremerhaven", "Castrop-Rauxel", "Celle", "Chemnitz", "Cottbus", "Cuxhaven", "Darmstadt", "Delmenhorst",
    "Dessau", "Detmold", "Dinslaken", "Dormagen", "Dorsten", "Dortmund", "Dresden", "Duisburg", "Düren",
    "Düsseldorf", "Elmshorn", "Emden", "Erftstadt", "Erfurt", "Erlangen", "Eschweiler", "Esslingen",
    "Euskirchen", "Flensburg", "Frankfurt", "Frechen", "Freiburg", "Friedrichshafen", "Fulda", "Fürth",
    "Garbsen", "Gelsenkirchen", "Gera", "Gießen", "Gladbeck", "Göppingen", "Görlitz", "Goslar", "Göttingen",
    "Greifswald", "Grevenbroich", "Gummersbach", "Gütersloh", "Hagen", "Hameln", "Hamm", "Hanau", "Hannover",
    "Hattingen", "Heidelberg", "Heidenheim", "Heilbronn", "Herford", "Herne", "Herten", "Hilden", "Hildesheim",
    "Hürth", "Ingolstadt", "Iserlohn", "Jena", "Kaiserslautern", "Karlsruhe", "Kassel", "Kempten", "Kerpen",
    "Kiel", "Kleve", "Koblenz", "Köln", "Konstanz", "Krefeld", "Landshut", "Langenfeld", "Langenhagen",
    "Leipzig", "Leverkusen", "Lingen", "Lippstadt", "Lörrach", "Lübeck", "Ludwigsburg", "Ludwigshafen",
    "Lüdenscheid", "Lüneburg", "Lünen", "Magdeburg", "Mainz", "Mannheim", "Marburg", "Marl", "Meerbusch",
    "Menden", "Minden", "Moers", "Mönchengladbach", "Mülheim", "München", "Münster", "Neubrandenburg",
    "Neumünster", "Neuss", "Neu-Ulm", "Neuwied", "Norderstedt", "Nordhorn", "Nürnberg", "Oberhausen",
    "Offenbach", "Offenburg", "Oldenburg", "Osnabrück", "Paderborn", "Passau", "Peine", "Pforzheim", "Plauen",
    "Potsdam", "Pulheim", "Ratingen", "Ravensburg", "Recklinghausen", "Regensburg", "Remscheid", "Reutlingen",
    "Rheine", "Rosenheim", "Rostock", "Rüsselsheim", "Saarbrücken", "Salzgitter", "Sankt Augustin",
    "Schwäbisch Gmünd", "Schweinfurt", "Schwerin", "Siegen", "Sindelfingen", "Solingen", "Speyer", "Stolberg",
    "Stralsund", "Stuttgart", "Trier", "Troisdorf", "Tübingen", "Ulm", "Unna", "Velbert", "Viersen",
    "Villingen-Schwenningen", "Waiblingen", "Weimar", "Wesel", "Wetzlar", "Wiesbaden", "Wilhelmshaven",
    "Willich", "Witten", "Wolfenbüttel", "Wolfsburg", "Worms", "Wuppertal", "Würzburg", "Zwickau",
    # Austria
    "Graz", "Innsbruck", "Klagenfurt", "Linz", "Sankt Pölten", "St. Pölten", "Villach", "Wels",
    # Switzerland
    "Basel", "Biel", "Lausanne", "Lugano", "St. Gallen", "Winterthur",
)

# People and adjectives that do not follow the rules in _forms.
_IRREGULAR: Mapping[str, tuple[str, ...]] = {
    "München": ("Münchner", "Münchener"),
    "Dresden": ("Dresdner",),
    "Bremen": ("Bremer",),
    "Zürich": ("Zürcher",),
    "Basel": ("Basler",),
    "Hannover": ("Hannoveraner", "Hannoversche", "Hannoverschen"),
    "Bayern": ("Bayerische", "Bayerischen"),
    "Kärnten": ("Kärntner",),
    "Steiermark": ("Steirer", "Steirische", "Steirischen"),
    "Tessin": ("Tessiner",),
    "Graubünden": ("Bündner",),
    "Schweiz": ("Schweizer",),
    "Österreich": ("Österreicher",),
}
_EVERYDAY_WORDS = frozenset({"Hammer"})  # Hamm + er


def _forms(place: str) -> set[str]:
    """The name, its irregular forms and the regular "-er" form (Berliner, Celler, Göttinger)."""
    forms = {place, *_IRREGULAR.get(place, ())}
    if place not in COUNTRIES and " " not in place:
        forms.add(f"{place}r" if place.endswith("e") else f"{place}er")
        if place.endswith("ngen"):  # Göttingen → Göttinger, Tübingen → Tübinger
            forms.add(f"{place[:-2]}er")
    return forms - _EVERYDAY_WORDS


def _build() -> dict[str, str]:
    forms: dict[str, str] = {}
    for place in (*COUNTRIES, *LAENDER, *KANTONE, *CITIES):
        for form in _forms(place):
            forms.setdefault(form, place)
    return forms


PLACE_FORMS: Mapping[str, str] = freeze(_build())
