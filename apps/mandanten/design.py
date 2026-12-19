"""Design-Katalog: 10 Grundaufbauten, 5 Stimmungen, 3 Bilder-Stile, 5 Abschnittsfolgen, 50 Layouts.

Ein Layout ist eine feste Kombination dieser vier Schlüssel. Neue Layouts brauchen keinen neuen Code,
nur einen Eintrag hier. Jeder Grundaufbau kommt in jeder Stimmung genau einmal vor.
"""

import re

STIMMUNGEN = {
    "alpengluehen": {
        "name": "Alpenglühen",
        "kurz": "warm, abendlich, romantisch",
        "farben": ["#1E2740", "#B83A4E", "#F2C6C2", "#FBF7F6", "#7C6F7B"],
        "schriften": ["young-serif-latin-400-normal.woff2", "hanken-grotesk-latin-wght-normal.woff2"],
        "schrift_titel": "Young Serif",
        "schrift_text": "Hanken Grotesk",
    },
    "bergsee": {
        "name": "Bergsee",
        "kurz": "klar, frisch, modern",
        "farben": ["#0F3640", "#1F7A86", "#CFDDDA", "#F2F7F6", "#D4A73A"],
        "schriften": ["instrument-sans-latin-wght-normal.woff2"],
        "schrift_titel": "Instrument Sans",
        "schrift_text": "Instrument Sans",
    },
    "almwiese": {
        "name": "Almwiese",
        "kurz": "freundlich, für Familien",
        "farben": ["#1F3A27", "#4E7A2E", "#DCE8CF", "#F3F6EE", "#2F4FA2"],
        "schriften": ["bricolage-grotesque-latin-wght-normal.woff2", "figtree-latin-wght-normal.woff2"],
        "schrift_titel": "Bricolage Grotesque",
        "schrift_text": "Figtree",
    },
    "neuschnee": {
        "name": "Neuschnee",
        "kurz": "hell, reduziert, sportlich",
        "farben": ["#1A1D22", "#C8102E", "#E3EDF3", "#FFFFFF", "#6B7785"],
        "schriften": ["schibsted-grotesk-latin-wght-normal.woff2"],
        "schrift_titel": "Schibsted Grotesk",
        "schrift_text": "Schibsted Grotesk",
    },
    "stube": {
        "name": "Stube",
        "kurz": "urig, warm, traditionell",
        "farben": ["#2A221D", "#2F6B57", "#EADBC8", "#F6F1E9", "#A8744A"],
        "schriften": ["zilla-slab-latin-600-normal.woff2", "literata-latin-wght-normal.woff2"],
        "schrift_titel": "Zilla Slab",
        "schrift_text": "Literata",
    },
}

AUFBAUTEN = {
    "gipfelblick": {"name": "Gipfelblick", "kurz": "Foto füllt den Schirm"},
    "panorama": {"name": "Panorama", "kurz": "Breiter Bildstreifen"},
    "zweiklang": {"name": "Zweiklang", "kurz": "Halb Text, halb Foto"},
    "postkarte": {"name": "Postkarte", "kurz": "Foto mit hellem Rand"},
    "buchungskarte": {"name": "Buchungskarte", "kurz": "Buchen direkt auf dem Foto"},
    "mosaik": {"name": "Mosaik", "kurz": "Drei Bilder auf einen Blick"},
    "grossschrift": {"name": "Großschrift", "kurz": "Der Name als Blickfang"},
    "stubenfenster": {"name": "Stubenfenster", "kurz": "Foto im Rundbogen"},
    "gipfelkette": {"name": "Gipfelkette", "kurz": "Bergkämme als Ebenen"},
    "almbrief": {"name": "Almbrief", "kurz": "Die Geschichte zuerst"},
}

BILDER_STILE = {
    "raster": {"name": "Raster", "kurz": "Gleich große Bilder"},
    "streifen": {"name": "Streifen", "kurz": "Zum Wischen, auf dem Handy ideal"},
    "mosaik": {"name": "Mosaik", "kurz": "Ein großes Bild, viele kleine"},
}

FOLGEN = {
    "bild-zuerst": {
        "name": "Bild zuerst",
        "abschnitte": ["willkommen", "bilder", "highlights", "kalender", "lage", "gastgeber", "fragen"],
    },
    "schnell-buchen": {
        "name": "Schnell buchen",
        "abschnitte": ["kalender", "highlights", "bilder", "willkommen", "lage", "fragen", "gastgeber"],
    },
    "geschichte": {
        "name": "Geschichte",
        "abschnitte": ["willkommen", "gastgeber", "bilder", "highlights", "lage", "kalender", "fragen"],
    },
    "familie": {
        "name": "Familie",
        "abschnitte": ["highlights", "bilder", "kalender", "lage", "fragen", "gastgeber", "willkommen"],
    },
    "aussicht": {
        "name": "Aussicht",
        "abschnitte": ["bilder", "willkommen", "lage", "highlights", "kalender", "gastgeber", "fragen"],
    },
}

_NAMEN = [
    "Nebelhorn", "Hochvogel", "Säuling", "Grünten", "Aggenstein",
    "Hochgrat", "Nagelfluhkette", "Fellhorn", "Söllereck", "Breitenberg",
    "Alpsee", "Forggensee", "Hopfensee", "Weißensee", "Bannwaldsee",
    "Ostrachtal", "Oytal", "Trettachtal", "Stillachtal", "Gunzesrieder Tal",
    "Edelsberg", "Iseler", "Imberger Horn", "Rubihorn", "Riedberger Horn",
    "Breitachklamm", "Starzlachklamm", "Eistobel", "Sturmannshöhle", "Buchenegger Wasserfälle",
    "Hoher Ifen", "Höfats", "Trettachspitze", "Mädelegabel", "Schneck",
    "Enzian", "Edelweiß", "Arnika", "Silberdistel", "Almrausch",
    "Daumen", "Entschenkopf", "Ponten", "Besler", "Stuiben",
    "Viehscheid", "Funkenfeuer", "Bergheu", "Hüttenabend", "Kässpatzen",
]


def _layouts_bauen():
    aufbauten = list(AUFBAUTEN)
    stimmungen = list(STIMMUNGEN)
    bilder = list(BILDER_STILE)
    folgen = list(FOLGEN)
    ergebnis = []
    for nr, name in enumerate(_NAMEN, start=1):
        a, s = divmod(nr - 1, 5)
        ergebnis.append(
            {
                "nr": nr,
                "name": name,
                "aufbau": aufbauten[a],
                "stimmung": stimmungen[s],
                "bilder_stil": bilder[(2 * a + s) % 3],
                "folge": folgen[(a + s) % 5],
            }
        )
    return ergebnis


LAYOUTS = _layouts_bauen()
_NACH_NR = {layout["nr"]: layout for layout in LAYOUTS}
_NACH_PAAR = {(layout["aufbau"], layout["stimmung"]): layout for layout in LAYOUTS}


def auswahl(katalog):
    return [(schluessel, eintrag["name"]) for schluessel, eintrag in katalog.items()]


def layout(nr):
    return _NACH_NR.get(nr)


def layout_fuer(aufbau, stimmung):
    return _NACH_PAAR.get((aufbau, stimmung))


def abschnitte(folge, aufbau=None):
    """Reihenfolge der Abschnitte. Im Almbrief steht die Begrüßung schon im Kopf der Seite."""
    liste = list(FOLGEN.get(folge, FOLGEN["bild-zuerst"])["abschnitte"])
    if aufbau == "almbrief" and "willkommen" in liste:
        liste.remove("willkommen")
    return liste


# Stil-Finder: Der Vermieter beschreibt in eigenen Worten, wie die Seite wirken soll.
_WOERTER_STIMMUNG = {
    "alpengluehen": ["romant", "paar", "zweisam", "abend", "sonnenunter", "hochzeit", "verliebt", "wellness"],
    "bergsee": ["modern", "klar", "see", "wasser", "frisch", "schlicht", "minimal", "design", "neu", "hell"],
    "almwiese": ["famil", "kind", "bauernhof", "wiese", "natur", "tier", "spielplatz", "fröhlich", "bunt", "grün"],
    "neuschnee": ["ski", "sport", "winter", "schnee", "wander", "bike", "rad", "aktiv", "berg", "kletter"],
    "stube": ["gemütlich", "holz", "tradition", "urig", "rustik", "hütte", "kachel", "heimelig", "chalet", "alt"],
}
_WOERTER_AUFBAU = {
    "gipfelblick": ["aussicht", "blick", "foto", "bild"],
    "panorama": ["panorama", "weit", "breit"],
    "zweiklang": ["ruhig", "schlicht", "elegant", "seriös"],
    "postkarte": ["nostalg", "retro", "postkarte", "klassisch", "erinnerung"],
    "buchungskarte": ["schnell", "buchen", "einfach", "direkt"],
    "mosaik": ["viele bilder", "fotos", "zimmer", "abwechslung"],
    "grossschrift": ["name", "marke", "mutig", "auffällig", "groß"],
    "stubenfenster": ["fenster", "liebevoll", "verspielt", "romantisch"],
    "gipfelkette": ["gipfel", "alpen", "kette", "hochgebirge"],
    "almbrief": ["geschichte", "persönlich", "erzähl", "seit generation", "familienbetrieb"],
}
_STANDARD_VORSCHLAEGE = [22, 1, 50]


def stil_finden(text, anzahl=3):
    """Schlägt passende Layouts zu einer freien Beschreibung vor."""
    klein = (text or "").lower()

    def treffer(woerter):
        return sum(1 for wort in woerter if re.search(re.escape(wort), klein))

    punkte_s = {s: treffer(w) for s, w in _WOERTER_STIMMUNG.items()}
    punkte_a = {a: treffer(w) for a, w in _WOERTER_AUFBAU.items()}
    if not any(punkte_s.values()) and not any(punkte_a.values()):
        return [layout(nr) for nr in _STANDARD_VORSCHLAEGE[:anzahl]]
    bewertet = sorted(
        LAYOUTS, key=lambda lay: (-(2 * punkte_s[lay["stimmung"]] + punkte_a[lay["aufbau"]]), lay["nr"])
    )
    return bewertet[:anzahl]
