"""Welche Nächte sind belegt? Belegt machen nur bestätigte Buchungen und Sperren.

Offene Anfragen blockieren nichts. Beim Annehmen prüft die App, ob sich etwas überschneidet.
Eine Nacht gehört zu ihrem Anreisetag: Wer am 12. abreist, macht den 12. frei für die nächste Anreise.
"""

from datetime import timedelta

from apps.preise.format import zeitraum

from .models import Buchung


def _naechte(von, bis):
    tag = von
    while tag < bis:
        yield tag
        tag += timedelta(days=1)


def belegte_naechte(wohnung, von, bis, ausser_buchung=None):
    belegt = set()
    buchungen = wohnung.buchungen.filter(status=Buchung.Status.BESTAETIGT, anreise__lt=bis, abreise__gt=von)
    if ausser_buchung:
        buchungen = buchungen.exclude(pk=ausser_buchung)
    for b in buchungen.only("anreise", "abreise"):
        belegt.update(_naechte(max(von, b.anreise), min(bis, b.abreise)))
    for s in wohnung.sperren.filter(von__lt=bis, bis__gt=von).only("von", "bis"):
        belegt.update(_naechte(max(von, s.von), min(bis, s.bis)))
    return belegt


def ist_frei(wohnung, anreise, abreise, ausser_buchung=None):
    return not belegte_naechte(wohnung, anreise, abreise, ausser_buchung)


def ueberschneidungen(wohnung, anreise, abreise, ausser_buchung=None):
    """Lesbare Liste der Belegungen im Zeitraum, für den Vermieter."""
    treffer = []
    buchungen = wohnung.buchungen.filter(status=Buchung.Status.BESTAETIGT, anreise__lt=abreise, abreise__gt=anreise)
    if ausser_buchung:
        buchungen = buchungen.exclude(pk=ausser_buchung)
    for b in buchungen:
        treffer.append(f"Buchung von {b.name} ({zeitraum(b.anreise, b.abreise)})")
    for s in wohnung.sperren.filter(von__lt=abreise, bis__gt=anreise).select_related("fremdkalender"):
        if s.fremdkalender:
            treffer.append(f"{s.fremdkalender.name} ({zeitraum(s.von, s.bis)})")
        else:
            # Eigene Sperren denkt der Vermieter als erster bis letzter gesperrter Tag
            treffer.append(f"Sperre ({zeitraum(s.von, s.letzter_tag)})")
    return treffer
