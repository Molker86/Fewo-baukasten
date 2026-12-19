"""Formatierung für Preise und Zeiträume, unabhängig von der Sprache des Servers."""

from decimal import ROUND_HALF_UP, Decimal

MONATE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
WOCHENTAGE_ADVERB = ["montags", "dienstags", "mittwochs", "donnerstags", "freitags", "samstags", "sonntags"]
CENT = Decimal("0.01")


def runden(betrag):
    return Decimal(betrag).quantize(CENT, rounding=ROUND_HALF_UP)


def euro(betrag):
    """1234.5 -> '1.234,50 €', 95 -> '95 €'. Mit geschütztem Leerzeichen vor dem Eurozeichen."""
    if betrag is None or betrag == "":
        return ""
    wert = runden(betrag)
    if wert == wert.to_integral_value():
        text = f"{int(wert):,}".replace(",", ".")
    else:
        text = f"{wert:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    return f"{text}\u00a0€"


def datum_kurz(tag):
    return f"{tag.day}. {MONATE[tag.month - 1]}"


def datum_lang(tag):
    return f"{WOCHENTAGE[tag.weekday()]}, {tag.day}. {MONATE[tag.month - 1]} {tag.year}"


def zeitraum(anreise, abreise):
    """'12. bis 19. Juli 2027', '28. Juni bis 5. Juli 2027', '28. Dezember 2026 bis 4. Januar 2027'."""
    if anreise.year != abreise.year:
        return f"{datum_kurz(anreise)} {anreise.year} bis {datum_kurz(abreise)} {abreise.year}"
    if anreise.month != abreise.month:
        return f"{datum_kurz(anreise)} bis {datum_kurz(abreise)} {abreise.year}"
    return f"{anreise.day}. bis {abreise.day}. {MONATE[abreise.month - 1]} {abreise.year}"


def gaeste_text(erwachsene, kinder=0, haustier=False):
    teile = ["1 Erwachsener" if erwachsene == 1 else f"{erwachsene} Erwachsene"]
    if kinder:
        teile.append("1 Kind" if kinder == 1 else f"{kinder} Kinder")
    if haustier:
        teile.append("mit Hund")
    return ", ".join(teile)
