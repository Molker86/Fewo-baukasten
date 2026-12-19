"""Bergbilder für die Demo, mit Pillow gezeichnet.

Die Demo soll ohne fremde Fotos auskommen. Jede Szene ist ein gemaltes Allgäu-Motiv mit Himmel,
Bergketten in Luftperspektive, Wiesen, Fichten und je nach Motiv See, Schnee oder Abendrot.
Der Zufall ist fest, damit jedes Mal dieselben Bilder entstehen.
"""

import io
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

MOTIVE = {
    "sommer": {
        "himmel": ("#5B95CF", "#A9CBE8", "#E4EEF4"),
        "berge": ["#A7B9CB", "#8AA0B6", "#6F8A84", "#4F6E55"],
        "schnee": 0.0, "wiese": ("#7FAE4E", "#3E6A2B"), "baeume": "#24412A", "wolken": 5, "sonne": None,
    },
    "abendrot": {
        "himmel": ("#33406E", "#C9798A", "#F7C394"),
        "berge": ["#C08E9C", "#94687F", "#5E4762", "#33293F"],
        "schnee": 0.55, "schneefarbe": "#F7D6CF", "wiese": ("#4A4A3E", "#23231F"), "baeume": "#1B1D1F",
        "wolken": 3, "sonne": (0.72, 0.62, "#FFD6A0"),
    },
    "winter": {
        "himmel": ("#7EA8D3", "#BCD4EA", "#EEF3F8"),
        "berge": ["#C9D6E3", "#AFC2D6", "#8EA6BF", "#6D879F"],
        "schnee": 0.85, "schneefarbe": "#FBFDFF", "wiese": ("#F3F7FB", "#C9D7E6"), "baeume": "#20352C",
        "wolken": 2, "sonne": (0.25, 0.18, "#FFFFFF"),
    },
    "morgen": {
        "himmel": ("#8DB2D6", "#D6E2EC", "#F6EAD8"),
        "berge": ["#B5C3D3", "#97A9BD", "#74898F", "#4D6656"],
        "schnee": 0.35, "schneefarbe": "#FFFFFF", "wiese": ("#6C9B49", "#355E2A"), "baeume": "#223B2A",
        "wolken": 2, "sonne": (0.18, 0.55, "#FFF1D6"), "see": True,
    },
    "herbst": {
        "himmel": ("#5E8FC4", "#A8C6E2", "#EAE6DA"),
        "berge": ["#ADB9C6", "#8F9DA8", "#7C7A5C", "#5D5A35"],
        "schnee": 0.25, "schneefarbe": "#FFFFFF", "wiese": ("#A6A04A", "#5B5A24"), "baeume": "#3B3A1E",
        "wolken": 4, "sonne": None, "laub": True,
    },
}


def _farbe(hex_wert):
    hex_wert = hex_wert.lstrip("#")
    return tuple(int(hex_wert[i : i + 2], 16) for i in (0, 2, 4))


def _mischen(a, b, anteil):
    return tuple(round(x + (y - x) * anteil) for x, y in zip(a, b))


def _verlauf(breite, hoehe, oben, unten, kurve=1.0):
    maske = Image.linear_gradient("L").resize((breite, hoehe))
    if kurve != 1.0:
        maske = maske.point(lambda v: round(255 * (v / 255) ** kurve))
    return Image.composite(Image.new("RGB", (breite, hoehe), unten), Image.new("RGB", (breite, hoehe), oben), maske)


def _himmel(breite, hoehe, farben):
    oben, mitte, horizont = (_farbe(f) for f in farben)
    teil = _verlauf(breite, hoehe, oben, mitte, 0.8)
    unten = _verlauf(breite, hoehe, mitte, horizont, 1.4)
    maske = Image.linear_gradient("L").resize((breite, hoehe)).point(lambda v: min(255, round(v * 1.6)))
    return Image.composite(unten, teil, maske)


def _kamm(breite, zufall, rauheit, schritte=10):
    """Höhenlinie eines Bergkamms durch Mittelpunktverschiebung, Werte 0 bis 1."""
    punkte = [zufall.random(), zufall.random()]
    weite = 1.0
    for _ in range(schritte):
        neu = []
        for a, b in zip(punkte, punkte[1:]):
            neu += [a, (a + b) / 2 + zufall.uniform(-weite, weite)]
        neu.append(punkte[-1])
        punkte = neu
        weite *= rauheit
    tief, hoch = min(punkte), max(punkte)
    return [(p - tief) / (hoch - tief or 1) for p in punkte], len(punkte)


def _kette(breite, hoehe, zufall, basis, spitze, rauheit):
    werte, anzahl = _kamm(breite, zufall, rauheit)
    linie = []
    for i, w in enumerate(werte):
        x = i * (breite - 1) / (anzahl - 1)
        linie.append((x, basis - w * (basis - spitze)))
    return linie


def _flaeche(breite, hoehe, linie):
    maske = Image.new("L", (breite, hoehe), 0)
    ImageDraw.Draw(maske).polygon(linie + [(breite, hoehe), (0, hoehe)], fill=255)
    return maske


def _schnee_maske(breite, hoehe, linie, grenze, zufall):
    maske = Image.new("L", (breite, hoehe), 0)
    unterkante = []
    wackeln = 0.0
    for x, y in linie:
        wackeln = max(-1, min(1, wackeln + zufall.uniform(-0.35, 0.35)))
        unterkante.append((x, max(y, grenze + wackeln * hoehe * 0.03)))
    ImageDraw.Draw(maske).polygon(linie + unterkante[::-1], fill=255)
    return maske.filter(ImageFilter.GaussianBlur(1.2))


def _wolken(bild, zufall, anzahl, farbe=(255, 255, 255)):
    breite, hoehe = bild.size
    maske = Image.new("L", bild.size, 0)
    zeichner = ImageDraw.Draw(maske)
    for _ in range(anzahl):
        mx, my = zufall.uniform(0, breite), zufall.uniform(hoehe * 0.06, hoehe * 0.32)
        groesse = zufall.uniform(0.05, 0.11) * breite
        for _ in range(9):
            dx, dy = zufall.uniform(-1.4, 1.4) * groesse, zufall.uniform(-0.25, 0.2) * groesse
            r = groesse * zufall.uniform(0.35, 0.7)
            zeichner.ellipse((mx + dx - r * 1.6, my + dy - r * 0.6, mx + dx + r * 1.6, my + dy + r * 0.6), fill=zufall.randint(120, 200))
    maske = maske.filter(ImageFilter.GaussianBlur(breite / 110))
    return Image.composite(Image.new("RGB", bild.size, farbe), bild, maske)


def _sonne(bild, x, y, farbe):
    breite, hoehe = bild.size
    glanz = Image.radial_gradient("L").resize((round(breite * 0.9), round(breite * 0.9)))
    glanz = ImageChops.invert(glanz).point(lambda v: round(255 * (v / 255) ** 2.6 * 0.85))
    maske = Image.new("L", bild.size, 0)
    maske.paste(glanz, (round(breite * x - glanz.width / 2), round(hoehe * y - glanz.height / 2)))
    return Image.composite(Image.new("RGB", bild.size, _farbe(farbe)), bild, maske)


def _fichte(zeichner, x, boden, hoehe, farbe, schnee=None):
    breite = hoehe * 0.32
    stufen = 5
    for i in range(stufen):
        oben = boden - hoehe + i * hoehe / (stufen + 1)
        unten = oben + hoehe / 2.6
        halb = breite * (0.35 + 0.65 * (i + 1) / stufen) / 2
        zeichner.polygon([(x, oben), (x + halb, unten), (x - halb, unten)], fill=farbe)
        if schnee:
            zeichner.polygon([(x, oben + 2), (x + halb * 0.55, oben + (unten - oben) * 0.5), (x - halb * 0.55, oben + (unten - oben) * 0.5)], fill=schnee)
    zeichner.rectangle((x - breite * 0.04, boden - hoehe / 7, x + breite * 0.04, boden), fill=farbe)


def _haus(zeichner, x, boden, groesse, wand, dach, fenster):
    b, h = groesse, groesse * 0.62
    zeichner.rectangle((x, boden - h, x + b, boden), fill=wand)
    zeichner.polygon([(x - b * 0.12, boden - h), (x + b / 2, boden - h - b * 0.34), (x + b * 1.12, boden - h)], fill=dach)
    zeichner.rectangle((x - b * 0.02, boden - h * 0.56, x + b * 1.02, boden - h * 0.5), fill=dach)
    for i in range(3):
        fx = x + b * (0.14 + i * 0.29)
        zeichner.rectangle((fx, boden - h * 0.4, fx + b * 0.14, boden - h * 0.16), fill=fenster)
        zeichner.rectangle((fx, boden - h * 0.9, fx + b * 0.14, boden - h * 0.68), fill=fenster)


def szene(motiv, breite, hoehe, saat=1):
    m = MOTIVE[motiv]
    zufall = random.Random(f"{motiv}-{saat}")
    bild = _himmel(breite, hoehe, m["himmel"])
    if m.get("sonne"):
        bild = _sonne(bild, *m["sonne"])
    bild = _wolken(bild, zufall, m["wolken"])
    dunst = _farbe(m["himmel"][2])

    see_linie = hoehe * 0.74 if m.get("see") else None
    ebenen = [(0.50, 0.16, 0.56), (0.58, 0.26, 0.52), (0.70, 0.42, 0.48), (0.80, 0.58, 0.45)]
    for nr, ((basis, spitze, rauheit), farbe) in enumerate(zip(ebenen, m["berge"])):
        linie = _kette(breite, hoehe, zufall, hoehe * basis, hoehe * spitze, rauheit)
        maske = _flaeche(breite, hoehe, linie)
        grund = _farbe(farbe)
        schicht = _verlauf(breite, hoehe, _mischen(grund, (255, 255, 255), 0.12), _mischen(grund, dunst, 0.35 - nr * 0.08), 1.0)
        bild = Image.composite(schicht, bild, maske)
        if m["schnee"] and nr < 3:
            grenze = hoehe * (spitze + (basis - spitze) * m["schnee"] * (1 - nr * 0.22))
            schnee = _mischen(_farbe(m.get("schneefarbe", "#FFFFFF")), dunst, 0.15 * (2 - nr))
            bild = Image.composite(Image.new("RGB", bild.size, schnee), bild, _schnee_maske(breite, hoehe, linie, grenze, zufall))
        if nr < 2:
            bild = bild.filter(ImageFilter.GaussianBlur(0.6))

    if see_linie:
        oben = bild.crop((0, round(see_linie - hoehe * 0.26), breite, round(see_linie)))
        spiegel = oben.transpose(Image.Transpose.FLIP_TOP_BOTTOM).filter(ImageFilter.GaussianBlur(2))
        wasser = Image.blend(spiegel, Image.new("RGB", spiegel.size, _farbe("#5B8BA5")), 0.35)
        bild.paste(wasser, (0, round(see_linie)))
        zeichner = ImageDraw.Draw(bild)
        for _ in range(160):
            y = zufall.uniform(see_linie + 4, see_linie + hoehe * 0.26)
            x = zufall.uniform(0, breite)
            laenge = zufall.uniform(0.02, 0.08) * breite
            zeichner.line((x, y, x + laenge, y), fill=_mischen(dunst, (255, 255, 255), 0.4), width=max(1, round(hoehe / 900)))

    # Vordergrund: Wiese mit Hügel, Fichten und einem Haus
    vorne = _kette(breite, hoehe, zufall, hoehe * (0.93 if see_linie else 0.86), hoehe * (0.8 if see_linie else 0.7), 0.42)
    w_oben, w_unten = (_farbe(f) for f in m["wiese"])
    wiese = _verlauf(breite, hoehe, w_oben, w_unten, 1.2)
    bild = Image.composite(wiese, bild, _flaeche(breite, hoehe, vorne))
    zeichner = ImageDraw.Draw(bild)
    baum = _farbe(m["baeume"])
    schnee = (245, 249, 252) if motiv == "winter" else None
    haus_x = breite * zufall.uniform(0.56, 0.68)
    for i, (x, y) in enumerate(vorne[:: max(1, len(vorne) // 70)]):
        if abs(x - haus_x - breite * 0.03) < breite * 0.08 or zufall.random() < 0.45:
            continue
        hoehe_baum = hoehe * zufall.uniform(0.06, 0.12)
        farbe = baum
        if m.get("laub") and zufall.random() < 0.35:
            farbe = _farbe(zufall.choice(["#B5651D", "#C98B2B", "#8E3B1F"]))
        _fichte(zeichner, x + zufall.uniform(-8, 8), y + hoehe * 0.02, hoehe_baum, farbe, schnee)
    boden = min(y for x, y in vorne if abs(x - haus_x) < breite * 0.05) + hoehe * 0.035
    _haus(
        zeichner, haus_x, boden, breite * 0.05,
        wand=(246, 240, 228) if motiv != "abendrot" else (120, 92, 92),
        dach=(92, 58, 42) if motiv != "winter" else (236, 242, 248),
        fenster=(255, 214, 140) if motiv in ("abendrot", "winter") else (70, 74, 82),
    )

    # Ein Hauch Korn, damit das Bild nicht nach Grafik aussieht
    korn = Image.effect_noise((breite, hoehe), 22).convert("RGB")
    return Image.blend(bild, korn, 0.035)


def fenster_szene(breite, hoehe, saat=1):
    """Blick aus der Stube: Holzwand, Fenster mit Bergblick und Geranien auf dem Sims."""
    zufall = random.Random(f"fenster-{saat}")
    draussen = szene("sommer", breite, hoehe, saat)
    holz = Image.new("RGB", (breite, hoehe), (150, 104, 64))
    zeichner = ImageDraw.Draw(holz)
    brett = breite / 14
    for i in range(15):
        ton = zufall.randint(-14, 14)
        zeichner.rectangle((i * brett, 0, (i + 1) * brett, hoehe), fill=(150 + ton, 104 + ton, 64 + ton // 2))
        zeichner.line((i * brett, 0, i * brett, hoehe), fill=(98, 64, 38), width=max(2, round(breite / 700)))
        for _ in range(6):
            y = zufall.uniform(0, hoehe)
            zeichner.arc((i * brett + brett * 0.2, y, i * brett + brett * 0.8, y + brett * 1.4), 200, 340, fill=(128 + ton, 86 + ton, 52), width=2)
    holz = Image.blend(holz, _verlauf(breite, hoehe, (90, 60, 36), (40, 26, 16), 1.0), 0.35)
    fl, fo, fr, fu = breite * 0.2, hoehe * 0.12, breite * 0.8, hoehe * 0.72
    maske = Image.new("L", (breite, hoehe), 255)
    ImageDraw.Draw(maske).rectangle((fl, fo, fr, fu), fill=0)
    bild = Image.composite(holz, draussen, maske)
    zeichner = ImageDraw.Draw(bild)
    rahmen = (238, 232, 220)
    staerke = breite * 0.012
    zeichner.rectangle((fl - staerke, fo - staerke, fr + staerke, fu + staerke), outline=rahmen, width=round(staerke * 1.4))
    zeichner.rectangle(((fl + fr) / 2 - staerke / 2, fo, (fl + fr) / 2 + staerke / 2, fu), fill=rahmen)
    zeichner.rectangle((fl, (fo + fu) * 0.42 - staerke / 2, fr, (fo + fu) * 0.42 + staerke / 2), fill=rahmen)
    sims = fu + staerke
    zeichner.rectangle((fl - breite * 0.05, sims, fr + breite * 0.05, sims + hoehe * 0.035), fill=(120, 80, 48))
    for i in range(4):
        x = fl + (fr - fl) * (0.12 + i * 0.25)
        topf = breite * 0.045
        zeichner.polygon([(x - topf, sims - hoehe * 0.07), (x + topf, sims - hoehe * 0.07), (x + topf * 0.75, sims), (x - topf * 0.75, sims)], fill=(176, 92, 58))
        for _ in range(26):
            bx, by = x + zufall.uniform(-1.6, 1.6) * topf, sims - hoehe * 0.07 - zufall.uniform(0, hoehe * 0.09)
            r = breite * zufall.uniform(0.006, 0.012)
            gruen = zufall.random() < 0.45
            zeichner.ellipse((bx - r, by - r, bx + r, by + r), fill=(52, 104, 46) if gruen else (214, 38, 58))
    tisch = _verlauf(breite, round(hoehe * 0.18), (112, 74, 44), (70, 46, 28), 1.0)
    bild.paste(tisch, (0, hoehe - tisch.height))
    korn = Image.effect_noise((breite, hoehe), 22).convert("RGB")
    return Image.blend(bild, korn, 0.03)


def als_jpeg(bild, qualitaet=90):
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=qualitaet, optimize=True, progressive=True)
    return puffer.getvalue()
